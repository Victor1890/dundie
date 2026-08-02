import { FEATURES } from "../constant";
import { ScrollReveal } from "./scroll-reveal";

export function FeaturesSection() {
	return (
		<section id="features" className="relative w-full bg-background border-t border-hairline">
			<div className="layout-container px-5 md:px-4 py-16 sm:py-24">
				<ScrollReveal>
					<div className="max-w-2xl mb-12 sm:mb-16">
						<h2 className="text-3xl sm:text-4xl md:text-5xl font-normal tracking-tight text-foreground leading-none text-balance">
							Built for real practice
						</h2>
						<p className="mt-4 text-lg text-muted-foreground leading-relaxed">
							Everything you need to move from textbook English to confident conversation.
						</p>
					</div>
				</ScrollReveal>

				<div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6 sm:gap-8">
					{FEATURES.map((feature, i) => (
						<ScrollReveal key={feature.title} delay={i * 100}>
							<div className="group p-6 sm:p-8 rounded-2xl border border-hairline bg-card hover:border-primary/20 transition-colors duration-300">
								<div className="flex size-10 items-center justify-center rounded-xl bg-primary/10 text-primary mb-5">
									<feature.icon className="size-5" />
								</div>
								<h3 className="text-lg font-medium text-foreground mb-2">{feature.title}</h3>
								<p className="text-sm text-muted-foreground leading-relaxed">{feature.description}</p>
							</div>
						</ScrollReveal>
					))}
				</div>
			</div>
		</section>
	);
}
