/**
 * SessionControls — Start/Stop button with status indicator.
 */

import type { SessionStatus } from "../types";
import "./SessionControls.css";

interface Props {
  status: SessionStatus;
  onStart: () => void;
  onStop: () => void;
  enableTts: boolean;
  onToggleTts: () => void;
}

const STATUS_LABELS: Record<SessionStatus, string> = {
  idle: "Ready",
  connecting: "Connecting...",
  active: "Translating",
  stopping: "Stopping...",
  error: "Error",
};

const STATUS_COLORS: Record<SessionStatus, string> = {
  idle: "var(--color-text-muted)",
  connecting: "var(--color-accent)",
  active: "var(--color-success)",
  stopping: "var(--color-accent)",
  error: "var(--color-error)",
};

export function SessionControls({
  status,
  onStart,
  onStop,
  enableTts,
  onToggleTts,
}: Props) {
  const isActive = status === "active";
  const isBusy = status === "connecting" || status === "stopping";

  return (
    <div className="session-controls">
      <div className="controls-row">
        <button
          className={`session-btn ${isActive ? "stop" : "start"}`}
          onClick={isActive ? onStop : onStart}
          disabled={isBusy}
        >
          {isActive ? (
            <>
              <span className="btn-icon">⏹</span> Stop Translation
            </>
          ) : (
            <>
              <span className="btn-icon">🎙️</span> Start Translation
            </>
          )}
        </button>

        <label className="tts-toggle">
          <input
            type="checkbox"
            checked={enableTts}
            onChange={onToggleTts}
            disabled={isActive || isBusy}
          />
          <span className="tts-label">🔊 Audio Output</span>
        </label>
      </div>

      <div className="status-row">
        <span
          className="status-dot"
          style={{ backgroundColor: STATUS_COLORS[status] }}
        />
        <span className="status-text">{STATUS_LABELS[status]}</span>
      </div>
    </div>
  );
}
