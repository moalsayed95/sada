/**
 * useAudioCapture — captures microphone audio as PCM 16kHz/16bit/mono.
 *
 * Uses AudioWorklet (falls back to ScriptProcessor) to grab raw PCM
 * chunks from the mic, base64-encode them, and pass to a callback.
 */

import { useCallback, useRef, useState } from "react";

const SAMPLE_RATE = 16000;

/**
 * Downsample Float32 audio from the browser's native sample rate
 * to 16 kHz, then convert to Int16 PCM bytes.
 */
function float32ToPcm16(
  float32: Float32Array,
  inputSampleRate: number
): ArrayBuffer {
  const ratio = inputSampleRate / SAMPLE_RATE;
  const outputLength = Math.round(float32.length / ratio);
  const pcm16 = new Int16Array(outputLength);

  for (let i = 0; i < outputLength; i++) {
    const srcIndex = Math.round(i * ratio);
    const sample = Math.max(-1, Math.min(1, float32[srcIndex]));
    pcm16[i] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
  }

  return pcm16.buffer;
}

/** Convert ArrayBuffer to base64 string. */
function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  for (let i = 0; i < bytes.byteLength; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

export function useAudioCapture() {
  const [isCapturing, setIsCapturing] = useState(false);
  const audioContextRef = useRef<AudioContext | null>(null);
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const onChunkRef = useRef<((base64: string) => void) | null>(null);

  const start = useCallback(
    async (onChunk: (base64Pcm: string) => void) => {
      onChunkRef.current = onChunk;

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          sampleRate: SAMPLE_RATE,
          echoCancellation: true,
          noiseSuppression: true,
        },
      });
      streamRef.current = stream;

      const ctx = new AudioContext({ sampleRate: undefined }); // browser default rate
      audioContextRef.current = ctx;

      const source = ctx.createMediaStreamSource(stream);
      sourceRef.current = source;

      // ScriptProcessorNode (4096-sample buffer, mono in, no out)
      const processor = ctx.createScriptProcessor(4096, 1, 1);
      processorRef.current = processor;

      processor.onaudioprocess = (e) => {
        const float32 = e.inputBuffer.getChannelData(0);
        const pcmBuffer = float32ToPcm16(float32, ctx.sampleRate);
        const b64 = arrayBufferToBase64(pcmBuffer);
        onChunkRef.current?.(b64);
      };

      source.connect(processor);
      processor.connect(ctx.destination);

      setIsCapturing(true);
    },
    []
  );

  const stop = useCallback(() => {
    processorRef.current?.disconnect();
    sourceRef.current?.disconnect();
    audioContextRef.current?.close();
    streamRef.current?.getTracks().forEach((t) => t.stop());

    processorRef.current = null;
    sourceRef.current = null;
    audioContextRef.current = null;
    streamRef.current = null;
    onChunkRef.current = null;

    setIsCapturing(false);
  }, []);

  return { isCapturing, start, stop };
}
