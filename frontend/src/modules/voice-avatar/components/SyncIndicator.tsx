import { cn } from "@/modules/ui/utils";

interface SyncIndicatorProps {
	isLive: boolean;
}

export function SyncIndicator({ isLive }: SyncIndicatorProps) {
	return (
		<div className="absolute bottom-6 left-1/2 -translate-x-1/2 z-10">
			<div className="flex items-center gap-2 px-4 py-2 bg-lyrics-highlight/90 backdrop-blur-sm rounded-full shadow-lg">
				<div className="flex items-center gap-1">
					<span
						className={cn(
							"w-0.5 h-3 rounded-full",
							isLive ? "bg-avatar-color-foreground animate-pulse" : "bg-muted-foreground",
						)}
					/>
					<span
						className={cn(
							"w-0.5 h-4 rounded-full delay-75",
							isLive ? "bg-avatar-color-foreground animate-pulse" : "bg-muted-foreground",
						)}
					/>
					<span
						className={cn(
							"w-0.5 h-2 rounded-full delay-150",
							isLive ? "bg-avatar-color-foreground animate-pulse" : "bg-muted-foreground",
						)}
					/>
				</div>
				<span className="text-sm font-medium text-avatar-color-foreground">{isLive ? "Live" : "Offline"}</span>
			</div>
		</div>
	);
}
