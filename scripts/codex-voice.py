#!/usr/bin/env python3
"""Run Codex in its own terminal and expose controls to Decky."""

import json
import os
from pathlib import Path
import pty
import re
import signal
import socket
import sys
import termios
import threading
import time

try:
    import pyte
except ModuleNotFoundError:
    pyte = None


COMPOSER = b"Ask Codex to do anything"
F8 = b"\x1b[19~"
SESSION_COMMANDS = {b"new", b"clear", b"compact", b"model", b"resume", b"session-status"}
ANSI_CSI = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
VOICE_STRIP = re.compile(r"^\s*voice\s*[●○•⠀-⣿]?\s*(connecting|listening|muted|speaking|heard)\b", re.M)


def voice_owner(runtime):
    try:
        lock = (runtime / "com.openai.codex" / "voice.call").stat()
    except FileNotFoundError:
        return None
    identity = (os.major(lock.st_dev), os.minor(lock.st_dev), lock.st_ino)
    for line in Path("/proc/locks").read_text().splitlines():
        fields = line.split()
        if fields[1:4] != ["FLOCK", "ADVISORY", "WRITE"]:
            continue
        major, minor, inode = fields[5].split(":")
        if (int(major, 16), int(minor, 16), int(inode)) == identity:
            return int(fields[4])
    return None


class VoiceBridge:
    def __init__(self, runtime):
        self.runtime = runtime
        self.master = None
        self.composer_seen = None
        self.activity = None
        self.pending = None
        self.deadline = 0
        self.last_input = 0
        self.tail = b""
        self.closed = threading.Event()
        self.lock = threading.Lock()
        self.screen = pyte.Screen(80, 24) if pyte else None
        self.stream = pyte.ByteStream(self.screen) if self.screen else None

    def observe(self, output):
        with self.lock:
            window = self.tail + output
            visible = ANSI_CSI.sub(b"", window)
            if self.composer_seen is None and COMPOSER in visible:
                self.composer_seen = time.monotonic()
            if self.stream:
                self.stream.feed(output)
            self.tail = window[-128:]

    def resize(self, rows, columns):
        if self.screen and rows and columns:
            with self.lock:
                self.screen.resize(lines=rows, columns=columns)

    def owns_call(self, owner):
        if owner is None or self.master is None:
            return False
        try:
            return os.getpgid(owner) == os.tcgetpgrp(self.master)
        except ProcessLookupError:
            return False

    def screen_text(self, row, start=0):
        line = self.screen.buffer[row]
        return "".join(line[column].data for column in range(start, self.screen.columns))

    def status(self):
        now = time.monotonic()
        if self.pending is not None and now >= self.deadline:
            self.pending = None
        owner = voice_owner(self.runtime)
        if owner is not None:
            if not self.owns_call(owner):
                return "other"
            if self.pending == "stop":
                return "stopping"
            visible = ""
            if self.screen is not None:
                visible = "\n".join(
                    self.screen_text(row)
                    for row in range(max(0, self.screen.lines - 10), self.screen.lines)
                )
            matches = VOICE_STRIP.findall(visible)
            if matches:
                self.activity = matches[-1]
            if self.activity == "muted":
                self.pending = None
                return "muted"
            if self.activity in {"listening", "speaking", "heard"}:
                self.pending = None
                return "active"
            return "connecting"
        if self.pending == "start":
            return "connecting"
        self.activity = None
        self.pending = None
        # The same placeholder is also drawn by Codex's provisional startup editor.
        if self.composer_seen is None or now - self.composer_seen < 2:
            return "loading"
        return "off"

    def session_ready(self, state):
        if state != "off" or self.screen is None or time.monotonic() - self.last_input < 0.35:
            return False
        cursor = self.screen.cursor
        return (
            not cursor.hidden
            and self.screen_text(cursor.y, cursor.x).rstrip() == COMPOSER.decode()
        )

    def request(self, request):
        with self.lock:
            state = self.status()
            if request == b"status":
                return {"state": state, "session_ready": self.session_ready(state)}
            if request in SESSION_COMMANDS:
                ready = self.master is not None and self.session_ready(state)
                if ready:
                    self.last_input = time.monotonic()
                    slash_command = b"status" if request == b"session-status" else request
                    os.write(self.master, b"\x1b[200~/" + slash_command + b"\x1b[201~\r")
                return {"state": state, "accepted": ready}
            allowed = request == b"start" and state == "off"
            if request == b"stop":
                allowed = state in {"active", "muted", "connecting"} and self.owns_call(voice_owner(self.runtime))
            if not allowed or self.master is None:
                return {"state": state, "accepted": False}
            os.write(self.master, F8)
            self.pending = request.decode()
            self.deadline = time.monotonic() + 8
            return {"state": "connecting" if request == b"start" else "stopping", "accepted": True}

    def serve(self, server):
        while not self.closed.is_set():
            try:
                connection, _ = server.accept()
            except TimeoutError:
                continue
            with connection:
                connection.settimeout(0.5)
                try:
                    with connection.makefile("rb") as stream:
                        request = stream.readline(16).strip()
                    response = self.request(request)
                    connection.sendall(json.dumps(response).encode() + b"\n")
                except OSError:
                    continue

    def start(self):
        directory = self.runtime / "steamdeck-codex-voice"
        directory.mkdir(mode=0o700, exist_ok=True)
        socket_path = directory / f"{os.getpid()}.sock"
        server = socket.socket(socket.AF_UNIX)
        server.bind(str(socket_path))
        socket_path.chmod(0o600)
        server.listen()
        server.settimeout(0.25)
        worker = threading.Thread(target=self.serve, args=(server,), daemon=True)
        worker.start()
        return socket_path, server, worker


def launch(argv):
    if not (os.isatty(0) and os.isatty(1)):
        os.execvp(argv[0], argv)

    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    bridge = VoiceBridge(runtime)
    master = None

    def resize():
        if master is not None:
            rows, columns = termios.tcgetwinsize(0)
            termios.tcsetwinsize(master, (rows, columns))
            bridge.resize(rows, columns)

    def resize_signal(*_):
        # A signal can arrive while read_codex is updating the terminal model.
        # Defer that update to the next read instead of re-entering its lock.
        nonlocal needs_resize
        needs_resize = True

    def read_codex(fd):
        nonlocal master, control, needs_resize
        if master is None:
            master = fd
            bridge.master = fd
            if pyte is not None:
                try:
                    control = bridge.start()
                except OSError as error:
                    print(f"Decky Codex controls unavailable: {error}", file=sys.stderr)
        if needs_resize:
            needs_resize = False
            resize()
        output = os.read(fd, 4096)
        bridge.observe(output)
        return output

    def read_keyboard(fd):
        with bridge.lock:
            data = os.read(fd, 4096)
            if data:
                bridge.last_input = time.monotonic()
            return data

    needs_resize = True
    previous = signal.signal(signal.SIGWINCH, resize_signal)
    control = None
    try:
        status = pty.spawn(argv, master_read=read_codex, stdin_read=read_keyboard)
        return os.waitstatus_to_exitcode(status)
    finally:
        signal.signal(signal.SIGWINCH, previous)
        if control is not None:
            socket_path, server, worker = control
            bridge.closed.set()
            worker.join()
            server.close()
            socket_path.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(launch(sys.argv[1:]))
