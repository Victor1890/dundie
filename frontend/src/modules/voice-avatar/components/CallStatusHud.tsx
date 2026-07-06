export function CallStatusHud() {
	return (
		<div className="w-full flex items-center justify-between">
			<div className="flex items-center gap-2.5 bg-card/60 border border-border/60 px-3.5 py-1.5 rounded-full backdrop-blur-md">
				<span className="relative flex h-2 w-2">
					<span aria-hidden="true" className="animate-ping absolute inline-flex h-full w-full rounded-full bg-success opacity-75" />
					<span aria-hidden="true" className="relative inline-flex rounded-full h-2 w-2 bg-success" />
				</span>
				<span className="text-xs font-semibold text-success tracking-wide uppercase">Active Call</span>
			</div>

			<div className="text-xs text-muted-foreground flex items-center gap-1">
				{/* TODO: replace with real latency measurement */}
				<span className="font-mono text-foreground">Latency: 42ms</span>
			</div>
		</div>
	);
}
