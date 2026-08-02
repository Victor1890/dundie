import { Link } from "@tanstack/react-router";
import { ArrowRight } from "lucide-react";
import { Button } from "@/modules/ui/components/button";
import { ScrollReveal } from "./scroll-reveal";

export function CtaSection() {
  return (
    <section className="relative w-full bg-foreground text-background overflow-hidden">
      <div className="relative layout-container px-5 md:px-4 py-16 sm:py-24">
        <ScrollReveal>
          <div className="max-w-2xl">
            <h2 className="text-3xl sm:text-4xl md:text-5xl font-normal tracking-tight leading-none text-balance">
              Ready to speak with confidence?
            </h2>
            <p className="mt-4 text-lg text-background/60 leading-relaxed">
              Join thousands of learners who are already improving their English
              every day. No credit card required.
            </p>
            <div className="mt-8">
              <Button
                asChild
                size="lg"
                className="bg-background text-foreground hover:bg-background/90"
              >
                <Link to="/session">
                  Start Speaking Free
                  <ArrowRight className="size-4 ml-1" />
                </Link>
              </Button>
            </div>
          </div>
        </ScrollReveal>
      </div>
    </section>
  );
}
