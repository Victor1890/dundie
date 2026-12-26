interface SidePanelProps {
	label: string;
	header: React.ReactNode;
	children: React.ReactNode;
}

/** White column right of the call, below it on small screens. The transcript stays put when a call ends. */
export function SidePanel({ label, header, children }: SidePanelProps) {
	return (
		<section
			aria-label={label}
			className="flex min-h-0 shrink-0 grow basis-48 flex-col border-t border-line bg-white split:col-start-2 split:row-span-full split:w-[max(45vw,20rem)] split:max-w-120 split:border-t-0 split:border-l"
		>
			<div className="flex min-h-[clamp(3.75rem,9.4vh,5.25rem)] shrink-0 items-center border-b border-line px-gutter py-1.5 split:px-[clamp(1rem,1.7vw,1.5rem)]">
				{header}
			</div>
			<div className="relative min-h-0 flex-1">{children}</div>
		</section>
	);
}
