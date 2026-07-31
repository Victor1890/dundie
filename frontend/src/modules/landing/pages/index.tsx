import { ContentSection1 } from "../components/content-section-1";
import { ContentSection2 } from "../components/content-section-2";
import { HeroSection } from "../components/hero-section";
import { LandingFooter } from "../components/landing-footer";
import { LandingNav } from "../components/landing-nav";

export function LandingPage() {
	return (
		<div className="min-h-screen bg-background">
			<LandingNav />
			<HeroSection />
			<ContentSection1 />
			<ContentSection2 />
			<LandingFooter />
		</div>
	);
}
