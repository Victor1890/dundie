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
			<div className="flex items-center justify-center gap-2 bg-card backdrop-blur-sm px-6 py-3 rounded-lg">
				<Button
					onClick={onMute}
					aria-pressed={isMuted}
					variant={isMuted ? "destructive" : "ghost"}
					className={cn(
						isMuted
							? "text-destructive-foreground hover:bg-destructive/90"
							: "text-foreground hover:bg-muted hover:text-foreground dark:hover:bg-muted dark:hover:text-foreground",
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

				<Button onClick={onEndCall} variant="ghost" className="hover:bg-destructive/10 hover:text-destructive dark:hover:bg-destructive/10 dark:hover:text-destructive">
					<PhoneOff className="size-5" />
					<span className="text-sm font-medium">End call</span>
				</Button>
			</div>
		</div>
	);
}
