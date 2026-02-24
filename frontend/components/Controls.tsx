"use client";

interface ControlsProps {
  state: "idle" | "loading" | "listening" | "transcribing" | "thinking" | "speaking";
  isConnected: boolean;
  onToggleListening: () => void;
  onConnect: () => void;
  onDisconnect: () => void;
}

export default function Controls({
  state,
  isConnected,
  onToggleListening,
  onConnect,
  onDisconnect,
}: ControlsProps) {
  const isListening = state === "listening";
  const isBusy = state === "transcribing" || state === "thinking" || state === "speaking";
  const isLoading = state === "loading";

  return (
    <div className="flex flex-col items-center gap-4">
      {/* Main mic button */}
      {isConnected ? (
        <button
          onClick={onToggleListening}
          disabled={isBusy || isLoading}
          className={`group relative w-16 h-16 rounded-full flex items-center justify-center transition-all duration-300
            ${
              isListening
                ? "bg-red-500/20 border-2 border-red-400 shadow-lg shadow-red-500/20 hover:bg-red-500/30"
                : isBusy || isLoading
                  ? "bg-slate-800/50 border-2 border-slate-700 cursor-not-allowed opacity-50"
                  : "bg-cyan-500/20 border-2 border-cyan-400/60 shadow-lg shadow-cyan-500/10 hover:bg-cyan-500/30 hover:border-cyan-400 hover:shadow-cyan-500/20"
            }
          `}
          title={isListening ? "Stop listening" : "Start listening"}
        >
          {/* Mic icon */}
          {isListening ? (
            <svg className="w-6 h-6 text-red-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" />
            </svg>
          ) : (
            <svg className="w-6 h-6 text-cyan-400 group-hover:text-cyan-300 transition-colors" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 18.75a6 6 0 006-6v-1.5m-6 7.5a6 6 0 01-6-6v-1.5m6 7.5v3.75m-3.75 0h7.5M12 15.75a3 3 0 01-3-3V4.5a3 3 0 116 0v8.25a3 3 0 01-3 3z" />
            </svg>
          )}

          {/* Pulse ring when listening */}
          {isListening && (
            <span className="absolute inset-0 rounded-full border-2 border-red-400/50 animate-ping" />
          )}
        </button>
      ) : (
        <button
          onClick={onConnect}
          className="px-6 py-3 rounded-full bg-gradient-to-r from-cyan-500 to-blue-600 text-white font-medium
            shadow-lg shadow-cyan-500/20 hover:shadow-cyan-500/30 hover:scale-105 transition-all duration-300
            border border-cyan-400/20"
        >
          Connect to Nova
        </button>
      )}

      {/* Status bar */}
      <div className="flex items-center gap-3">
        {/* Connection indicator */}
        <div className="flex items-center gap-1.5">
          <span
            className={`w-2 h-2 rounded-full transition-colors duration-300
              ${isConnected ? "bg-emerald-400 shadow-sm shadow-emerald-400/50" : "bg-slate-600"}
            `}
          />
          <span className="text-[11px] text-slate-500">
            {isConnected ? "Connected" : "Disconnected"}
          </span>
        </div>

        {/* Disconnect button */}
        {isConnected && (
          <button
            onClick={onDisconnect}
            className="text-[11px] text-slate-600 hover:text-slate-400 transition-colors underline underline-offset-2"
          >
            Disconnect
          </button>
        )}
      </div>

      {/* Keyboard hint */}
      {isConnected && !isBusy && !isLoading && (
        <p className="text-[11px] text-slate-600">
          {isListening ? "Click to stop • Speech auto-detected by VAD" : "Click mic to start talking"}
        </p>
      )}
    </div>
  );
}
