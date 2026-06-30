import { cn } from "@/modules/ui/utils";
import { useEffect, useRef } from "react";
import { AuroraCanvas } from "../components/AuroraCanvas";
import { CallControls } from "../components/Controls";
import { LyricsDisplay } from "../components/LyricsDisplay";
import { StartCallScreen } from "../components/StartCallScreen";
import { SyncIndicator } from "../components/SyncIndicator";
import { useAudioAnalyser, useWebSocketStream } from "../hooks";
import { AudioPlaybackService } from "../libs/audio-playback";
import { useLyricStore, useVoiceChatStore } from "../store";

export function VoiceAvatarPage() {
  const {
    isMuted,
    isListening,
    isCallActive,
    showLyrics,
    callDuration,
    toggleMute,
    setIsCallActive,
    setIsSpeaking,
    toggleLyrics,
    incrementDuration,
  } = useVoiceChatStore();

  const { lyrics, addLyric, clearLyrics } = useLyricStore();

  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const audioPlayerRef = useRef<AudioPlaybackService | null>(null);

  const { volume } = useAudioAnalyser(isCallActive);

  useWebSocketStream({
    playAudioChuck: (rawAudio) => {
      audioPlayerRef.current?.enqueueChunk(rawAudio);
    },
    onTextReceived: (data) => {
      switch (data.type) {
        case "interrupted": {
          audioPlayerRef.current?.stop();
          setIsSpeaking(false);
          break;
        }
        case "full_response":
        case "chunk_response": {
          setIsSpeaking(true);
          if (data.type === "chunk_response") return;
          const newLyric = {
            id: crypto.randomUUID(),
            text: data.text,
            time: callDuration,
          };
          addLyric(newLyric);
          break;
        }
      }
    },
    onError: (code) => console.log("WebSocketStream Error:", code),
  });

  const handleStartCall = async () => {
    audioPlayerRef.current = new AudioPlaybackService();

    setIsCallActive(true);
  };

  const handleEndCall = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    audioPlayerRef.current?.destroy();
    audioPlayerRef.current = null;
    setIsCallActive(false);
    setIsSpeaking(false);
    clearLyrics();
  };

  useEffect(() => {
    if (isCallActive) {
      timerRef.current = setInterval(() => {
        incrementDuration();
      }, 1000);
    } else if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }

    return () => {
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
    };
  }, [isCallActive, incrementDuration]);

  // if (!isSupported) return <SupportRecognition />;

  // if (!isCallActive && !userData?.name) {
  // 	return (
  // 		<main className="min-h-screen bg-background flex flex-col items-center justify-center gap-4">
  // 			<div className="flex items-center gap-2 text-primary">
  // 				<AudioWaveform className="w-6 h-6" />
  // 				<span className="text-lg font-semibold">{ASSISTANT_NAME}</span>
  // 			</div>
  // 			<p className="text-muted-foreground">Setting up your call...</p>
  // 			<PreCallModal open callerName={ASSISTANT_NAME} onStart={handleStartCall} />
  // 		</main>
  // 	);
  // }

  if (!isCallActive) return <StartCallScreen onStartCall={handleStartCall} />;

  return (
    <div className="h-full flex flex-col lg:flex-row w-full">
      <div className="flex-1 flex flex-col items-center justify-center p-6 h-full w-full">
        <div className="flex my-10">
          <AuroraCanvas
            volume={volume}
            className="relative w-32 h-32 md:w-44 md:h-44"
          />
          {/* Chat Toggle (mobile) */}
          <button
            type="button"
            onClick={toggleLyrics}
            className="cursor-pointer mt-8 px-4 py-2 rounded-full bg-secondary text-secondary-foreground text-sm font-medium transition-all hover:bg-secondary/80 hidden"
          >
            {showLyrics ? "Hide Lyrics" : "Show Lyrics"}
          </button>
        </div>

        {/* Controls */}
        <CallControls
          isMuted={isMuted}
          isListening={isListening}
          onMute={toggleMute}
          onEndCall={handleEndCall}
        />
      </div>

      {/* Lyrics Section */}
      <div
        className={cn(
          "lg:w-[45%] bg-lyrics-bg transition-all duration-500 ease-out lg:h-full",
          showLyrics ? "h-[50vh]" : "h-0",
          "overflow-hidden",
        )}
      >
        <div className="h-full relative">
          <SyncIndicator isLive={isCallActive} />
          <LyricsDisplay currentTime={callDuration} lyrics={lyrics} />
        </div>
      </div>
    </div>
  );
}
