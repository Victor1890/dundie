export function Header() {
	return (
		<header className="flex h-[clamp(3rem,9vh,5rem)] shrink-0 items-center gap-2.25 border-b border-line px-gutter">
			<span aria-hidden="true" className="orb size-4.5 shrink-0 rounded-full shadow-glow" />
			<span className="text-card-title font-semibold tracking-display">Dundie</span>
		</header>
	);
}
