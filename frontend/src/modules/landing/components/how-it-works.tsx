import { STEPS } from "../constant";
import { ScrollReveal } from "./scroll-reveal";

export function HowItWorksSection() {
	return (
		<section id="how-it-works" className="relative w-full bg-muted/50">
			<div className="layout-container px-5 md:px-4 py-16 sm:py-24">
				<ScrollReveal>
					<div className="max-w-2xl mb-12 sm:mb-16">
						<h2 className="text-3xl sm:text-4xl md:text-5xl font-normal tracking-tight text-foreground leading-none text-balance">
							Three steps to better English
						</h2>
						<p className="mt-4 text-lg text-muted-foreground leading-relaxed">
							No complicated onboarding. Just sign up and start talking.
						</p>
					</div>
				</ScrollReveal>

				<div className="grid grid-cols-1 sm:grid-cols-3 gap-8 sm:gap-12">
					{STEPS.map((step, i) => (
						<ScrollReveal key={step.number} delay={i * 100}>
							<div className="relative">
								<p className="text-5xl sm:text-6xl font-normal text-hairline-strong tabular-nums mb-4">{step.number}</p>
								<h3 className="text-lg font-medium text-foreground mb-2">{step.title}</h3>
								<p className="text-sm text-muted-foreground leading-relaxed">{step.description}</p>
							</div>
						</ScrollReveal>
					))}
				</div>
			</div>
		</section>
	);
}
