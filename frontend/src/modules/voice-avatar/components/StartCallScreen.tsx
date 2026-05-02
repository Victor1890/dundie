import { Phone } from "lucide-react";
import { ASSISTANT_NAME } from "../constant";
import { VoiceAvatar } from "./Avatar";

interface StartCallScreenProps {
  onStartCall: VoidFunction;
}

export function StartCallScreen({ onStartCall }: StartCallScreenProps) {
  return (
    <div className="h-screen flex flex-col items-center justify-center gap-8 p-6">
      <div className="text-center">
        <h1 className="text-3xl md:text-4xl font-semibold text-foreground mb-2">
          {ASSISTANT_NAME}
        </h1>
        <p className="text-muted-foreground">by Victor Rosario</p>
      </div>

      <div className="flex flex-col items-center justify-center gap-10">
        <VoiceAvatar isPlaying={false} />

        <button
          type="button"
          onClick={onStartCall}
          className="cursor-pointer flex items-center gap-3 px-8 py-4 rounded-full bg-avatar-color text-black font-semibold text-lg transition-all hover:scale-105 hover:shadow-lg hover:shadow-avatar-color/25 active:scale-95"
        >
          <Phone className="size-5" />
          Start Call
        </button>
      </div>
    </div>
  );
}
