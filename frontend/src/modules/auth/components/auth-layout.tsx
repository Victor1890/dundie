import { Link } from "@tanstack/react-router";
import { AudioWaveform } from "lucide-react";

interface AuthLayoutProps {
	children: React.ReactNode;
}

export function AuthLayout({ children }: AuthLayoutProps) {
	return (
		<div className="grid min-h-svh lg:grid-cols-2">
			<div className="flex flex-col gap-4 p-6 md:p-10">
				<div className="flex justify-center gap-2 md:justify-start">
					<Link to="/" className="flex items-center gap-2 font-medium">
						<div className="flex size-6 items-center justify-center rounded-md bg-primary text-primary-foreground">
							<AudioWaveform className="size-4" />
						</div>
						Dundie
					</Link>
				</div>
				<div className="flex flex-1 items-center justify-center">
					<div className="w-full max-w-xs">{children}</div>
				</div>
			</div>
			<div className="relative hidden bg-muted lg:block">
				<img
					src="https://images.unsplash.com/photo-1456513080510-7bf3a84b82f8?w=1280&q=80&auto=format"
					alt="Open book with notes and glasses"
					className="absolute inset-0 h-full w-full object-cover dark:brightness-[0.2] dark:grayscale"
					loading="lazy"
					decoding="async"
				/>
			</div>
		</div>
	);
}
