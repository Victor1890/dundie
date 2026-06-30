import { Mic, MicOff, PhoneOff } from "lucide-react";
import { Button } from "@/modules/ui/components/button";
import { Divider } from "@/modules/ui/components/divider";
import { cn } from "@/modules/ui/utils";

interface CallControlsProps {
	isMuted: boolean;
	isListening: boolean;
	onMute: () => void;
	onEndCall: () => void;
}

export function CallControls({ isMuted, isListening, onMute, onEndCall }: CallControlsProps) {
	return (
		<div className="flex items-center justify-center gap-2 px-6 py-3 max-w-full w-full">
			<div className="flex items-center justify-center gap-2 bg-foreground backdrop-blur-sm px-6 py-3 rounded-lg">
				<Button
					onClick={onMute}
					className={cn(
						"relative w-auto flex justify-center items-center duration-300 gap-2 transition-all px-10 py-6 border-none bg-foreground hover:bg-primary text-black",
						// isMuted
						// 	? "bg-destructive/10 text-destructive"
						// 	: "hover:bg-muted text-foreground",
					)}
				>
					{isMuted ? (
						<MicOff className="size-5" />
					) : (
						<Mic className={cn("size-5", isListening && "text-primary animate-pulse")} />
					)}
					<span className="text-sm font-medium">{isMuted ? "Unmute" : "Mute"}</span>
				</Button>

				<Divider orientation="vertical" className="h-6" />

				<Button
					onClick={onEndCall}
					className="relative w-auto flex justify-center items-center duration-300 gap-2 transition-all px-10 py-6 bg-foreground hover:bg-primary text-black"
				>
					<PhoneOff className="size-5 stroke-destructive" />
					<span className="text-sm font-medium">End call</span>
				</Button>
			</div>
		</div>
	);
}
