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
			className="flex min-h-0 shrink-0 grow basis-64 flex-col border-t border-line bg-white lg:col-start-2 lg:row-span-full lg:w-104 lg:border-t-0 lg:border-l xl:w-120"
		>
			<div className="flex min-h-19 shrink-0 items-center border-b border-line px-gutter py-3 lg:min-h-21 lg:px-6">
				{header}
			</div>
			<div className="relative min-h-0 flex-1">{children}</div>
		</section>
	);
}
