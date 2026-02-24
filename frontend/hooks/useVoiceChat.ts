"use client";

import { useState, useEffect, useRef, useCallback } from "react";

type VoiceState =
  | "idle"
  | "loading"
  | "listening"
  | "transcribing"
  | "thinking"
  | "speaking";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  timestamp: number;
}

interface UseVoiceChatReturn {
  state: VoiceState;
  isConnected: boolean;
  chatLog: ChatMessage[];
  currentTranscript: string;
  isSpeechActive: boolean;
  startListening: () => void;
  stopListening: () => void;
  toggleListening: () => void;
  connect: () => void;
  disconnect: () => void;
}

const BACKEND_WS_URL =
  process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/ws/voice";
const SAMPLE_RATE = 24000;
const BUFFER_SIZE = 4096;

export function useVoiceChat(): UseVoiceChatReturn {
  const [state, setState] = useState<VoiceState>("idle");
  const [isConnected, setIsConnected] = useState(false);
  const [chatLog, setChatLog] = useState<ChatMessage[]>([]);
  const [currentTranscript, setCurrentTranscript] = useState("");
  const [isSpeechActive, setIsSpeechActive] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const playbackQueueRef = useRef<{ data: Float32Array; sampleRate: number }[]>(
    [],
  );
  const isPlayingRef = useRef(false);

  const addMessage = useCallback((role: "user" | "assistant", text: string) => {
    setChatLog((prev) => [
      ...prev,
      {
        id: `${Date.now()}-${Math.random()}`,
        role,
        text,
        timestamp: Date.now(),
      },
    ]);
  }, []);

  // ── Audio Playback ──────────────────────────────────────────
  const playNextChunk = useCallback(async () => {
    if (isPlayingRef.current || playbackQueueRef.current.length === 0) return;

    isPlayingRef.current = true;
    const chunk = playbackQueueRef.current.shift()!;

    try {
      const ctx = new AudioContext({ sampleRate: chunk.sampleRate });
      const buffer = ctx.createBuffer(1, chunk.data.length, chunk.sampleRate);
      buffer.getChannelData(0).set(chunk.data);

      const source = ctx.createBufferSource();
      source.buffer = buffer;
      source.connect(ctx.destination);

      source.onended = () => {
        isPlayingRef.current = false;
        ctx.close();
        if (playbackQueueRef.current.length > 0) {
          playNextChunk();
        } else {
          setState("idle");
        }
      };

      source.start();
    } catch {
      isPlayingRef.current = false;
    }
  }, []);

  // ── WebSocket Connection ────────────────────────────────────
  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const ws = new WebSocket(BACKEND_WS_URL);
    wsRef.current = ws;

    ws.onopen = () => {
      setIsConnected(true);
      setState("idle");
    };

    ws.onclose = () => {
      setIsConnected(false);
      setState("idle");
    };

    ws.onerror = () => {
      setIsConnected(false);
    };

    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);

      switch (msg.type) {
        case "status":
          setState(msg.state as VoiceState);
          break;

        case "transcription":
          setCurrentTranscript(msg.text);
          addMessage("user", msg.text);
          break;

        case "llm_response":
          addMessage("assistant", msg.text);
          break;

        case "audio": {
          const binaryStr = atob(msg.data);
          const bytes = new Uint8Array(binaryStr.length);
          for (let i = 0; i < binaryStr.length; i++) {
            bytes[i] = binaryStr.charCodeAt(i);
          }
          const floats = new Float32Array(bytes.buffer);
          playbackQueueRef.current.push({
            data: floats,
            sampleRate: msg.sample_rate || SAMPLE_RATE,
          });
          if (!isPlayingRef.current) {
            playNextChunk();
          }
          break;
        }

        case "speech_detected":
          setIsSpeechActive(msg.active);
          break;

        case "error":
          console.error("Server error:", msg.message);
          setState("idle");
          break;
      }
    };
  }, [addMessage, playNextChunk]);

  const disconnect = useCallback(() => {
    wsRef.current?.close();
    wsRef.current = null;
    setIsConnected(false);
  }, []);

  // ── Microphone Capture ──────────────────────────────────────
  const startListening = useCallback(async () => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          sampleRate: SAMPLE_RATE,
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
        },
      });

      mediaStreamRef.current = stream;
      const ctx = new AudioContext({ sampleRate: SAMPLE_RATE });
      audioContextRef.current = ctx;

      const source = ctx.createMediaStreamSource(stream);
      sourceRef.current = source;

      const processor = ctx.createScriptProcessor(BUFFER_SIZE, 1, 1);
      processorRef.current = processor;

      processor.onaudioprocess = (e) => {
        if (wsRef.current?.readyState === WebSocket.OPEN) {
          const audioData = e.inputBuffer.getChannelData(0);
          const pcmBytes = new Float32Array(audioData).buffer;
          const b64 = btoa(String.fromCharCode(...new Uint8Array(pcmBytes)));

          wsRef.current.send(JSON.stringify({ type: "audio", data: b64 }));
        }
      };

      source.connect(processor);
      processor.connect(ctx.destination);

      wsRef.current.send(JSON.stringify({ type: "start_listening" }));
      setCurrentTranscript("");
    } catch (err) {
      console.error("Mic access error:", err);
    }
  }, []);

  const stopListening = useCallback(() => {
    processorRef.current?.disconnect();
    sourceRef.current?.disconnect();
    mediaStreamRef.current?.getTracks().forEach((t) => t.stop());
    audioContextRef.current?.close();

    processorRef.current = null;
    sourceRef.current = null;
    mediaStreamRef.current = null;
    audioContextRef.current = null;

    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "stop_listening" }));
    }
  }, []);

  const toggleListening = useCallback(() => {
    if (state === "listening") {
      stopListening();
    } else if (state === "idle") {
      startListening();
    }
  }, [state, startListening, stopListening]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopListening();
      disconnect();
    };
  }, [stopListening, disconnect]);

  return {
    state,
    isConnected,
    chatLog,
    currentTranscript,
    isSpeechActive,
    startListening,
    stopListening,
    toggleListening,
    connect,
    disconnect,
  };
}
