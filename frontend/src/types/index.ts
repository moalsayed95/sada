/**
 * WebSocket message types — mirrors backend schemas.py
 *
 * Audio format: PCM 16-bit, 16 kHz, mono (base64-encoded over WS).
 */

// ── Client → Server ─────────────────────────────────────────

export interface SessionStartMessage {
  type: "session.start";
  source_language: string;
  target_language: string;
  enable_tts: boolean;
}

export interface AudioChunkMessage {
  type: "audio.chunk";
  data: string; // base64
}

export interface SessionStopMessage {
  type: "session.stop";
}

export type ClientMessage =
  | SessionStartMessage
  | AudioChunkMessage
  | SessionStopMessage;

// ── Server → Client ─────────────────────────────────────────

export interface SessionStartedMessage {
  type: "session.started";
  source_language: string;
  target_language: string;
  voice: string;
}

export interface TranslationPartialMessage {
  type: "translation.partial";
  segment_id: number;
  source_text: string;
  translated_text: string;
  timestamp: number;
}

export interface TranslationFinalMessage {
  type: "translation.final";
  segment_id: number;
  source_text: string;
  translated_text: string;
  latency_ms: number;
  timestamp: number;
}

export interface AudioSynthesisMessage {
  type: "audio.synthesis";
  segment_id: number;
  data: string; // base64 PCM
  duration_ms: number;
}

export interface SessionSummary {
  total_segments: number;
  avg_recognition_latency_ms: number;
  avg_synthesis_latency_ms: number;
  total_duration_seconds: number;
}

export interface SessionStoppedMessage {
  type: "session.stopped";
  summary: SessionSummary;
}

export interface ErrorMessage {
  type: "error";
  message: string;
}

export type ServerMessage =
  | SessionStartedMessage
  | TranslationPartialMessage
  | TranslationFinalMessage
  | AudioSynthesisMessage
  | SessionStoppedMessage
  | ErrorMessage;

// ── REST API ────────────────────────────────────────────────

export interface HealthResponse {
  status: string;
  region: string;
  auth_mode: string;
  sdk_version: string;
}

export interface LanguageInfo {
  code: string;
  name: string;
  recognition_code?: string;
}

export interface LanguagesResponse {
  source_languages: LanguageInfo[];
  target_languages: LanguageInfo[];
}

export interface VoiceInfo {
  name: string;
  locale: string;
  tier: string;
  gender: string;
}

export interface VoicesResponse {
  language: string;
  voices: VoiceInfo[];
  recommended: string;
}

// ── App state ───────────────────────────────────────────────

export interface TranslationSegment {
  id: number;
  sourceText: string;
  translatedText: string;
  isFinal: boolean;
  latencyMs?: number;
  hasAudio: boolean;
}

export type SessionStatus =
  | "idle"
  | "connecting"
  | "active"
  | "stopping"
  | "error";
