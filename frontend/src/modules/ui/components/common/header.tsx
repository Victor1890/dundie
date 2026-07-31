import { AudioWaveform, LogOut, User } from "lucide-react";
import { Button } from "@/modules/ui/components/button";
import { Link, useRouteContext } from "@tanstack/react-router";
import { Route } from '@/routes/__root'

export function Header() {
	const ctx = useRouteContext({ from: Route.id })

	return (
		<header className="bg-background border-b border-hairline">
			<div className="layout-container px-5 py-4 md:p-4 shrink-0 flex justify-between items-center h-16">
				<div className="flex items-center gap-2">
					<AudioWaveform className="size-5 stroke-foreground" />
					<span className="text-sm font-medium text-foreground">Dundie</span>
				</div>

				<div className="flex items-center gap-2">
					{ctx.session.isLogged ? (
						<>
							<span className="text-sm text-muted-foreground hidden sm:inline">{ctx.session.user?.email}</span>
							<Button asChild variant="ghost" size="icon">
								<Link to="/auth/signout">
									<LogOut className="w-4 h-4" />
								</Link>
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
