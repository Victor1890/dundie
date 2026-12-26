import { useEffect, useRef } from "react";
import { cn } from "@/shared/utils";
import type { Turn } from "../store/call.store";

const SPEAKER_LABEL = { you: "You", eimy: "Eimy" } as const;

interface TranscriptProps {
	turns: Turn[];
	/** Eimy's words for the reply in progress. */
	liveText?: string;
	/** The call is over: a page to read from the top, not a list to follow. */
	ended?: boolean;
}

export function Transcript({ turns, liveText = "", ended = false }: TranscriptProps) {
	const scrollRef = useRef<HTMLElement>(null);
	const shown = liveText ? [...turns, { id: "live", speaker: "eimy" as const, text: liveText }] : turns;

	// Follow new words, until the learner scrolls up to reread. Back at the end, follow again.
	const following = useRef(true);
	const lastTop = useRef(0);
	const trackScroll = (el: HTMLElement) => {
		if (el.scrollHeight - el.scrollTop - el.clientHeight < 40) following.current = true;
		else if (el.scrollTop < lastTop.current) following.current = false;
		lastTop.current = el.scrollTop;
	};

	useEffect(() => {
		const el = scrollRef.current;
		if (el && !ended && following.current) el.scrollTop = el.scrollHeight;
	}, [turns, liveText, ended]);

	return (
		<section
			ref={scrollRef}
			onScroll={(e) => trackScroll(e.currentTarget)}
			aria-label="Transcript"
			// biome-ignore lint/a11y/noNoninteractiveTabindex: a scroll area must be reachable by keyboard
			tabIndex={0}
			className="absolute inset-0 scroll-smooth overflow-y-auto px-gutter py-[clamp(.75rem,3vh,1.5rem)] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ink motion-reduce:scroll-auto split:px-[clamp(1rem,1.7vw,1.5rem)]"
		>
			{!shown.length && <p className="m-0 max-w-70 text-ui text-muted">What you and Eimy say shows up here.</p>}
			{/* Not a live region: a screen reader would talk over Eimy. */}
			<ol className="m-0 flex list-none flex-col gap-6 p-0">
				{shown.map((turn) => (
					<li
						key={turn.id}
						className={cn(
							"max-w-[92%]",
							turn.speaker === "eimy" && "self-end rounded-card border border-sand-deep bg-warm px-5.5 pt-5 pb-5.5",
						)}
					>
						<div className="mb-2 text-xs font-medium tracking-label text-muted uppercase">
							{SPEAKER_LABEL[turn.speaker]}
						</div>
						<p className="m-0 text-xl leading-normal tracking-snug wrap-anywhere">
							{turn.id === "live" ? <LiveWords text={turn.text} /> : turn.text}
						</p>
					</li>
				))}
			</ol>
		</section>
	);
}

/** Marks the word Eimy is saying now. */
function LiveWords({ text }: { text: string }) {
	const at = text.trimEnd().lastIndexOf(" ") + 1;

	return (
		<>
			{text.slice(0, at)}
			<span className="-mr-1 rounded-lg bg-accent-peach px-1">{text.slice(at)}</span>
		</>
	);
}
