/**
 * LandingPage — hero section with product overview and CTA.
 */

import { useNavigate } from "react-router-dom";
import { useEffect, useState } from "react";
import type { HealthResponse } from "../types";
import "./LandingPage.css";

export function LandingPage() {
  const navigate = useNavigate();
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    fetch("/health")
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  return (
    <div className="landing">
      <header className="landing-header">
        <div className="logo">LiveT</div>
        <div className="logo-sub">v2</div>
      </header>

      <main className="landing-main">
        <h1 className="landing-title">
          Real-Time
          <br />
          <span className="highlight">Lecture Translation</span>
        </h1>

        <p className="landing-description">
          Live speech-to-speech translation for pharmaceutical lectures.
          <br />
          Powered by Azure Speech SDK with HD Dragon voices.
        </p>

        <div className="feature-grid">
          <div className="feature-card">
            <div className="feature-icon">🎙️</div>
            <h3>Continuous Recognition</h3>
            <p>No push-to-talk. Just speak naturally — translations appear in real time.</p>
          </div>
          <div className="feature-card">
            <div className="feature-icon">🔊</div>
            <h3>HD Voice Output</h3>
            <p>Dragon HD Neural voices for natural, human-like speech synthesis.</p>
          </div>
          <div className="feature-card">
            <div className="feature-icon">💊</div>
            <h3>Pharmaceutical Focus</h3>
            <p>Optimized for medical and pharmaceutical terminology accuracy.</p>
          </div>
          <div className="feature-card">
            <div className="feature-icon">⚡</div>
            <h3>Low Latency</h3>
            <p>Partial translations in ~2s. Final + TTS under 1 second after pauses.</p>
          </div>
        </div>

        <button className="cta-button" onClick={() => navigate("/translate")}>
          Start Translating →
        </button>

        {health && (
          <div className="health-badge">
            <span className="health-dot" />
            Connected to {health.region} &middot; SDK {health.sdk_version}
          </div>
        )}
      </main>
    </div>
  );
}
