import { useRef, useState } from "react";
import { Button } from "@/shared/components/common/button";
import { TextButton } from "@/shared/components/common/text-button";
import { cn } from "@/shared/utils";
import { ExampleConversation } from "./ExampleConversation";

const IDEAS = [
	"Hi Eimy! Can I tell you about my day?",
	"Hi Eimy! Can we practice an interview?",
	"Hi Eimy! Ask me about my hobbies.",
	"Hi Eimy! Let me describe a movie.",
];

interface StartCallScreenProps {
	/** The browser is opening the mic, and may be asking the learner to allow it. */
	waiting: boolean;
	/** Why the last call did not start. */
	notice?: string | null;
	onStartCall: () => void;
	onCancel: () => void;
}

export function StartCallScreen({ waiting, notice, onStartCall, onCancel }: StartCallScreenProps) {
	const [idea, setIdea] = useState(0);
	const startRef = useRef<HTMLButtonElement>(null);

	return (
		<div className="@container px-gutter py-[clamp(.75rem,2.6vh,1.5rem)]">
			{/* Wide: the example fills the page, and the call button sits in the empty space under its first line. */}
			<div className="flex flex-col lg:grid lg:grid-cols-[35cqw_1fr] lg:grid-rows-[auto_calc(3.875rem+234*100cqw/1200)_auto_1fr]">
				<h1
					id="start-title"
					tabIndex={-1}
					aria-labelledby={waiting || notice ? "start-title start-note" : undefined}
					className="col-span-full m-0 mb-2 text-lead font-normal tracking-[-0.01em] outline-none"
				>
					Talk with Eimy, your AI English teacher. She fixes your English as you speak.
				</h1>

				<ExampleConversation className="lg:col-span-full lg:row-span-3 lg:row-start-2" />

				{/* Sticky, so starting a call never scrolls out of reach on a small screen. */}
				<div className="sticky bottom-0 z-2 -mx-1 flex flex-col items-start bg-cream px-1 pt-3 pb-2 lg:static lg:col-start-1 lg:row-start-3 lg:bg-transparent lg:pt-0">
					<Button
						ref={startRef}
						size="lg"
						aria-disabled={waiting}
						onClick={() => {
							if (!waiting) onStartCall();
						}}
						className="font-medium aria-disabled:translate-y-0 aria-disabled:cursor-default aria-disabled:border-sand aria-disabled:bg-sand aria-disabled:text-muted sm:h-16 sm:px-10 sm:text-xl sm:tracking-[-0.01em]"
					>
						{waiting ? "Waiting for microphone…" : "Start call"}
					</Button>
					<div className="flex flex-wrap items-center gap-x-5 lg:flex-col lg:items-start">
						<p
							id="start-note"
							role="status"
							className={cn("m-0 mt-2 lg:mt-3", waiting || notice ? "text-ink" : "text-muted")}
						>
							{waiting
								? "If asked, choose Allow, so Eimy can hear you."
								: (notice ?? "Your browser may ask to use your microphone.")}
						</p>
						{waiting && (
							<TextButton
								onClick={() => {
									onCancel();
									startRef.current?.focus();
								}}
							>
								Cancel
							</TextButton>
						)}
					</div>
				</div>

				{/* `z-1` keeps it clickable: the example's empty space covers it. */}
				<div className="flex flex-col items-start pt-4 lg:z-1 lg:col-start-1 lg:row-start-4">
					<p className="m-0 text-muted">Not sure how to begin? Say this:</p>
					<p aria-live="polite" className="m-0 text-[1.1875rem] tracking-[-0.015em]">
						“{IDEAS[idea]}”
					</p>
					<TextButton onClick={() => setIdea((idea + 1) % IDEAS.length)}>Another idea</TextButton>
					{/* shortcut: the backend's default limits, copied. Read them from the server if anyone changes CALL_*_LIMIT_S. */}
					<p className="m-0 mt-3 text-ui text-muted">
						A call lasts up to 15 minutes, ends after 3 minutes of silence, is not saved, and works best with headphones
						in a quiet room.
					</p>
				</div>
			</div>
		</div>
	);
}
