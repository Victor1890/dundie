import { ArrowRight } from "lucide-react";
import type { GrammarInsight } from "../store/call.store";

const suggestionLabel = {
	correction: "Correction",
	vocabulary: "Vocabulary",
	tip: "Tip",
} as const;

interface GrammarLabPanelProps {
	insights: GrammarInsight[];
}

export function GrammarLabPanel({ insights }: GrammarLabPanelProps) {
	return (
		<div
			role="tabpanel"
			id="panel-insights"
			aria-label="Grammar Lab"
			className="absolute inset-0 overflow-y-auto px-gutter py-6 split:px-[clamp(1rem,1.7vw,1.5rem)]"
		>
			<h2 className="m-0 text-card-title font-medium tracking-snug">Grammar insights</h2>
			<p className="m-0 mt-1.5 text-ui text-muted">
				Corrections and vocabulary suggestions from your live conversation.
			</p>

			{!insights.length && (
				<p className="m-0 mt-6 border-t border-dotted border-rule pt-6 text-ui text-muted">
					No insights yet. Start speaking to see personalized feedback.
				</p>
			)}

			{insights.map((insight) => (
				<div key={insight.id} className="mt-6 border-t border-dotted border-rule pt-6">
					<div className="mb-2 text-xs font-medium tracking-label text-muted uppercase">You said</div>
					<p className="m-0 text-xl leading-normal tracking-snug">{insight.original}</p>
					{insight.corrected !== insight.original && (
						<p className="m-0 mt-2 w-fit rounded-lg bg-accent-wash px-1.5 text-xl leading-normal font-semibold tracking-snug">
							{insight.corrected}
						</p>
					)}

					{insight.suggestions.map((sug) => (
						<div key={`${sug.type}:${sug.original}:${sug.replacement}`} className="mt-4.5">
							<span className="inline-flex min-h-8.5 flex-wrap items-center gap-x-2.5 rounded-full border border-accent-soft bg-white px-3.5 py-1 text-sm">
								<s className="text-muted">{sug.original}</s>
								<ArrowRight aria-hidden="true" className="size-3.5 text-accent-deep" />
								<strong className="font-semibold">{sug.replacement}</strong>
							</span>
							<p className="m-0 mt-2 text-sm text-muted">
								{suggestionLabel[sug.type]}: {sug.explanation}
							</p>
						</div>
					))}
				</div>
			))}
		</div>
	);
}
