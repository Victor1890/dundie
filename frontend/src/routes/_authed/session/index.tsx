import { createFileRoute } from "@tanstack/react-router";
import { MainLayout } from "@/modules/ui/components/layout/main";
import { VoiceAvatarPage as VoiceAvatarPageComp } from "@/modules/voice-avatar/pages";

export const Route = createFileRoute("/_authed/session/")({
  component: VoiceAvatarPage,
});

function VoiceAvatarPage() {
  return (
    <MainLayout>
      <VoiceAvatarPageComp />
    </MainLayout>
  );
}
