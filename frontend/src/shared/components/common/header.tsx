import { Button } from "./button";

export function Header() {
	return (
		<header className="flex h-[clamp(3rem,9vh,5rem)] shrink-0 items-center gap-2.25 border-b border-line px-gutter">
			<span aria-hidden="true" className="orb size-4.5 shrink-0 rounded-full shadow-glow" />
			<span className="text-card-title font-semibold tracking-display">Dundie</span>
			<Button asChild variant="light" size="nav" className="ml-auto">
				<a href="https://github.com/Victor1890/dundie" target="_blank" rel="noreferrer">
					<span>
						<span className="max-[20rem]:sr-only">View on </span>GitHub
						<span className="sr-only"> (opens in a new tab)</span>
					</span>
				</a>
			</Button>
		</header>
	);
}
