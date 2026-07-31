import { Link, useRouteContext } from "@tanstack/react-router";
import { AudioWaveform, Menu, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Route } from "@/routes/__root";

const NAV_LINKS = [
	{ label: "Features", href: "#features" },
	{ label: "How It Works", href: "#how-it-works" },
	{ label: "FAQ", href: "#faq" },
];

export function LandingNav() {
	const [open, setOpen] = useState(false);
	const [scrolled, setScrolled] = useState(false);
	const ctx = useRouteContext({ from: Route.id });

	useEffect(() => {
		const onScroll = () => setScrolled(window.scrollY > 100);
		window.addEventListener("scroll", onScroll, { passive: true });
		onScroll();
		return () => window.removeEventListener("scroll", onScroll);
	}, []);

	return (
		<header
			className={`sticky top-0 z-50 transition-all duration-300 ease-out ${
				scrolled ? "bg-background/90 backdrop-blur-sm border-b border-hairline" : "bg-transparent"
			}`}
		>
			<nav className="layout-container flex items-center justify-between h-16 px-5 md:px-4">
				<Link
					to="/"
					className={`flex items-center gap-2 font-medium shrink-0 transition-colors duration-300 ${
						scrolled ? "text-foreground" : "text-foreground"
					}`}
				>
					<div
						className={`flex size-6 items-center justify-center rounded-md transition-colors duration-300 ${
							scrolled ? "bg-primary text-primary-foreground" : "bg-primary/10 text-primary"
						}`}
					>
						<AudioWaveform className="size-4" />
					</div>
					<span className="text-sm font-medium">Dundie</span>
				</Link>

				<div className="hidden md:flex items-center gap-8">
					{NAV_LINKS.map((link) => (
						<a
							key={link.href}
							href={link.href}
							className={`text-sm font-medium transition-colors duration-300 ${
								scrolled ? "text-muted-foreground hover:text-foreground" : "text-muted-foreground hover:text-foreground"
							}`}
						>
							{link.label}
						</a>
					))}
				</div>

				<div className="hidden md:flex items-center gap-4">
					{ctx.session.isLogged ? (
						<Link
							to="/session"
							className={`text-sm font-medium transition-colors duration-300 ${
								scrolled ? "text-muted-foreground hover:text-foreground" : "text-muted-foreground hover:text-foreground"
							}`}
						>
							Dashboard
						</Link>
					) : (
						<>
							<Link
								to="/auth/login"
								className={`text-sm font-medium transition-colors duration-300 ${
									scrolled
										? "text-muted-foreground hover:text-foreground"
										: "text-muted-foreground hover:text-foreground"
								}`}
							>
								Sign In
							</Link>
							<Link
								to="/auth/signup"
								className={`text-sm font-medium underline underline-offset-2 transition-colors duration-300 ${
									scrolled ? "text-foreground hover:text-primary" : "text-foreground hover:text-primary"
								}`}
							>
								Create Account
							</Link>
						</>
					)}
				</div>

				<button
					type="button"
					className={`md:hidden p-2 transition-colors duration-300 ${scrolled ? "text-foreground" : "text-foreground"}`}
					onClick={() => setOpen(!open)}
					aria-label={open ? "Close menu" : "Open menu"}
				>
					{open ? <X className="size-5" /> : <Menu className="size-5" />}
				</button>
			</nav>

			{open && (
				<div className="md:hidden border-t border-hairline bg-background px-5 py-4 space-y-3">
					{NAV_LINKS.map((link) => (
						<a
							key={link.href}
							href={link.href}
							className="block text-sm font-medium text-muted-foreground hover:text-foreground transition-colors"
							onClick={() => setOpen(false)}
						>
							{link.label}
						</a>
					))}
					<div className="pt-2 border-t border-hairline space-y-2">
						{ctx.session.isLogged ? (
							<Link
								to="/session"
								className="block text-sm font-medium text-muted-foreground hover:text-foreground transition-colors py-1"
								onClick={() => setOpen(false)}
							>
								Dashboard
							</Link>
						) : (
							<>
								<Link
									to="/auth/login"
									className="block text-sm font-medium text-muted-foreground hover:text-foreground transition-colors py-1"
									onClick={() => setOpen(false)}
								>
									Sign In
								</Link>
								<Link
									to="/auth/signup"
									className="block text-sm font-medium text-foreground underline underline-offset-2 hover:text-primary transition-colors py-1"
									onClick={() => setOpen(false)}
								>
									Create Account
								</Link>
							</>
						)}
					</div>
				</div>
			)}
		</header>
	);
}
