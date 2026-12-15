import { useEffect, useRef } from "react";
import { cn } from "@/modules/ui/utils";
import type { ILyric } from "@/modules/voice-avatar/store/lyric.store";

interface LyricsDisplayProps {
  lyrics: ILyric[];
  currentTime: number;
}

export function LyricsDisplay({ lyrics, currentTime }: LyricsDisplayProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const activeLineRef = useRef<HTMLDivElement>(null);

  const currentLineIndex = lyrics.findIndex((line, index) => {
    const nextLine = lyrics[index + 1];
    return (
      currentTime >= line.time && (!nextLine || currentTime < nextLine.time)
    );
  });

  useEffect(() => {
    if (activeLineRef.current && containerRef.current) {
      const container = containerRef.current;
      const activeLine = activeLineRef.current;

      const containerHeight = container.clientHeight;
      const lineTop = activeLine.offsetTop;
      const lineHeight = activeLine.offsetHeight;

      const scrollTo = lineTop - containerHeight / 2 + lineHeight / 2;

      container.scrollTo({
        top: scrollTo,
        behavior: "smooth",
      });
    }
  }, [currentLineIndex]);

  return (
    <div
      ref={containerRef}
      className="lyrics-mask h-full overflow-y-auto scrollbar-hide px-6 py-10"
    >
      <div className="flex flex-col gap-6 py-20" aria-live="polite">
        {lyrics.map((line, index) => {
          const isActive = index === currentLineIndex;
          const isPast = index < currentLineIndex;

          return (
            <div
              key={`${line.text}-${line.time}-${line.id}`}
              ref={isActive ? activeLineRef : null}
              className={cn(
                "text-2xl md:text-3xl leading-snug font-normal tracking-tight transition-all duration-500 ease-out",
                isActive && "text-foreground",
                (isPast || !isActive) && "text-gray-500",
              )}
            >
              <span className="inline-block transition-all duration-300">
                {line.speaker === "you" ? `You: ${line.text}` : line.text}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
