/**
 * TranslationDisplay — shows the live transcript and translations.
 */

import { useEffect, useRef } from "react";
import type { TranslationSegment } from "../types";
import "./TranslationDisplay.css";

interface Props {
  segments: TranslationSegment[];
  currentPartial: TranslationSegment | null;
}

export function TranslationDisplay({ segments, currentPartial }: Props) {
  const scrollRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom when new segments arrive
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [segments, currentPartial]);

  const isEmpty = segments.length === 0 && !currentPartial;

  return (
    <div className="translation-display" ref={scrollRef}>
      {isEmpty && (
        <div className="translation-empty">
          <div className="translation-empty-icon">🎙️</div>
          <p>Start speaking to see translations appear here...</p>
        </div>
      )}

      {segments.map((seg) => (
        <div
          key={seg.id}
          className={`translation-segment ${seg.isFinal ? "final" : "partial"}`}
        >
          <div className="segment-source">
            <span className="segment-badge">#{seg.id}</span>
            {seg.sourceText}
          </div>
          <div className="segment-translated">
            {seg.translatedText}
            {seg.hasAudio && <span className="audio-indicator">🔊</span>}
          </div>
          {seg.latencyMs != null && (
            <div className="segment-meta">
              {seg.latencyMs.toFixed(0)}ms
            </div>
          )}
        </div>
      ))}

      {currentPartial && (
        <div className="translation-segment partial live">
          <div className="segment-source">
            <span className="segment-badge live-badge">●</span>
            {currentPartial.sourceText}
          </div>
          <div className="segment-translated">
            {currentPartial.translatedText}
          </div>
        </div>
      )}
    </div>
  );
}
