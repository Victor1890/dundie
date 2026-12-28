import { useRef, useState } from "react";
import { Button } from "@/shared/components/common/button";
import { TextButton } from "@/shared/components/common/text-button";
import { cn } from "@/shared/utils";
import type { CallStatus } from "../engine";
import { Notice } from "./Notice";

const IDEAS = [
	"Hi Eimy, I’m a little nervous.",
	"Hi Eimy, today was a long day.",
	"Hello! Can we talk about food?",
	"I just watched a good movie.",
];

/** What the button and the note beside it say while a call starts. */
const STARTING = {
	permission: { label: "Waiting for microphone…", note: "If asked, choose Allow, so Eimy can hear you." },
	connecting: { label: "Connecting to Eimy…", note: "This takes a few seconds. Then you speak first." },
};

const LINE = "flex h-[1.72em] items-center border-rule not-first:border-t lg:h-[clamp(6.5rem,15.6vh,8.875rem)]";

interface StartCallScreenProps {
	status: CallStatus;
	/** Why the last call did not start. */
	notice: string | null;
	onStartCall: () => void;
	onCancel: () => void;
}

export function StartCallScreen({ status, notice, onStartCall, onCancel }: StartCallScreenProps) {
	const [idea, setIdea] = useState(0);
	const startRef = useRef<HTMLButtonElement>(null);
	const starting = status === "permission" || status === "connecting" ? STARTING[status] : null;

	return (
		// `--step` is how far each line of the heading moves right. Wide: the rest of the page starts under the third line.
		<div className="@container relative flex min-h-full flex-col [--step:5.2cqw] lg:[--step:17cqw]">
			<h1
				id="start-title"
				tabIndex={-1}
				aria-labelledby={starting || notice ? "start-title start-note" : undefined}
				className="m-0 text-[min(10.2vw,4rem)] leading-none font-normal tracking-display outline-none lg:text-page-title"
			>
				<span className={cn(LINE, "ml-gutter")}>Say it wrong.</span>{" "}
				<span className={cn(LINE, "ml-[calc(var(--spacing-gutter)+var(--step))] text-stone")}>Eimy says it right.</span>{" "}
				<span className={cn(LINE, "ml-[calc(var(--spacing-gutter)+var(--step)*2)] lg:box-content lg:border-b")}>
					You keep talking.
				</span>
			</h1>

			<p className="m-0 border-t border-rule px-gutter pt-4 text-base leading-normal lg:absolute lg:top-0 lg:right-gutter lg:flex lg:h-[clamp(6.5rem,15.6vh,8.875rem)] lg:w-105 lg:items-center lg:border-0 lg:p-0 lg:text-lead lg:leading-normal">
				Eimy is an AI English teacher, and this works like a phone call. You talk, she answers out loud. Mistakes are
				welcome.
			</p>

			<div className="px-gutter pt-6 lg:mt-auto lg:ml-[calc(var(--spacing-gutter)+var(--step)*2)] lg:pl-0">
				<p className="m-0 text-base leading-normal text-muted lg:text-lead lg:leading-normal">
					{status === "connecting" ? "Get ready to say:" : "You speak first. Try saying:"}
				</p>
				<div className="flex flex-wrap items-center gap-x-6 gap-y-0.5">
					<p
						aria-live="polite"
						className="m-0 text-2xl leading-tight tracking-snug lg:text-subheading lg:leading-tight"
					>
						{IDEAS[idea]}
					</p>
					<TextButton onClick={() => setIdea((idea + 1) % IDEAS.length)}>Another idea</TextButton>
				</div>
			</div>

			{/* Sticky, so starting a call never scrolls out of reach on a small screen. */}
			<div className="sticky bottom-0 z-1 mt-auto flex flex-wrap content-start items-center gap-x-2 gap-y-3 bg-cream px-gutter pt-6 pb-4 max-lg:[@media(height>=40rem)]:min-h-44 lg:static lg:mt-[clamp(1rem,4vh,2.5rem)] lg:mb-auto lg:ml-[calc(var(--spacing-gutter)+var(--step)*2)] lg:min-h-18 lg:flex-nowrap lg:gap-x-6 lg:py-0 lg:pl-0">
				<Button
					ref={startRef}
					size="lg"
					aria-disabled={starting !== null}
					onClick={() => {
						if (!starting) onStartCall();
					}}
					className="aria-disabled:translate-y-0 aria-disabled:cursor-default aria-disabled:border-sand aria-disabled:bg-sand aria-disabled:text-muted max-lg:grow max-lg:px-3"
				>
					{starting?.label ?? "Start call"}
				</Button>
				{starting && (
					<Button
						variant="light"
						size="lg"
						onClick={() => {
							onCancel();
							startRef.current?.focus();
						}}
						className="max-lg:px-4 lg:px-6"
					>
						Cancel
					</Button>
				)}
				{/* The box stays while its text changes, or a screen reader may not read the new text. */}
				<div id="start-note" role="status" className="max-lg:basis-full">
					{!starting && notice ? (
						<Notice className="lg:max-w-110">{notice}</Notice>
					) : (
						<p className="m-0 text-ui leading-normal text-muted lg:max-w-65">
							{starting?.note ?? "Your browser may ask for your microphone. Headphones help."}
						</p>
					)}
				</div>
			</div>

			{/* shortcut: the backend's default limits, copied. Read them from the server if anyone changes CALL_*_LIMIT_S. */}
			<p className="m-0 border-t border-line px-gutter py-3.5 text-sm leading-normal text-muted lg:py-4">
				Calls are not saved. A call lasts up to 15 minutes and ends after 3 minutes of silence.
			</p>
		</div>
	);
}
