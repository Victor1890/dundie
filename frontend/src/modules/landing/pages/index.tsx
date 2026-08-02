import { CtaSection } from "../components/cta";
import { FaqSection } from "../components/faq";
import { FeaturesSection } from "../components/features";
import { LandingFooter } from "../components/footer";
import { HeroSection } from "../components/hero";
import { HowItWorksSection } from "../components/how-it-works";
import { LandingNav } from "../components/nav";
import { TestimonialsSection } from "../components/testimonials";

export function LandingPage() {
	return (
		<div className="min-h-screen bg-background">
			<LandingNav />
			<HeroSection />
			<FeaturesSection />
			<HowItWorksSection />
			<TestimonialsSection />
			<FaqSection />
			<CtaSection />
			<LandingFooter />
		</div>
	);
}
