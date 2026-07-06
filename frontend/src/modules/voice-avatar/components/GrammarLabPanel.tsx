import { BookOpen, HelpCircle } from "lucide-react";
import type { ILyric } from "@/modules/voice-avatar/store/lyric.store";

interface GrammarLabPanelProps {
	lyrics: ILyric[];
}

export function GrammarLabPanel({ lyrics }: GrammarLabPanelProps) {
	return (
		<div role="tabpanel" id="panel-insights" className="h-full overflow-y-auto p-5 space-y-4">
			<div className="space-y-1.5 border-b border-border pb-3">
				<h4 className="text-sm font-bold text-foreground flex items-center gap-1.5">
					<BookOpen className="w-4 h-4 text-info" />
					Active Grammar Suggestions
				</h4>
				<p className="text-xs text-muted-foreground">
					Dynamic corrections for your live conversations. Keep practicing to generate insights!
				</p>
			</div>

			{lyrics.length ? (
				<div className="flex flex-col items-center justify-center py-16 text-center space-y-2">
					<HelpCircle className="w-8 h-8 text-muted-foreground/60 animate-pulse" />
					<span className="text-xs font-medium text-muted-foreground">No suggestions recorded yet</span>
				</div>
			) : (
				<div className="space-y-3 animate-in fade-in duration-300">
					<div className="p-4 bg-background/60 border border-border/80 rounded-2xl space-y-2.5">
						<div className="flex items-center justify-between">
							<span className="text-xs font-bold text-primary uppercase tracking-wider bg-primary/10 px-2 py-0.5 rounded-md">
								Grammar Tip
							</span>
							<span className="text-xs font-mono text-muted-foreground">Live Feedback</span>
						</div>
						<div className="text-sm space-y-1.5">
							<div className="text-muted-foreground line-through">"I has a wonderful experience"</div>
							<div className="text-success font-semibold flex items-center gap-1">
								<span>→ "I had a wonderful experience"</span>
							</div>
						</div>
						<p className="text-xs text-muted-foreground mt-1 leading-relaxed border-t border-border pt-2">
							Use past tense "had" when describing a finished experience.
						</p>
					</div>

					<div className="p-4 bg-background/60 border border-border/80 rounded-2xl space-y-2.5">
						<div className="flex items-center justify-between">
							<span className="text-xs font-bold text-info uppercase tracking-wider bg-info/10 px-2 py-0.5 rounded-md">
								Vocabulary
							</span>
							<span className="text-xs font-mono text-muted-foreground">Interactive</span>
						</div>
						<div className="space-y-1">
							<p className="text-xs font-bold text-foreground uppercase tracking-wider">Word of the Day</p>
							<div className="text-sm font-bold text-info">Perspicuous</div>
							<p className="text-xs text-muted-foreground leading-relaxed mt-1">
								Clearly expressed; easy to understand. Try using this in your next response!
							</p>
						</div>
					</div>
				</div>
			)}
		</div>
	);
}
