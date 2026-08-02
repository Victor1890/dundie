import { FAQS } from "../constant";
import { ScrollReveal } from "./scroll-reveal";

export function FaqSection() {
	return (
		<section id="faq" className="relative w-full bg-muted/50">
			<div className="layout-container px-5 md:px-4 py-16 sm:py-24">
				<ScrollReveal>
					<div className="max-w-2xl mb-12 sm:mb-16">
						<h2 className="text-3xl sm:text-4xl md:text-5xl font-normal tracking-tight text-foreground leading-none text-balance">
							Frequently asked questions
						</h2>
						<p className="mt-4 text-lg text-muted-foreground leading-relaxed">
							Everything you need to know about Dundie.
						</p>
					</div>
				</ScrollReveal>

				<div className="max-w-2xl divide-y divide-hairline">
					{FAQS.map((faq, i) => (
						<ScrollReveal key={faq.question} delay={i * 50}>
							<details className="group py-5 sm:py-6">
								<summary className="flex items-center justify-between gap-4 text-sm sm:text-base font-medium text-foreground cursor-pointer list-none marker:hidden">
									{faq.question}
									<span className="shrink-0 size-5 flex items-center justify-center rounded-full bg-muted text-muted-foreground transition-transform duration-200 group-open:rotate-45">
										+
									</span>
								</summary>
								<p className="mt-3 text-sm text-muted-foreground leading-relaxed pr-8">{faq.answer}</p>
							</details>
						</ScrollReveal>
					))}
				</div>
			</div>
		</section>
	);
}
