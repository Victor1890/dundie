import { useEffect, useRef } from "react";
import type { Turn } from "../store/call.store";

const SPEAKER_LABEL = { you: "You", eimy: "Eimy" } as const;

interface TranscriptProps {
	turns: Turn[];
}

export function Transcript({ turns }: TranscriptProps) {
	const endRef = useRef<HTMLDivElement>(null);

	useEffect(() => {
		endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
	}, [turns]);

	return (
		<div role="tabpanel" id="panel-transcript" className="h-full bg-card">
			<div className="transcript-mask h-full overflow-y-auto scrollbar-hide px-6 py-10">
				<ol className="flex flex-col gap-6 py-20" aria-live="polite">
					{turns.map((turn) => (
						<li key={turn.id} className="space-y-1">
							<span className="text-xs font-mono text-muted-foreground">{SPEAKER_LABEL[turn.speaker]}</span>
							<p className="text-2xl md:text-3xl leading-snug tracking-tight text-foreground">{turn.text}</p>
						</li>
					))}
				</ol>
				<div ref={endRef} />
			</div>
		</div>
	);
}
