import { AudioWaveform, User } from "lucide-react";
import { ASSISTANT_NAME } from "@/modules/voice-avatar/constant";
import { useVoiceChatStore } from "@/modules/voice-avatar/store";
import { formatDuration } from "@/modules/voice-avatar/utils/format";

export function Header() {
	const { callDuration } = useVoiceChatStore();

	return (
		<header className="bg-background">
			<div className="layout-container bg-card/30">
				<div className="relative z-10 px-5 py-4 md:p-4 shrink-0 flex justify-between items-center h-20.5">
					<div className="flex items-center gap-2">
						<AudioWaveform className="size-5 stroke-foreground" />
						<span className="text-sm font-medium text-foreground">Dundie</span>
					</div>

					<div className="flex items-center justify-center flex-col gap-">
						<div className="flex items-center justify-center gap-2 text-avatar-color-foreground">
							<span className="text-2xl font-semibold">{ASSISTANT_NAME}</span>
							<span className="text-2xl font-semibold">{formatDuration(callDuration)}</span>
						</div>
						<p className="text-sm font-normal leading-6 text-avatar-color-foreground/70">by Victor1890</p>
					</div>

					<div className="flex items-center gap-2">
						<div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center">
							<User className="w-4 h-4 text-muted-foreground" />
						</div>
					</div>
				</div>
			</div>
		</header>
	);
}
