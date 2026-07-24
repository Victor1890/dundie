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

				<Button
					onClick={onStartCall}
					disabled={isStarting}
					className="w-42.5 h-12 flex justify-center items-center duration-300 gap-2 transition-all px-8 py-4 bg-foreground hover:bg-primary text-primary-foreground rounded-full text-lg hover:scale-105"
				>
					<Phone className="size-5" />
					{isStarting ? "Connecting..." : "Start Call"}
				</Button>
			</div>
		</div>
	);
}
