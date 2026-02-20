# LiveT v2 — Real-Time Pharmaceutical Lecture Translation

## Goal

A **low-latency, real-time speech translation** system for pharmaceutical lectures, powered by Azure Speech SDK with a FastAPI backend and a React + Vite frontend.

- **Use case**: A lecturer speaks in English; students hear the translation in German (or other languages) in near real-time via a web browser.
- **Domain**: Pharmaceutical / medical terminology — accuracy of technical terms is critical.
- **Architecture**: Browser mic → PCM over WebSocket → Speech SDK (continuous recognition + translation) → TTS → PCM over WebSocket → Browser speaker.

## Why Speech SDK (not OpenAI Realtime API)?

| Criteria | OpenAI Realtime API | Azure Speech SDK |
|---|---|---|
| Latency | Streaming, low | Streaming with `start_continuous_recognition_async()`, comparable |
| Accuracy (pharma terms) | LLM-based — can hallucinate or paraphrase | Dedicated neural translation models — deterministic, reliable |
| Reliability | May "break character", add commentary | Pure translation pipeline (STT → translate → TTS) |
| Cost | High (GPT Realtime pricing) | Lower |

For a **one-directional lecture** where **accuracy of technical terms is paramount**, the Speech SDK is the right choice.

---

## Project Structure

```
app2/
├── backend/
│   ├── requirements.txt
│   ├── .venv/                     ← Dedicated venv (managed by uv)
│   └── app/
│       ├── main.py                ← FastAPI app entry point + lifespan
│       ├── config/
│       │   └── settings.py        ← Pydantic Settings (env-driven)
│       ├── core/
│       │   └── auth.py            ← Azure Identity token management (auto-refresh)
│       ├── models/
│       │   └── schemas.py         ← Pydantic models (WS messages, API responses)
│       ├── services/
│       │   ├── translator.py      ← Speech SDK translation (PushAudioInputStream)
│       │   ├── synthesizer.py     ← TTS (returns audio bytes, not speaker output)
│       │   └── voices.py          ← Voice map + discovery
│       └── api/
│           ├── deps.py            ← Shared dependencies (token manager)
│           └── routes/
│               ├── health.py      ← GET /health
│               ├── languages.py   ← GET /languages
│               ├── voices.py      ← GET /voices?language=de-DE
│               └── translation.py ← WS /ws/translate (main pipeline)
└── frontend/
    ├── package.json
    ├── vite.config.ts             ← Proxy config (dev: /ws, /health, etc. → :8000)
    ├── tsconfig.json
    └── src/
        ├── main.tsx               ← Entry point — BrowserRouter + App
        ├── App.tsx                ← Route definitions (/ and /translate)
        ├── styles/
        │   ├── variables.css      ← CSS design tokens (colors, spacing, radii)
        │   └── globals.css        ← Base reset + body defaults
        ├── types/
        │   └── index.ts           ← TypeScript interfaces (mirrors backend schemas)
        ├── hooks/
        │   ├── useAudioCapture.ts  ← Mic → PCM 16kHz → base64
        │   ├── useAudioPlayback.ts ← base64 PCM → Web Audio API (gapless queue)
        │   └── useTranslationSocket.ts ← Orchestrates WS, audio capture & playback
        ├── components/
        │   ├── LanguageSelector    ← Source / target language dropdowns
        │   ├── SessionControls     ← Start / Stop button + TTS toggle + status dot
        │   ├── TranslationDisplay  ← Live transcript with partial pulse + final badge
        │   └── LatencyPanel        ← Stats grid (segments, last/avg latency) + summary
        └── pages/
            ├── LandingPage         ← Hero page, feature grid, CTA, health badge
            └── TranslationPage     ← Main translation UI (composes all components)
```

---

## Quick Start

### Backend

Requires Python 3.12 and [uv](https://github.com/astral-sh/uv).

```bash
cd app2/backend

# Create venv and install dependencies
uv venv .venv --python 3.12
uv pip install -r requirements.txt

# Start the server
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

Server runs at `http://localhost:8000`. Interactive API docs at `http://localhost:8000/docs`.

### Frontend

Requires Node.js 18+.

```bash
cd app2/frontend

# Install dependencies
npm install

# Start the Vite dev server (port 5173)
npm run dev
```

Open `http://localhost:5173` in the browser. During development the Vite dev server **proxies** all API and WebSocket traffic to the backend at `localhost:8000` — no CORS configuration needed.

To build for production:

```bash
npm run build   # outputs to dist/
```

---

## Backend API

### REST Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check — returns region, auth mode, SDK version |
| GET | `/languages` | Source and target language lists |
| GET | `/voices?language=de-DE` | TTS voices available for the given language |

### WebSocket — `/ws/translate`

The real-time translation pipeline. All messages are JSON.

```
Browser → Server messages:

  { "type": "session.start",
    "source_language": "en-US",
    "target_language": "de",
    "enable_tts": true }

  { "type": "audio.chunk",
    "data": "<base64 PCM 16kHz/16bit/mono>" }

  { "type": "session.stop" }


Server → Browser messages:

  { "type": "session.started",
    "source_language": "en-US", "target_language": "de", "voice": "..." }

  { "type": "translation.partial",
    "segment_id": 1, "source_text": "...", "translated_text": "...", "timestamp": ... }

  { "type": "translation.final",
    "segment_id": 1, "source_text": "...", "translated_text": "...",
    "latency_ms": ..., "timestamp": ... }

  { "type": "audio.synthesis",
    "segment_id": 1, "data": "<base64 PCM>", "duration_ms": ... }

  { "type": "session.stopped",
    "summary": { "total_segments": ..., "avg_recognition_latency_ms": ...,
                 "avg_synthesis_latency_ms": ..., "total_duration_seconds": ... } }

  { "type": "error", "message": "..." }
```

### Audio Format

Both directions use **raw PCM — 16-bit little-endian, 16 kHz, mono**, base64-encoded for transport over JSON/WebSocket.

---

## Frontend Architecture

### Technology Stack

| Tool | Version | Purpose |
|------|---------|---------|
| React | 19 | UI framework |
| TypeScript | 5 | Type safety |
| Vite | 7 | Build tool + dev server |
| react-router-dom | 6 | Client-side routing (`/` and `/translate`) |
| Web Audio API | native | PCM playback (gapless queue) |
| MediaStream API | native | Mic capture via `getUserMedia` |

No external UI library — all styling is custom CSS with design tokens.

### How the Browser Connects to the Backend

**Development (Vite proxy)**

Vite's built-in proxy forwards all backend traffic during `npm run dev`, so the browser always talks to `localhost:5173` and never hits CORS:

```ts
// vite.config.ts
server: {
  proxy: {
    '/ws':       { target: 'ws://127.0.0.1:8000',  ws: true },
    '/health':   { target: 'http://127.0.0.1:8000' },
    '/languages':{ target: 'http://127.0.0.1:8000' },
    '/voices':   { target: 'http://127.0.0.1:8000' },
  }
}
```

**Production**

Serve the `dist/` build from the same origin as the backend (e.g. behind nginx), or configure CORS on the FastAPI app and use the backend URL directly.

### Audio Pipeline (Browser Side)

```
Mic (MediaStream)
  └─ ScriptProcessorNode (4096 samples)
       └─ float32 → PCM 16-bit (downsampled to 16kHz)
            └─ base64-encode
                 └─ WS → { type: "audio.chunk", data: "..." }

WS ← { type: "audio.synthesis", data: "..." }
  └─ base64-decode → PCM 16-bit
       └─ pcm16ToFloat32
            └─ AudioBuffer
                 └─ Web Audio API scheduled queue (gapless playback)
```

### Hook Responsibilities

| Hook | Responsibility |
|------|---------------|
| `useAudioCapture` | Opens mic, converts float32 → PCM16 → base64, calls `onChunk` callback |
| `useAudioPlayback` | Receives base64 PCM chunks, schedules them gaplessly via Web Audio API |
| `useTranslationSocket` | Orchestrates WS lifecycle, audio capture, playback, and all app state |

### Pages

| Route | Page | Description |
|-------|------|-------------|
| `/` | `LandingPage` | Hero section, 4 feature cards, CTA, live health badge |
| `/translate` | `TranslationPage` | Full translation UI — language selector, live transcript, controls, stats |

---

## Auth

API key auth is **disabled** on our Speech resource. We authenticate via **Azure Identity** (`AzureDeveloperCliCredential`), which uses your `azd auth login` session.

The flow: `AzureDeveloperCliCredential` → AAD token → exchange for Speech service token at the STS endpoint. Tokens are cached and auto-refreshed (9-min TTL, 60s refresh margin).

Configuration lives in `app/backend/.env` (shared with v1):

| Variable | Description |
|----------|-------------|
| `SPEECH_RESOURCE_ID` | Full Azure resource ID for the AI Services resource |
| `SPEECH_REGION` | Azure region, e.g. `swedencentral` |
| `AZURE_TENANT_ID` | AAD tenant ID (required for `AzureDeveloperCliCredential`) |

> **Note**: If you see `DefaultAzureCredential` timeout errors, make sure you are using `AzureDeveloperCliCredential` with an explicit `AZURE_TENANT_ID`. See Test 1 findings below.

---

## Test Findings (Feb 20, 2026)

Tests run against **Azure AI Services** resource `foundry-live-translation` in **swedencentral** region, using Azure Identity auth (no API key). SDK version: **1.47.0**.

### Test 1: Authentication

| Step | Result | Time |
|---|---|---|
| `AzureDeveloperCliCredential` (with tenant ID) | ✅ | instant |
| AAD token (`cognitiveservices` scope) | ✅ | ~1.7s |
| Token exchange (AAD → Speech service token) | ✅ | ~1.1s |
| `SpeechTranslationConfig` creation | ✅ | instant |
| SDK connectivity (`recognize_once`) | ✅ | ~5.2s |

**Key learning**: `DefaultAzureCredential` times out trying multiple credential providers. Use `AzureDeveloperCliCredential` with explicit `AZURE_TENANT_ID` for reliable and fast auth.

### Test 2: `recognize_once()` Baseline (Push-to-Talk)

| Metric | Value |
|---|---|
| Total time (start → translation result) | **~3.6s** |
| Input | "Hello, how are you today?" |
| Output | "Hallo wie geht es dir heute?" |

This is the **baseline to beat** — this is what the current app's push-to-talk mode achieves.

### Test 3: Continuous Recognition (No Pauses)

Spoke continuously for ~20 seconds without sentence breaks.

| Metric | Value |
|---|---|
| First partial result | **~2.8s** from session start |
| Partial update frequency | Every **~300-500ms** |
| Total segments detected | **1** (entire monologue treated as one segment) |
| Final result | Only delivered when speaker stopped (**~20.7s**) |

**Critical finding**: Without natural pauses, the SDK buffers everything into a single giant segment. TTS can't fire until the speaker stops — **unusable for lectures** in this mode.

### Test 4: Continuous Recognition (With Natural Pauses)

Spoke 3 sentences with brief pauses between them (like a real lecturer).

| Metric | Value |
|---|---|
| First partial result | **~1.85s** from session start |
| Partial update frequency | Every **~300-600ms** |
| Segments detected | **3** (correctly split on pauses) |
| Time to 1st final | **~7.8s** from session start |
| Time to 2nd final | **~11.1s** from session start |
| Time to 3rd final | **~15.6s** from session start |

**Key finding**: With natural lecturer-style pauses, the SDK correctly detects sentence boundaries and fires final results per sentence. Partials give live text feedback immediately.

### Test 5: TTS Synthesis Latency (Standalone)

Synthesized 3 German pharmaceutical sentences using `de-DE-KatjaNeural` voice.

| Sentence | Blocking time | Audio size |
|---|---|---|
| Amoxicillin dosage instruction | ~7.2s | 202 KB |
| Pharmakokinetik study description | ~6.9s | 208 KB |
| Acetylsalicylsäure intake instruction | ~6.7s | 202 KB |

**Note**: The ~7s is **audio playback duration** (blocking `speak_text()` call), not synthesis latency. Actual synthesis starts within ~500ms. In `main.py`, TTS runs in a background thread so it doesn't block recognition.

### Test 7: Full Pipeline (Recognition + Translation + TTS)

Spoke 3 sentences with pauses. Full end-to-end pipeline with synthesis audio.

| Segment | Sentence | Time to final (from start speaking) | Synthesis latency (after final) |
|---|---|---|---|
| #1 | "Welcome to the lecture. Today we will talk about the brain..." | ~10.9s (long sentence) | **~780ms** |
| #2 | "Today you will learn a lot and understand that nobody is stupid." | ~6.4s | **~320ms** |
| #3 | "Everybody has a small brain." | ~1.4s (short sentence) | **~250ms** |

**Synthesis audio collected**: 514 KB total across 3 segments.

### Voice Selection (Feb 20, 2026)

Compared 8 German TTS voices across 3 quality tiers using a pharmaceutical sample text. Out of all candidates, only **two voices** sounded natural enough for production use:

| Voice | Tier | Notes |
|---|---|---|
| `de-DE-Seraphina:DragonHDLatestNeural` | **HD Dragon** | Best quality, most natural prosody. Preferred for high-quality output. |
| `de-DE-SeraphinaMultilingualNeural` | **Multilingual** | Very natural, slightly faster. Good fallback if Dragon HD has latency issues. |

**Rejected voices**: KatjaNeural (robotic), Florian DragonHD, FlorianMultilingual, AmalaNeural, ConradNeural, KillianNeural — all sounded less natural or too synthetic for lecture use.

**Recommendation**: Use `de-DE-Seraphina:DragonHDLatestNeural` as primary voice, fall back to `de-DE-SeraphinaMultilingualNeural` if needed.

### Summary & Conclusions

| Metric | Value |
|---|---|
| **Partial results latency** | ~1.8s to first partial, then every ~300-500ms |
| **Sentence detection** | Works well with natural pauses (lecturer style) |
| **Translation finalization** | ~250-800ms after speaker pauses (sentence boundary) |
| **TTS synthesis start** | ~250-780ms after final recognition |
| **TTS blocking** | ~7s per sentence (audio playback duration, runs in background) |
| **Push-to-talk baseline** | ~3.6s per utterance |

**Conclusions**:

1. **Continuous mode is viable** for lectures — partial translations appear within ~2s, finals fire at natural sentence boundaries.
2. **Speaker must use natural pauses** — continuous speech without breaks creates one giant buffered segment (bad for latency).
3. **TTS adds ~250-800ms** of true latency — acceptable for live translation.
4. **Background TTS thread** is essential so recognition doesn't block while audio plays.
5. **The main bottleneck is sentence boundary detection** — shorter sentences = faster translation delivery.
6. **Pharmaceutical terms** need further testing (Test 6 not yet run), but the translation engine handled "brain", "lecture" style vocabulary correctly.
