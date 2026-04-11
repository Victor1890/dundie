"use client";

import { cn } from "@/modules/ui/utils";
import { useEffect, useState } from "react";

interface VoiceAvatarProps {
  isPlaying: boolean;
}

export function VoiceAvatar({ isPlaying }: VoiceAvatarProps) {
  const [pulseScale, setPulseScale] = useState(1);

  useEffect(() => {
    if (!isPlaying) {
      setPulseScale(1);
      return;
    }

    const interval = setInterval(() => {
      setPulseScale(1 + Math.random() * 0.15);
    }, 200);

    return () => clearInterval(interval);
  }, [isPlaying]);

  return (
    <div className="flex flex-col items-center gap-4">
      <div className="relative">
        {/* Outer ring */}
        <div
          className={cn(
            "absolute inset-0 rounded-full border border-avatar-color/20 transition-transform duration-500",
            isPlaying ? "animate-pulse scale-[1.4]" : "scale-[1.3]",
          )}
        />

        {/* Pulse effect */}
        <div
          className={cn(
            "absolute inset-0 rounded-full bg-avatar-color/10 transition-all duration-200",
          )}
          style={{
            transform: `scale(${pulseScale * 1.2})`,
          }}
        />

        <div
          className={cn(
            "relative w-32 h-32 md:w-44 md:h-44 rounded-full transition-transform duration-200",
            "bg-linear-to-br from-avatar-color to-avatar-color/80",
            "shadow-lg shadow-avatar-color/20",
          )}
          style={{
            transform: `scale(${isPlaying ? pulseScale : 1})`,
          }}
        />
      </div>
    </div>
  );
}
