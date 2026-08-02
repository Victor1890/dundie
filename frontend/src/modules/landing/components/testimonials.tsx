import { TESTIMONIALS } from "../constant";
import { ScrollReveal } from "./scroll-reveal";

export function TestimonialsSection() {
	return (
		<section className="relative w-full bg-background border-t border-hairline">
			<div className="layout-container px-5 md:px-4 py-16 sm:py-24">
				<ScrollReveal>
					<div className="max-w-2xl mb-12 sm:mb-16">
						<h2 className="text-3xl sm:text-4xl md:text-5xl font-normal tracking-tight text-foreground leading-none text-balance">
							Loved by learners
						</h2>
						<p className="mt-4 text-lg text-muted-foreground leading-relaxed">
							Join thousands of people who transformed their English with Dundie.
						</p>
					</div>
				</ScrollReveal>

				<div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6 sm:gap-8">
					{TESTIMONIALS.map((t, i) => (
						<ScrollReveal key={t.name} delay={i * 100}>
							<div className="flex flex-col p-6 sm:p-8 rounded-2xl border border-hairline bg-card h-full">
								<blockquote className="text-sm sm:text-base text-foreground leading-relaxed flex-1">
									&ldquo;{t.quote}&rdquo;
								</blockquote>
								<div className="mt-6 pt-6 border-t border-hairline flex items-center gap-3">
									<div className="flex size-9 items-center justify-center rounded-full bg-primary/10 text-primary text-xs font-medium">
										{t.initials}
									</div>
									<div>
										<p className="text-sm font-medium text-foreground">{t.name}</p>
										<p className="text-xs text-muted-foreground">{t.role}</p>
									</div>
								</div>
							</div>
						</ScrollReveal>
					))}
				</div>
			</div>
		</section>
	);
}
