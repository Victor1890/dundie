import { LandingPage as LandingPageComp } from "@/modules/landing/pages";
import { createFileRoute } from "@tanstack/react-router";

export const Route = createFileRoute("/")({
  component: LandingPage,
});

function LandingPage() {
  return <LandingPageComp />;
}
