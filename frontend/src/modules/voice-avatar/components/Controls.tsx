import { Mic, MicOff, PhoneOff } from "lucide-react";
import { Button } from "@/shared/components/common/button";

interface CallControlsProps {
	isMuted: boolean;
	/** Left out when there is no mic to mute. */
	onMute?: () => void;
	onEndCall: () => void;
}

export function CallControls({ isMuted, onMute, onEndCall }: CallControlsProps) {
	const MicIcon = isMuted ? MicOff : Mic;

	return (
		// Sticky, so muting and hanging up never scroll out of reach.
		<div className="sticky bottom-0 z-1 flex w-full flex-wrap items-center justify-center gap-2 sm:gap-3 bg-cream pt-1 pb-[clamp(.75rem,3vh,2rem)]">
			{onMute && (
				<Button onClick={onMute} variant={isMuted ? "dark" : "light"} className="min-w-31 px-4">
					<MicIcon className="size-4.5" />
					{isMuted ? "Unmute" : "Mute"}
				</Button>
			)}
			<Button onClick={onEndCall} variant="light" className="min-w-31 px-4">
				<PhoneOff className="size-4.5" />
				End call
			</Button>
		</div>
	);
}
