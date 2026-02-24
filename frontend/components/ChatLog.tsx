"use client";

import { useEffect, useRef } from "react";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  timestamp: number;
}

interface ChatLogProps {
  messages: ChatMessage[];
  currentTranscript?: string;
}

export default function ChatLog({ messages, currentTranscript }: ChatLogProps) {
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, currentTranscript]);

  if (messages.length === 0 && !currentTranscript) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <p className="text-slate-600 text-sm italic">
          Start speaking to begin a conversation...
        </p>
      </div>
    );
  }

  return (
    <div
      ref={scrollRef}
      className="flex-1 overflow-y-auto space-y-4 pr-2 scrollbar-thin scrollbar-thumb-slate-700 scrollbar-track-transparent"
    >
      {messages.map((msg) => (
        <div
          key={msg.id}
          className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
        >
          <div
            className={`max-w-[80%] px-4 py-3 rounded-2xl text-sm leading-relaxed transition-all duration-300 animate-[fadeIn_0.3s_ease-out]
              ${
                msg.role === "user"
                  ? "bg-blue-600/20 text-blue-100 border border-blue-500/20 rounded-br-md"
                  : "bg-slate-800/60 text-slate-200 border border-slate-700/30 rounded-bl-md backdrop-blur-sm"
              }
            `}
          >
            <div className="flex items-center gap-2 mb-1">
              <span className="text-[10px] font-semibold uppercase tracking-widest opacity-50">
                {msg.role === "user" ? "You" : "Nova"}
              </span>
              <span className="text-[10px] opacity-30">
                {new Date(msg.timestamp).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </span>
            </div>
            {msg.text}
          </div>
        </div>
      ))}

      {/* Live transcript indicator */}
      {currentTranscript && (
        <div className="flex justify-end">
          <div className="max-w-[80%] px-4 py-3 rounded-2xl rounded-br-md text-sm bg-blue-600/10 text-blue-200/60 border border-blue-500/10 border-dashed">
            <div className="flex items-center gap-2 mb-1">
              <span className="text-[10px] font-semibold uppercase tracking-widest opacity-50">
                You (live)
              </span>
              <span className="inline-block w-1.5 h-1.5 rounded-full bg-cyan-400 animate-pulse" />
            </div>
            {currentTranscript}
          </div>
        </div>
      )}
    </div>
  );
}
