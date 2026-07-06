import type { ILyric } from "@/modules/voice-avatar/store/lyric.store";
import { LyricsDisplay } from "./LyricsDisplay";

interface TranscriptTabProps {
	lyrics: ILyric[];
	currentTime: number;
}

export function TranscriptTab({ lyrics, currentTime }: TranscriptTabProps) {
	return (
		<div role="tabpanel" id="panel-transcript" className="h-full relative flex flex-col justify-between">
			<div className="absolute top-0 inset-x-0 h-8 bg-linear-to-b from-card/80 to-transparent pointer-events-none z-10" />
			<div className="flex-1 overflow-y-auto">
				<LyricsDisplay currentTime={currentTime} lyrics={lyrics} />
			</div>
			<div className="absolute bottom-0 inset-x-0 h-8 bg-linear-to-t from-card/80 to-transparent pointer-events-none z-10" />
		</div>
	);
}
