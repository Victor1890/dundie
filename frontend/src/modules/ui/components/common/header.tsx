import { AudioWaveform, LogOut, User } from "lucide-react";
import { useLogout } from "@/modules/auth/hooks";
import { useAuthStore } from "@/modules/auth/store/auth.store";
import { Button } from "@/modules/ui/components/button";
import { ASSISTANT_NAME } from "@/modules/voice-avatar/constant";
import { useVoiceChatStore } from "@/modules/voice-avatar/store";
import { formatDuration } from "@/modules/voice-avatar/utils/format";

export function Header() {
	const { callDuration } = useVoiceChatStore();
	const user = useAuthStore((s) => s.user);
	const logout = useLogout();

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
						{user ? (
							<>
								<span className="text-sm text-muted-foreground hidden sm:inline">{user.email}</span>
								<Button variant="ghost" size="icon" onClick={() => logout.mutate()} disabled={logout.isPending}>
									<LogOut className="w-4 h-4" />
								</Button>
							</>
						) : (
							<div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center">
								<User className="w-4 h-4 text-muted-foreground" />
							</div>
						)}
					</div>
				</div>
			</div>
		</header>
	);
}
