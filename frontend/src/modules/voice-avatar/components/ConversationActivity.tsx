interface ConversationActivityProps {
	label: string;
	color: string;
	bgColor: string;
}

export function ConversationActivity({ label, color, bgColor }: ConversationActivityProps) {
	return (
		<div
			className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full border border-hairline"
			style={{ backgroundColor: bgColor }}
		>
			<span className="relative flex h-2 w-2">
				<span
					aria-hidden="true"
					className="absolute inline-flex h-full w-full rounded-full opacity-75 animate-ping"
					style={{ backgroundColor: color }}
				/>
				<span
					aria-hidden="true"
					className="relative inline-flex rounded-full h-2 w-2"
					style={{ backgroundColor: color }}
				/>
			</span>
			<span className="text-xs font-semibold uppercase tracking-wider" style={{ color }}>
				{label}
			</span>
		</div>
	);
}
