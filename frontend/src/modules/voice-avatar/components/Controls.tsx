"use client";

import { cn } from "@/modules/ui/utils";
import { Mic, MicOff, PhoneOff } from "lucide-react";

interface CallControlsProps {
  isMuted: boolean;
  isListening: boolean;
  onMute: () => void;
  onEndCall: () => void;
}

export function CallControls({
  isMuted,
  isListening,
  onMute,
  onEndCall,
}: CallControlsProps) {
  return (
    <div className="flex items-center justify-center gap-4">
      <div className="flex items-center gap-2 px-6 py-3 bg-secondary/90 backdrop-blur-sm rounded-full shadow-lg">
        <button
          onClick={onMute}
          className={cn(
            "flex items-center gap-2 px-4 py-2 rounded-full transition-all",
            isMuted
              ? "bg-destructive/10 text-destructive"
              : "hover:bg-muted text-foreground",
          )}
        >
          {isMuted ? (
            <MicOff className="w-5 h-5" />
          ) : (
            <Mic
              className={cn(
                "w-5 h-5",
                isListening && "text-primary animate-pulse",
              )}
            />
          )}
          <span className="text-sm font-medium">
            {isMuted ? "Unmute" : "Mute"}
          </span>
        </button>

        <div className="w-px h-6 bg-border" />

        <button
          onClick={onEndCall}
          className="flex items-center gap-2 px-4 py-2 rounded-full hover:bg-destructive/10 text-destructive transition-all"
        >
          <PhoneOff className="w-5 h-5" />
          <span className="text-sm font-medium">End call</span>
        </button>
      </div>
    </div>
  );
}
