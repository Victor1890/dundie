import { ScrollReveal } from "./scroll-reveal";

export function HeroSection() {
	return (
		<section className="relative w-full overflow-hidden h-[85vh] min-h-[600px] max-h-[900px]">
			{/* Photo background */}
			<div className="absolute inset-0 z-0" aria-hidden="true">
				<img
					src="https://images.unsplash.com/photo-1593508512255-86ab42a8e620?w=1920&q=80&auto=format"
					srcSet="https://images.unsplash.com/photo-1593508512255-86ab42a8e620?w=800&q=80&auto=format 800w, https://images.unsplash.com/photo-1593508512255-86ab42a8e620?w=1280&q=80&auto=format 1280w, https://images.unsplash.com/photo-1593508512255-86ab42a8e620?w=1920&q=80&auto=format 1920w"
					sizes="100vw"
					alt=""
					loading="eager"
					className="absolute inset-0 w-full h-full object-cover"
				/>
				<div className="absolute inset-0 bg-gradient-to-b from-black/40 via-transparent to-transparent" />
				<div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent" />
			</div>

			{/* Content — positioned bottom-left on mobile, center-left on desktop */}
			<div className="absolute inset-0 z-10">
				<div className="layout-container h-full flex items-end pb-12 sm:items-center sm:pb-0 px-5 md:px-4">
					<div className="max-w-[640px]">
						<ScrollReveal>
							<h1 className="text-4xl sm:text-5xl md:text-6xl lg:text-7xl font-normal tracking-tight text-white leading-[1.1] text-balance">
								Your AI English
								<br />
								Conversation Partner.
							</h1>
						</ScrollReveal>

						<ScrollReveal delay={100}>
							<p className="mt-4 text-base sm:text-lg md:text-xl text-white/70 leading-relaxed max-w-[560px]">
								Have real conversations with an AI teacher that listens, responds, and helps you improve — naturally.
							</p>
						</ScrollReveal>
					</div>
				</div>
			</div>
		</section>
	);
}
