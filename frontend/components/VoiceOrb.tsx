"use client";

interface VoiceOrbProps {
  state: "idle" | "loading" | "listening" | "transcribing" | "thinking" | "speaking";
  isSpeechActive: boolean;
}

const stateConfig = {
  idle: {
    color: "from-slate-600 to-slate-800",
    glow: "shadow-slate-500/20",
    label: "Ready",
    pulse: false,
  },
  loading: {
    color: "from-amber-500 to-orange-600",
    glow: "shadow-amber-500/30",
    label: "Loading Models...",
    pulse: true,
  },
  listening: {
    color: "from-cyan-400 to-blue-600",
    glow: "shadow-cyan-400/40",
    label: "Listening...",
    pulse: true,
  },
  transcribing: {
    color: "from-violet-400 to-purple-600",
    glow: "shadow-violet-400/30",
    label: "Transcribing...",
    pulse: true,
  },
  thinking: {
    color: "from-emerald-400 to-teal-600",
    glow: "shadow-emerald-400/30",
    label: "Thinking...",
    pulse: true,
  },
  speaking: {
    color: "from-rose-400 to-pink-600",
    glow: "shadow-rose-400/40",
    label: "Speaking...",
    pulse: true,
  },
};

export default function VoiceOrb({ state, isSpeechActive }: VoiceOrbProps) {
  const config = stateConfig[state] || stateConfig.idle;
  const isActive = state === "listening" && isSpeechActive;

  return (
    <div className="relative flex flex-col items-center gap-6">
      {/* Outer glow ring */}
      <div className="relative">
        {/* Ambient glow */}
        <div
          className={`absolute inset-0 rounded-full bg-gradient-to-br ${config.color} blur-3xl opacity-30 transition-all duration-700
            ${config.pulse ? "animate-pulse" : ""}
            ${isActive ? "scale-125 opacity-50" : ""}
          `}
          style={{ width: "220px", height: "220px", margin: "-30px" }}
        />

        {/* Outer ring */}
        <div
          className={`relative w-40 h-40 rounded-full transition-all duration-500
            ${config.pulse ? "animate-[spin_8s_linear_infinite]" : ""}
          `}
        >
          <div
            className={`absolute inset-0 rounded-full bg-gradient-to-br ${config.color} opacity-20
              ${isActive ? "animate-ping" : ""}
            `}
          />

          {/* Inner orb */}
          <div
            className={`absolute inset-3 rounded-full bg-gradient-to-br ${config.color}
              shadow-2xl ${config.glow} transition-all duration-500
              backdrop-blur-sm border border-white/10
              ${config.pulse ? "animate-[pulse_2s_ease-in-out_infinite]" : ""}
              ${isActive ? "scale-110" : ""}
            `}
          >
            {/* Glass highlight */}
            <div className="absolute inset-0 rounded-full overflow-hidden">
              <div className="absolute top-2 left-4 right-4 h-1/3 bg-gradient-to-b from-white/20 to-transparent rounded-full" />
            </div>

            {/* Inner glow dot */}
            <div className="absolute inset-0 flex items-center justify-center">
              <div
                className={`w-4 h-4 rounded-full bg-white/40 blur-sm transition-all duration-300
                  ${isActive ? "w-6 h-6 bg-white/60" : ""}
                  ${state === "speaking" ? "animate-[ping_1s_ease-in-out_infinite]" : ""}
                `}
              />
            </div>
          </div>
        </div>

        {/* Ripple rings for speaking */}
        {state === "speaking" && (
          <>
            <div className="absolute inset-0 rounded-full border-2 border-rose-400/20 animate-[ping_2s_ease-out_infinite]" />
            <div className="absolute inset-0 rounded-full border border-rose-400/10 animate-[ping_2s_ease-out_0.5s_infinite]" />
          </>
        )}
      </div>

      {/* State label */}
      <span
        className={`text-sm font-medium tracking-wider uppercase transition-colors duration-500
          ${state === "idle" ? "text-slate-500" : "text-slate-300"}
        `}
      >
        {config.label}
      </span>
    </div>
  );
}
