import { Link } from "@tanstack/react-router";
import { ScrollReveal } from "./scroll-reveal";

export function ContentSection2() {
  return (
    <section className="relative w-full overflow-hidden min-h-175 md:min-h-200">
      {/* Photo background */}
      <div className="absolute inset-0 z-0" aria-hidden="true">
        <img
          src="https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=1920&q=80&auto=format"
          srcSet="https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=800&q=80&auto=format 800w, https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=1280&q=80&auto=format 1280w, https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=1920&q=80&auto=format 1920w"
          sizes="100vw"
          alt=""
          loading="lazy"
          decoding="async"
          className="absolute inset-0 w-full h-full object-cover"
        />
        <div className="absolute inset-0 bg-linear-to-t from-black/80 via-black/20 to-transparent" />
        <div className="absolute inset-0 bg-linear-to-r from-black/60 via-transparent to-transparent" />
      </div>

      {/* Content — bottom-left on mobile, center-right on desktop */}
      <div className="absolute inset-0 z-10">
        <div className="layout-container h-full flex items-end pb-12 sm:items-center sm:justify-end sm:pb-0 px-5 md:px-4">
          <div className="flex w-full shrink-0 flex-col items-start justify-end gap-4 text-left text-white sm:max-w-95 sm:justify-center">
            <ScrollReveal>
              <h2 className="text-3xl sm:text-4xl md:text-5xl font-normal tracking-tight leading-none text-balance">
                Speak naturally.
                <br />
                Improve constantly.
              </h2>
            </ScrollReveal>

            <ScrollReveal delay={100}>
              <p className="text-base md:text-lg text-white/70 leading-relaxed">
                Real-time transcription catches every word. Live grammar
                insights help you fix mistakes as you make them. And your
                transcripts are always there to review.
              </p>
            </ScrollReveal>

            <ScrollReveal delay={200}>
              <p className="text-base md:text-lg text-white/70 leading-relaxed">
                No scheduling. No commuting. No judgment. Just you and Emma,
                improving together.
              </p>
            </ScrollReveal>

            <ScrollReveal delay={300}>
              <div className="mt-2">
                <Link
                  to="/auth/signup"
                  className="text-sm font-medium text-white underline underline-offset-2 hover:text-white/80 transition-colors"
                >
                  Create Account
                </Link>
              </div>
            </ScrollReveal>
          </div>
        </div>
      </div>
    </section>
  );
}
