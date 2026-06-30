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
		return currentTime >= line.time && (!nextLine || currentTime < nextLine.time);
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
			style={{
				maskImage: "linear-gradient(to bottom, transparent 0%, black 15%, black 85%, transparent 100%)",
				WebkitMaskImage: "linear-gradient(to bottom, transparent 0%, black 15%, black 85%, transparent 100%)",
			}}
			className="h-full overflow-y-auto scrollbar-hide px-6 py-10"
		>
			<div className="flex flex-col gap-6 py-20">
				{lyrics.map((line, index) => {
					const isActive = index === currentLineIndex;
					const isPast = index < currentLineIndex;

					return (
						<div
							key={`${line.text}-${line.time}-${line.id}`}
							ref={isActive ? activeLineRef : null}
							className={cn(
								"text-[28px] leading-[1.14] font-semibold tracking-[-0.374px] transition-all duration-500 ease-out",
								isActive && "text-lyrics-highlight scale-[1.02] origin-left",
								(isPast || !isActive) && "text-lyrics-text opacity-60",
							)}
						>
							<span
								className={cn(
									"inline-block transition-all duration-300",
									isActive && "border-b-2 border-lyrics-highlight pb-1",
								)}
							>
								{line.text}
							</span>
						</div>
					);
				})}
			</div>
		</div>
	);
}
