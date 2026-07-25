import type { ILyric } from "@/modules/voice-avatar/store/lyric.store";
import { LyricsDisplay } from "./LyricsDisplay";

interface TranscriptTabProps {
	lyrics: ILyric[];
	currentTime: number;
}

export function TranscriptTab({ lyrics, currentTime }: TranscriptTabProps) {
	return (
		<div role="tabpanel" id="panel-transcript" className="h-full relative flex flex-col justify-between bg-card">
			<div className="flex-1 overflow-y-auto min-h-0">
				<LyricsDisplay currentTime={currentTime} lyrics={lyrics} />
			</div>
		</div>
	);
}
