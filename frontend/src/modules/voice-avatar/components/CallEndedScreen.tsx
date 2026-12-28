import { Phone } from "lucide-react";
import { Button } from "@/shared/components/common/button";
import type { Turn } from "../store/call.store";
import { formatDuration } from "../utils/format";
import { Notice } from "./Notice";
import { SidePanel } from "./SidePanel";
import { Transcript } from "./Transcript";

interface CallEndedScreenProps {
	/** Call length in seconds. */
	seconds: number;
	turns: Turn[];
	/** Why the call ended. Null when the learner hung up. */
	notice: string | null;
	onStartCall: () => void;
}

export function CallEndedScreen({ seconds, turns, notice, onStartCall }: CallEndedScreenProps) {
	return (
		<div className="flex min-h-full flex-col split:grid split:h-full split:grid-cols-[minmax(0,1fr)_auto]">
			<section
				aria-label="Call ended"
				className="flex shrink-0 flex-col items-start justify-center gap-6 px-gutter py-[clamp(1rem,4vh,2rem)] only:grow split:overflow-y-auto"
			>
				<h1
					id="ended-title"
					tabIndex={-1}
					aria-labelledby={notice ? "ended-title ended-notice" : undefined}
					className="m-0 outline-none text-heading leading-[1.05] font-normal tracking-heading"
				>
					Call ended.
					<span className="block text-stone tabular-nums">The call lasted {formatDuration(seconds)}.</span>
				</h1>
				{notice && <Notice id="ended-notice">{notice}</Notice>}
				<Button onClick={onStartCall} size="lg">
					<Phone className="size-5" />
					Start call
				</Button>
			</section>

			{turns.length > 0 && (
				<SidePanel
					label="Conversation"
					header={<h2 className="m-0 text-card-title font-medium tracking-snug">Transcript</h2>}
				>
					<Transcript turns={turns} ended />
				</SidePanel>
			)}
		</div>
	);
}
