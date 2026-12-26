import { Clock, Headphones, Lock, Phone } from "lucide-react";
import { Button } from "@/shared/components/common/button";
import { Sphere } from "@/shared/components/sphere";
import { Notice } from "./Notice";

const EXPECT = [
	{ icon: Headphones, text: "Dundie uses your microphone. Headphones and a quiet room help." },
	// shortcut: the backend's default limits, copied. Read them from the server if anyone changes CALL_*_LIMIT_S.
	{ icon: Clock, text: "A call lasts up to 15 minutes. It ends sooner if you are silent for 3 minutes." },
	{ icon: Lock, text: "Calls are not saved." },
];

interface StartCallScreenProps {
	onStartCall: () => void;
	notice?: string | null;
}

export function StartCallScreen({ onStartCall, notice }: StartCallScreenProps) {
	return (
		<div className="flex min-h-full flex-col justify-center gap-[clamp(1.25rem,6vh,3.5rem)] px-gutter py-[clamp(1rem,5vh,2.5rem)]">
			<div
				aria-hidden="true"
				className="flex items-center justify-between text-[min(17.5vw,22vh,var(--text-display))] leading-none font-light tracking-huge text-line select-none"
			>
				<div className="flex items-center">
					Eimy
					<Sphere variant="apricot" pulse className="ml-[-0.2em] size-[1em]" />
				</div>
				<div className="ml-auto flex items-center">
					<Sphere variant="sage" className="z-1 mr-[-0.2em] size-[.46em]" />
					You
				</div>
			</div>

			<div className="flex flex-wrap items-start justify-between gap-x-14 split:flex-nowrap gap-y-6">
				<div className="min-w-0 shrink grow basis-80">
					<h1
						id="start-title"
						tabIndex={-1}
						aria-labelledby={notice ? "start-title start-notice" : undefined}
						className="m-0 outline-none text-headline leading-[1.02] font-normal tracking-display"
					>
						Start a call
						<span className="block text-stone">with Eimy.</span>
					</h1>
				</div>
				<div className="flex min-w-0 shrink basis-lead flex-col items-start gap-6">
					<p className="m-0 mt-2 text-lead leading-[1.6] text-muted">
						Eimy is your AI English teacher. Say hello to start, and she answers you in real time. You can interrupt her
						at any moment.
					</p>
					{notice && <Notice id="start-notice">{notice}</Notice>}
					<Button onClick={onStartCall} size="lg">
						<Phone className="size-5" />
						Start call
					</Button>
					<ul aria-label="What to expect" className="m-0 flex list-none flex-col gap-2 p-0 text-ui text-muted">
						{EXPECT.map(({ icon: Icon, text }) => (
							<li key={text} className="flex items-start gap-2.5">
								<Icon aria-hidden="true" strokeWidth={1.8} className="mt-0.5 size-4.5 shrink-0" />
								{text}
							</li>
						))}
					</ul>
				</div>
			</div>
		</div>
	);
}
