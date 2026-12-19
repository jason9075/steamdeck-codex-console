import { callable, definePlugin, toaster } from "@decky/api";
import { ButtonItem, PanelSection, PanelSectionRow } from "@decky/ui";
import { useState, useSyncExternalStore } from "react";
import { FaMicrophone, FaMicrophoneSlash } from "react-icons/fa";

const title = "Codex Controls";
const states = {
  offline: "Open Codex from your Steam library",
  loading: "Codex is starting",
  off: "Voice off",
  connecting: "Connecting voice…",
  active: "Voice on",
  muted: "Voice on · microphone muted",
  stopping: "Ending voice…",
  other: "Voice is open in another Codex terminal",
  multiple: "Multiple Codex windows are open",
  unavailable: "Cannot reach Codex Controls",
} as const;

type VoiceState = keyof typeof states;
type Status = { state: VoiceState; accepted?: boolean; session_ready?: boolean };
const sessionActions = [
  ["resume", "Resume"],
  ["new", "New"],
  ["session-status", "Status"],
  ["model", "Model"],
  ["compact", "Compact"],
  ["clear", "Clear"],
] as const;
type SessionCommand = typeof sessionActions[number][0];
const status = callable<[], Status>("voice_status");
const start = callable<[], Status>("start_voice");
const stop = callable<[], Status>("stop_voice");
const sessionCommand = callable<[SessionCommand], Status>("session_command");

let current: Status = { state: "offline" };
let pending = false;
let revision = 0;
const subscribers = new Set<() => void>();
const subscribe = (listener: () => void) => {
  subscribers.add(listener);
  return () => { subscribers.delete(listener); };
};
const getSnapshot = () => current;

function update(next: Status) {
  if (next.state === current.state && next.session_ready === current.session_ready) return;
  current = next;
  for (const listener of subscribers) listener();
}

async function refresh() {
  if (pending) return;
  pending = true;
  const version = revision;
  try {
    const result = await status();
    if (version === revision) update(result);
  } catch {
    if (version === revision) update({ state: "unavailable" });
  } finally {
    pending = false;
  }
}

function VoiceIcon() {
  const { state } = useSyncExternalStore(subscribe, getSnapshot);
  const open = state === "active" || state === "muted" || state === "other";
  const waiting = state === "connecting" || state === "stopping";
  const Icon = state === "active" || state === "other" || waiting ? FaMicrophone : FaMicrophoneSlash;
  return <Icon title={states[state]} aria-label={states[state]}
    color={open ? "#5eead4" : waiting ? "#fbbf24" : undefined} />;
}

function Content() {
  const { state, session_ready } = useSyncExternalStore(subscribe, getSnapshot);
  const [sending, setSending] = useState(false);
  const canStart = state === "off";
  const canStop = ["active", "muted", "connecting"].includes(state);

  async function send(command: () => Promise<Status>, sessionAction?: SessionCommand) {
    revision++;
    setSending(true);
    try {
      const result = await command();
      revision++;
      update(result);
      if (!result.accepted) {
        const body = sessionAction && result.state === "off"
          ? "Use an empty Codex prompt and keep one Codex window open"
          : states[result.state];
        toaster.toast({ title, body });
      } else if (sessionAction === "session-status") {
        toaster.toast({ title, body: "Close Quick Access to view status" });
      } else if (sessionAction === "resume") {
        toaster.toast({ title, body: "Close Quick Access to choose a chat" });
      }
    } catch {
      revision++;
      update({ state: "unavailable" });
      toaster.toast({ title, body: states.unavailable });
    } finally {
      setSending(false);
    }
  }

  return <>
  <PanelSection title="Voice">
    <PanelSectionRow>
      <div role="status" style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <VoiceIcon /> {states[state]}
      </div>
    </PanelSectionRow>
    <PanelSectionRow>
      <ButtonItem layout="below" disabled={sending || (!canStart && !canStop)}
        onClick={() => void send(canStop ? stop : start)}>
        {canStop || state === "stopping" ? "End voice" : "Start voice"}
      </ButtonItem>
    </PanelSectionRow>
  </PanelSection>
  <PanelSection title="Session">
    {sessionActions.map(([command, label]) => <PanelSectionRow key={command}>
      <ButtonItem layout="below" disabled={sending || !session_ready}
        onClick={() => void send(() => sessionCommand(command), command)}>
        {label}
      </ButtonItem>
    </PanelSectionRow>)}
  </PanelSection>
  </>;
}

export default definePlugin(() => {
  void refresh();
  const interval = setInterval(() => void refresh(), 2000);
  return {
    name: title,
    titleView: <>{title}</>,
    content: <Content />,
    icon: <VoiceIcon />,
    onDismount: () => clearInterval(interval),
  };
});
