import asyncio
import json
import os
from pathlib import Path
import socket


def exchange(path, command):
    try:
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(0.5)
            connection.connect(str(path))
            connection.sendall(command.encode() + b"\n")
            with connection.makefile("rb") as stream:
                return json.loads(stream.readline(256))
    except (OSError, ValueError):
        return None


def codex_sessions():
    directory = Path(f"/run/user/{os.getuid()}/steamdeck-codex-voice")
    sessions = []
    for path in directory.glob("*.sock"):
        response = exchange(path, "status")
        if response is not None:
            sessions.append((response, path))
    return sessions


def current_voice(sessions):
    sessions = [(response["state"], path) for response, path in sessions]
    for state, path in sessions:
        if state in {"active", "muted", "connecting", "stopping"}:
            return state, path
    if any(state == "other" for state, _ in sessions):
        return "other", None
    if len(sessions) == 1:
        return sessions[0]
    return ("multiple" if sessions else "offline"), None


def control(command):
    sessions = codex_sessions()
    state, path = current_voice(sessions)
    session_ready = len(sessions) == 1 and sessions[0][0].get("session_ready", False)
    if command == "status":
        return {"state": state, "session_ready": session_ready}
    if command in {"new", "clear", "compact", "model", "resume", "session-status"}:
        if not session_ready:
            return {"state": state, "accepted": False}
        path = sessions[0][1]
    elif command not in {"start", "stop"}:
        return {"state": state, "accepted": False}
    if path is None:
        return {"state": state, "accepted": False}
    return exchange(path, command) or {"state": "offline", "accepted": False}


class Plugin:
    async def voice_status(self):
        return await asyncio.to_thread(control, "status")

    async def start_voice(self):
        return await asyncio.to_thread(control, "start")

    async def stop_voice(self):
        return await asyncio.to_thread(control, "stop")

    async def session_command(self, command):
        return await asyncio.to_thread(control, command)
