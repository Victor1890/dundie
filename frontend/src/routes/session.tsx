import { createFileRoute } from "@tanstack/react-router";
import { VoiceAvatarPage as VoiceAvatarPageComp } from "@/modules/voice-avatar";
import { MainLayout } from "@/shared/components/layout/main";

export const Route = createFileRoute("/session")({
  component: VoiceAvatarPage,
});

function VoiceAvatarPage() {
  return (
    <MainLayout>
      <VoiceAvatarPageComp />
    </MainLayout>
  );
}
