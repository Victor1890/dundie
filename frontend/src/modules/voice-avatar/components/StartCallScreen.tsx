import { Phone } from "lucide-react";
import { Button } from "@/modules/ui/components/button";
import { VoiceAvatar } from "./Avatar";

interface StartCallScreenProps {
	onStartCall: () => Promise<void>;
	isStarting?: boolean;
}

export function StartCallScreen({ onStartCall, isStarting }: StartCallScreenProps) {
	return (
		<div className="h-full flex flex-col items-center justify-center gap-8 p-6">
			<div className="flex flex-col items-center justify-center gap-10">
				<VoiceAvatar mode="idle" />

				<div className="flex flex-col items-center gap-4">
					<h1 className="text-3xl font-normal tracking-tight text-foreground">Start a call</h1>
					<Button onClick={onStartCall} disabled={isStarting} size="lg" className="w-full max-w-xs">
						<Phone className="size-5" />
						{isStarting ? "Connecting..." : "Start Call"}
					</Button>
				</div>
			</div>
		</div>
	);
}
