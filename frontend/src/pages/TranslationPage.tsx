/**
 * TranslationPage — main translation UI.
 *
 * Composes: LanguageSelector, SessionControls, TranslationDisplay, LatencyPanel.
 * Wires everything through the useTranslationSocket hook.
 */

import { useState } from "react";
import { Link } from "react-router-dom";
import { useTranslationSocket } from "../hooks/useTranslationSocket";
import { LanguageSelector } from "../components/LanguageSelector";
import { SessionControls } from "../components/SessionControls";
import { TranslationDisplay } from "../components/TranslationDisplay";
import { LatencyPanel } from "../components/LatencyPanel";
import "./TranslationPage.css";

export function TranslationPage() {
  const [sourceLanguage, setSourceLanguage] = useState("en-US");
  const [targetLanguage, setTargetLanguage] = useState("de");
  const [enableTts, setEnableTts] = useState(true);

  const {
    status,
    segments,
    currentPartial,
    summary,
    error,
    voice,
    start,
    stop,
  } = useTranslationSocket({
    sourceLanguage,
    targetLanguage,
    enableTts,
  });

  const isActive = status === "active" || status === "connecting" || status === "stopping";

  return (
    <div className="translate-page">
      {/* ── Top bar ──────────────────────────────────── */}
      <header className="translate-header">
        <Link to="/" className="back-link">
          ← LiveT
        </Link>
        <LanguageSelector
          sourceLanguage={sourceLanguage}
          targetLanguage={targetLanguage}
          onSourceChange={setSourceLanguage}
          onTargetChange={setTargetLanguage}
          disabled={isActive}
        />
      </header>

      {/* ── Main content ─────────────────────────────── */}
      <div className="translate-body">
        <div className="translate-main">
          <TranslationDisplay
            segments={segments}
            currentPartial={currentPartial}
          />

          {error && (
            <div className="error-banner">
              <span className="error-icon">⚠️</span> {error}
            </div>
          )}

          <SessionControls
            status={status}
            onStart={start}
            onStop={stop}
            enableTts={enableTts}
            onToggleTts={() => setEnableTts((v) => !v)}
          />
        </div>

        <aside className="translate-sidebar">
          <LatencyPanel
            segments={segments}
            summary={summary}
            voice={voice}
          />
        </aside>
      </div>
    </div>
  );
}
