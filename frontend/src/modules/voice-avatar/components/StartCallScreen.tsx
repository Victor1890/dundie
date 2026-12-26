import { Phone } from "lucide-react";
import { Button } from "@/shared/components/button";
import { Sphere } from "@/shared/components/sphere";
import { Notice } from "./Notice";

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
					<h1 className="m-0 text-headline leading-[1.02] font-normal tracking-display">
						Start a call
						<span className="block text-stone">with Eimy.</span>
					</h1>
				</div>
				<div className="flex min-w-0 shrink basis-lead flex-col items-start gap-6">
					<p className="m-0 mt-2 text-lead leading-[1.6] text-muted">
						Eimy is your AI English teacher. Speak out loud, and she answers you in real time.
					</p>
					{notice && <Notice>{notice}</Notice>}
					<Button onClick={onStartCall} size="lg">
						<Phone className="size-5" />
						Start call
					</Button>
				</div>
			</div>
		</div>
	);
}
