/**
 * useAudioPlayback — plays base64-encoded PCM 16kHz/16bit/mono audio.
 *
 * Receives audio chunks from the WebSocket (TTS output) and queues
 * them for sequential playback through the browser speakers.
 */

import { useCallback, useRef, useState } from "react";

const SAMPLE_RATE = 16000;

/** Decode base64 string to ArrayBuffer. */
function base64ToArrayBuffer(base64: string): ArrayBuffer {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes.buffer;
}

/** Convert Int16 PCM to Float32 for Web Audio API. */
function pcm16ToFloat32(pcmBuffer: ArrayBuffer): Float32Array {
  const int16 = new Int16Array(pcmBuffer);
  const float32 = new Float32Array(int16.length);
  for (let i = 0; i < int16.length; i++) {
    float32[i] = int16[i] / 0x8000;
  }
  return float32;
}

export function useAudioPlayback() {
  const [isPlaying, setIsPlaying] = useState(false);
  const audioContextRef = useRef<AudioContext | null>(null);
  const queueRef = useRef<AudioBuffer[]>([]);
  const playingRef = useRef(false);
  const nextPlayTimeRef = useRef(0);

  const getContext = useCallback(() => {
    if (!audioContextRef.current || audioContextRef.current.state === "closed") {
      audioContextRef.current = new AudioContext({ sampleRate: SAMPLE_RATE });
    }
    return audioContextRef.current;
  }, []);

  /** Schedule the next queued buffer for gapless playback. */
  const scheduleNext = useCallback(() => {
    const ctx = audioContextRef.current;
    if (!ctx || queueRef.current.length === 0) {
      playingRef.current = false;
      setIsPlaying(false);
      return;
    }

    playingRef.current = true;
    setIsPlaying(true);

    const buffer = queueRef.current.shift()!;
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(ctx.destination);

    const startTime = Math.max(ctx.currentTime, nextPlayTimeRef.current);
    source.start(startTime);
    nextPlayTimeRef.current = startTime + buffer.duration;

    source.onended = () => {
      scheduleNext();
    };
  }, []);

  /** Enqueue a base64-encoded PCM chunk for playback. */
  const play = useCallback(
    (base64Pcm: string) => {
      const ctx = getContext();
      const pcmBuffer = base64ToArrayBuffer(base64Pcm);
      const float32 = pcm16ToFloat32(pcmBuffer);

      const audioBuffer = ctx.createBuffer(1, float32.length, SAMPLE_RATE);
      audioBuffer.copyToChannel(new Float32Array(float32.buffer as ArrayBuffer), 0);

      queueRef.current.push(audioBuffer);

      if (!playingRef.current) {
        scheduleNext();
      }
    },
    [getContext, scheduleNext]
  );

  /** Stop all queued and playing audio. */
  const stop = useCallback(() => {
    queueRef.current = [];
    nextPlayTimeRef.current = 0;
    audioContextRef.current?.close();
    audioContextRef.current = null;
    playingRef.current = false;
    setIsPlaying(false);
  }, []);

  return { isPlaying, play, stop };
}
