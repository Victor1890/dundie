import { BookOpen } from "lucide-react";
import type { ILyric } from "@/modules/voice-avatar/store/lyric.store";

interface GrammarLabPanelProps {
	lyrics: ILyric[];
}

export function GrammarLabPanel({ lyrics }: GrammarLabPanelProps) {
	return (
		<div role="tabpanel" id="panel-insights" className="h-full overflow-y-auto p-5 space-y-4 bg-card">
			<div className="space-y-1.5 border-b border-hairline pb-3">
				<h4 className="text-sm font-semibold text-foreground flex items-center gap-1.5">
					<BookOpen className="w-4 h-4 text-muted-foreground" />
					Grammar insights
				</h4>
				<p className="text-xs text-muted-foreground">
					Corrections and vocabulary suggestions from your live conversation.
				</p>
			</div>

			<div className="flex flex-col items-center justify-center py-16 text-center space-y-3 bg-card border border-hairline rounded-lg px-4">
				<BookOpen className="w-8 h-8 text-muted-foreground/60" />
				<div className="space-y-1">
					<p className="text-sm font-medium text-foreground">No insights yet</p>
					<p className="text-xs text-muted-foreground">Start speaking to see personalized feedback.</p>
				</div>
			</div>

			{/* Lyrics are accepted as a prop for future data integration. */}
			{lyrics.length > 0 && <span className="sr-only">{lyrics.length} transcript entries available</span>}
		</div>
	);
}
