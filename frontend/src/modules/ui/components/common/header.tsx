import { AudioWaveform, LogOut, User } from "lucide-react";
import { useLogout } from "@/modules/auth/hooks";
import { useAuthStore } from "@/modules/auth/store/auth.store";
import { Button } from "@/modules/ui/components/button";

export function Header() {
	const user = useAuthStore((s) => s.user);
	const logout = useLogout();

	return (
		<header className="bg-background border-b border-hairline">
			<div className="layout-container px-5 py-4 md:p-4 shrink-0 flex justify-between items-center h-16">
				<div className="flex items-center gap-2">
					<AudioWaveform className="size-5 stroke-foreground" />
					<span className="text-sm font-medium text-foreground">Dundie</span>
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
		</header>
	);
}
