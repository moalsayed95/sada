/**
 * LatencyPanel — shows real-time latency stats and session summary.
 */

import type { TranslationSegment, SessionSummary } from "../types";
import "./LatencyPanel.css";

interface Props {
  segments: TranslationSegment[];
  summary: SessionSummary | null;
  voice: string;
}

export function LatencyPanel({ segments, summary, voice }: Props) {
  const latencies = segments
    .filter((s) => s.latencyMs != null)
    .map((s) => s.latencyMs!);

  const avgLatency = latencies.length
    ? latencies.reduce((a, b) => a + b, 0) / latencies.length
    : 0;

  const lastLatency = latencies.length ? latencies[latencies.length - 1] : 0;

  return (
    <div className="latency-panel">
      <h3 className="latency-title">Session Stats</h3>

      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-value">{segments.length}</div>
          <div className="stat-label">Segments</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">
            {lastLatency > 0 ? `${lastLatency.toFixed(0)}ms` : "—"}
          </div>
          <div className="stat-label">Last Latency</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">
            {avgLatency > 0 ? `${avgLatency.toFixed(0)}ms` : "—"}
          </div>
          <div className="stat-label">Avg Latency</div>
        </div>
      </div>

      {voice && (
        <div className="voice-info">
          <span className="voice-label">Voice:</span>{" "}
          <span className="voice-name">{voice}</span>
        </div>
      )}

      {summary && (
        <div className="session-summary">
          <h4>Session Complete</h4>
          <div className="summary-stats">
            <span>
              {summary.total_segments} segments in{" "}
              {summary.total_duration_seconds.toFixed(1)}s
            </span>
            <span>
              Avg recognition: {summary.avg_recognition_latency_ms.toFixed(0)}ms
            </span>
            {summary.avg_synthesis_latency_ms > 0 && (
              <span>
                Avg TTS: {summary.avg_synthesis_latency_ms.toFixed(0)}ms
              </span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
