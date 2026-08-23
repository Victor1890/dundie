import { AudioWaveform } from "lucide-react";

export function Header() {
	return (
		<header className="bg-background border-b border-hairline">
			<div className="layout-container px-5 py-4 md:p-4 shrink-0 flex justify-between items-center h-16">
				<div className="flex items-center gap-2">
					<AudioWaveform className="size-5 stroke-foreground" />
					<span className="text-sm font-medium text-foreground">Dundie</span>
				</div>
			</div>
		</header>
	);
}
