"use client";

import { useEffect } from "react";
import VoiceOrb from "../components/VoiceOrb";
import ChatLog from "../components/ChatLog";
import Controls from "../components/Controls";
import { useVoiceChat } from "../hooks/useVoiceChat";

export default function Home() {
  const {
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
  } = useVoiceChat();

  // Auto-connect on mount
  useEffect(() => {
    connect();
  }, [connect]);

  return (
    <div className="relative min-h-screen bg-[#0a0a0f] text-white overflow-hidden">
      {/* Animated background */}
      <div className="fixed inset-0 pointer-events-none">
        <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-cyan-500/5 rounded-full blur-3xl animate-[pulse_8s_ease-in-out_infinite]" />
        <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-purple-500/5 rounded-full blur-3xl animate-[pulse_10s_ease-in-out_2s_infinite]" />
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-blue-500/3 rounded-full blur-3xl" />
      </div>

      {/* Grid pattern overlay */}
      <div
        className="fixed inset-0 pointer-events-none opacity-[0.03]"
        style={{
          backgroundImage: `linear-gradient(rgba(255,255,255,0.1) 1px, transparent 1px),
                            linear-gradient(90deg, rgba(255,255,255,0.1) 1px, transparent 1px)`,
          backgroundSize: "60px 60px",
        }}
      />

      {/* Main content */}
      <div className="relative z-10 flex flex-col items-center min-h-screen px-4 py-8 max-w-2xl mx-auto">
        {/* Header */}
        <header className="text-center mb-8">
          <h1 className="text-3xl font-bold bg-gradient-to-r from-cyan-400 via-blue-400 to-purple-400 bg-clip-text text-transparent">
            Nova
          </h1>
          <p className="text-xs text-slate-500 mt-1 tracking-widest uppercase">
            Real-Time Voice AI
          </p>
        </header>

        {/* Voice orb */}
        <div className="mb-8">
          <VoiceOrb state={state} isSpeechActive={isSpeechActive} />
        </div>

        {/* Controls */}
        <div className="mb-8">
          <Controls
            state={state}
            isConnected={isConnected}
            onToggleListening={toggleListening}
            onConnect={connect}
            onDisconnect={disconnect}
          />
        </div>

        {/* Chat log */}
        <div className="w-full flex-1 min-h-[300px] max-h-[400px] bg-slate-900/30 rounded-2xl border border-slate-800/50 backdrop-blur-sm p-4 flex flex-col">
          <div className="flex items-center gap-2 mb-3 pb-3 border-b border-slate-800/50">
            <div className="w-2 h-2 rounded-full bg-cyan-400/60" />
            <span className="text-xs text-slate-500 font-medium tracking-wider uppercase">
              Conversation
            </span>
          </div>
          <ChatLog messages={chatLog} currentTranscript={state === "listening" ? currentTranscript : undefined} />
        </div>

        {/* Footer */}
        <footer className="mt-6 text-center">
          <p className="text-[10px] text-slate-700">
            Kyutai STT • Silero VAD • Qwen3 TTS • Groq LLM
          </p>
        </footer>
      </div>
    </div>
  );
}
