import { Link } from "@tanstack/react-router";
import { ScrollReveal } from "./scroll-reveal";

export function ContentSection1() {
	return (
		<section className="relative w-full bg-background">
			<div className="layout-container box-border py-16 md:py-24 px-5 md:px-4">
				<div className="flex flex-col md:grid md:grid-cols-[minmax(0,1fr)_clamp(320px,40vw,480px)] md:items-center md:gap-x-8 lg:gap-x-16">
					{/* Text column */}
					<ScrollReveal>
						<div className="flex w-full max-w-[475px] flex-col gap-4 md:gap-6">
							<h2 className="text-3xl sm:text-4xl md:text-5xl font-normal tracking-tight text-foreground leading-none text-balance">
								A conversation that
								<br />
								feels real
							</h2>
							<p className="text-base md:text-lg text-muted-foreground leading-relaxed">
								Dundie pairs you with Emma, an AI teacher built for real voice conversations. No scripts, no multiple
								choice — just speak naturally and get instant feedback.
							</p>
							<p className="text-base md:text-lg text-muted-foreground leading-relaxed">
								Every session is transcribed in real-time, so you can review, learn, and track your improvement over
								time.
							</p>
							<div className="mt-2">
								<Link
									to="/auth/signup"
									className="text-sm font-medium text-foreground underline underline-offset-2 hover:text-primary transition-colors"
								>
									Create Account
								</Link>
							</div>
						</div>
					</ScrollReveal>

					{/* Image column — product mockup */}
					<ScrollReveal delay={150}>
						<div className="mt-10 md:mt-0 flex w-full justify-center md:justify-end">
							<div className="w-full md:max-w-[480px] shrink-0 overflow-hidden rounded-xl border border-hairline">
								<img
									src="https://images.unsplash.com/photo-1589156191108-c762ff4b96ab?w=800&q=80&auto=format"
									srcSet="https://images.unsplash.com/photo-1589156191108-c762ff4b96ab?w=600&q=80&auto=format 600w, https://images.unsplash.com/photo-1589156191108-c762ff4b96ab?w=800&q=80&auto=format 800w"
									sizes="(max-width: 768px) 100vw, 480px"
									alt="Person studying with headphones"
									loading="lazy"
									decoding="async"
									className="w-full h-auto aspect-[4/3] object-cover"
								/>
							</div>
						</div>
					</ScrollReveal>
				</div>
			</div>
		</section>
	);
}
