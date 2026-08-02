import { Link } from "@tanstack/react-router";
import { ArrowRight } from "lucide-react";
import { Button } from "@/modules/ui/components/button";
import { STATS } from "../constant";
import { ScrollReveal } from "./scroll-reveal";

export function HeroSection() {
	return (
		<section className="relative w-full overflow-hidden">
			<div className="absolute inset-0 bg-linear-to-br from-background via-background to-primary/5" />
			<div
				className="absolute inset-0 opacity-[0.03]"
				style={{
					backgroundImage: "radial-gradient(circle at 1px 1px, currentColor 1px, transparent 0)",
					backgroundSize: "32px 32px",
				}}
				aria-hidden="true"
			/>

			<div className="relative layout-container px-5 md:px-4 pt-24 sm:pt-32 pb-16 sm:pb-24">
				<div className="max-w-3xl">
					<ScrollReveal>
						<p className="text-sm font-medium text-primary mb-4 tracking-wide uppercase">Your AI English partner</p>
					</ScrollReveal>

					<ScrollReveal delay={50}>
						<h1 className="text-4xl sm:text-5xl md:text-6xl lg:text-7xl font-normal tracking-tight text-foreground leading-[1.08] text-balance">
							Speak English
							<br />
							with confidence.
						</h1>
					</ScrollReveal>

					<ScrollReveal delay={100}>
						<p className="mt-6 text-lg sm:text-xl text-muted-foreground leading-relaxed max-w-xl">
							Have real conversations with an AI teacher that listens, responds, and helps you improve — naturally.
						</p>
					</ScrollReveal>

					<ScrollReveal delay={150}>
						<div className="mt-8 flex flex-col sm:flex-row gap-3">
							<Button asChild size="lg">
								<Link to="/auth/signup">
									Start Speaking Free
									<ArrowRight className="size-4 ml-1" />
								</Link>
							</Button>
							<Button asChild variant="outline" size="lg">
								<a href="#how-it-works">See How It Works</a>
							</Button>
						</div>
					</ScrollReveal>
				</div>

				<ScrollReveal delay={200}>
					<div className="mt-16 sm:mt-24 grid grid-cols-2 sm:grid-cols-4 gap-6 sm:gap-8 max-w-2xl">
						{STATS.map((stat) => (
							<div key={stat.label}>
								<p className="text-2xl sm:text-3xl font-normal text-foreground tabular-nums">{stat.value}</p>
								<p className="mt-1 text-sm text-muted-foreground">{stat.label}</p>
							</div>
						))}
					</div>
				</ScrollReveal>
			</div>
		</section>
	);
}
