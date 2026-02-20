/**
 * useTranslationSocket — manages the WebSocket connection to the backend.
 *
 * Orchestrates:
 *  - Opening WS and sending session.start
 *  - Streaming audio chunks from useAudioCapture
 *  - Receiving partial/final translations
 *  - Receiving TTS audio and forwarding to useAudioPlayback
 *  - Session stop and summary
 */

import { useCallback, useRef, useState } from "react";
import type {
  ServerMessage,
  TranslationSegment,
  SessionSummary,
  SessionStatus,
} from "../types";
import { useAudioCapture } from "./useAudioCapture";
import { useAudioPlayback } from "./useAudioPlayback";

interface UseTranslationSocketOptions {
  sourceLanguage: string;
  targetLanguage: string;
  enableTts: boolean;
}

export function useTranslationSocket(opts: UseTranslationSocketOptions) {
  const [status, setStatus] = useState<SessionStatus>("idle");
  const [segments, setSegments] = useState<TranslationSegment[]>([]);
  const [currentPartial, setCurrentPartial] = useState<TranslationSegment | null>(null);
  const [summary, setSummary] = useState<SessionSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [voice, setVoice] = useState<string>("");

  const wsRef = useRef<WebSocket | null>(null);
  const audioCapture = useAudioCapture();
  const audioPlayback = useAudioPlayback();

  const handleMessage = useCallback(
    (event: MessageEvent) => {
      const msg: ServerMessage = JSON.parse(event.data);

      switch (msg.type) {
        case "session.started":
          setStatus("active");
          setVoice(msg.voice);
          break;

        case "translation.partial":
          setCurrentPartial({
            id: msg.segment_id,
            sourceText: msg.source_text,
            translatedText: msg.translated_text,
            isFinal: false,
            hasAudio: false,
          });
          break;

        case "translation.final":
          setCurrentPartial(null);
          setSegments((prev) => [
            ...prev,
            {
              id: msg.segment_id,
              sourceText: msg.source_text,
              translatedText: msg.translated_text,
              isFinal: true,
              latencyMs: msg.latency_ms,
              hasAudio: false,
            },
          ]);
          break;

        case "audio.synthesis":
          // Mark segment as having audio
          setSegments((prev) =>
            prev.map((s) =>
              s.id === msg.segment_id ? { ...s, hasAudio: true } : s
            )
          );
          // Play audio
          audioPlayback.play(msg.data);
          break;

        case "session.stopped":
          setStatus("idle");
          setSummary(msg.summary);
          break;

        case "error":
          setError(msg.message);
          setStatus("error");
          break;
      }
    },
    [audioPlayback]
  );

  const start = useCallback(async () => {
    setError(null);
    setSummary(null);
    setSegments([]);
    setCurrentPartial(null);
    setStatus("connecting");

    try {
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${protocol}//${window.location.host}/ws/translate`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = async () => {
        // Send session start
        ws.send(
          JSON.stringify({
            type: "session.start",
            source_language: opts.sourceLanguage,
            target_language: opts.targetLanguage,
            enable_tts: opts.enableTts,
          })
        );

        // Start mic capture → stream audio chunks
        await audioCapture.start((base64Pcm) => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(
              JSON.stringify({
                type: "audio.chunk",
                data: base64Pcm,
              })
            );
          }
        });
      };

      ws.onmessage = handleMessage;

      ws.onerror = () => {
        setError("WebSocket connection error");
        setStatus("error");
      };

      ws.onclose = () => {
        if (status === "active") {
          setStatus("idle");
        }
      };
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect");
      setStatus("error");
    }
  }, [opts, audioCapture, handleMessage, status]);

  const stop = useCallback(() => {
    setStatus("stopping");
    audioCapture.stop();

    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "session.stop" }));
      // Wait for session.stopped from server, then close
      setTimeout(() => {
        wsRef.current?.close();
        wsRef.current = null;
      }, 2000);
    } else {
      setStatus("idle");
    }
  }, [audioCapture]);

  return {
    status,
    segments,
    currentPartial,
    summary,
    error,
    voice,
    isCapturing: audioCapture.isCapturing,
    isPlayingAudio: audioPlayback.isPlaying,
    start,
    stop,
    stopAudio: audioPlayback.stop,
  };
}
