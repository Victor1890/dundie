import { MessageSquare, Sparkles } from "lucide-react";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Button } from "@/modules/ui/components/button";
import { cn } from "@/modules/ui/utils";
import { CallStatusHud } from "../components/CallStatusHud";
import { CallControls } from "../components/Controls";
import { GrammarLabPanel } from "../components/GrammarLabPanel";
import { StartCallScreen } from "../components/StartCallScreen";
import { TranscriptTab } from "../components/TranscriptTab";
import {
  useAudioAnalyser,
  useCreateSession,
  useWebSocketStream,
} from "../hooks";
import { useConversationActivity } from "../hooks/useConversationActivity";
import { AudioPlaybackService } from "../libs/audio-playback";
import { errorText, OVERLOADED_TEXT } from "../libs/call-errors";
import { endedText, warningText } from "../libs/call-limits";
import { useGrammarStore, useLyricStore, useVoiceChatStore } from "../store";

const AuroraCanvas = lazy(() =>
  import("../components/AuroraCanvas").then((m) => ({
    default: m.AuroraCanvas,
  })),
);

export function VoiceAvatarPage() {
  const {
    isMuted,
    isListening,
    isCallActive,
    callDuration,
    latency,
    toggleMute,
    setIsCallActive,
    setIsSpeaking,
    setSessionId,
    setLatency,
    incrementDuration,
  } = useVoiceChatStore();

  const { lyrics, addLyric, clearLyrics } = useLyricStore();
  const { insights, addInsight, clearInsights } = useGrammarStore();
  const { activity, label, color, bgColor, recordActivity } =
    useConversationActivity();

  const avatarColor =
    activity === "listening"
      ? "--primary"
      : activity === "speaking"
        ? "--timeline-grep"
        : activity === "thinking"
          ? "--timeline-thinking"
          : "--avatar-accent";

  // Emma's words for the utterance in progress, shown while she speaks.
  const [liveText, setLiveText] = useState("");
  // Warning before a call limit, and the reason shown after a call ended by one.
  const [limitWarning, setLimitWarning] = useState<string | null>(null);
  const [endedNotice, setEndedNotice] = useState<string | null>(null);
  // True from the start of a call until the model is ready (about 5 to 6 s).
  const [isConnecting, setIsConnecting] = useState(false);
  const [overloadNotice, setOverloadNotice] = useState<string | null>(null);
  const overloadTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const startedRef = useRef(false);
  const audioPlayerRef = useRef<AudioPlaybackService | null>(null);

  const { volume } = useAudioAnalyser(isCallActive);
  const [activeTab, setActiveTab] = useState<"transcript" | "insights">(
    "transcript",
  );
  const createSession = useCreateSession();

  const { micWarning } = useWebSocketStream({
    playAudioChuck: (rawAudio) => {
      audioPlayerRef.current?.enqueueChunk(rawAudio);
    },
    onTextReceived: (data) => {
      switch (data.type) {
        case "session_ready": {
          startedRef.current = true;
          setIsConnecting(false);
          break;
        }
        case "error": {
          handleEndCall();
          setEndedNotice(errorText(data.message, startedRef.current));
          startedRef.current = false;
          break;
        }
        case "overloaded": {
          setOverloadNotice(OVERLOADED_TEXT);
          if (overloadTimerRef.current) clearTimeout(overloadTimerRef.current);
          overloadTimerRef.current = setTimeout(() => setOverloadNotice(null), 4000);
          break;
        }
        case "full_transcription": {
          setIsSpeaking(false);
          recordActivity(data.type);
          setLatency(data.latency_ms);
          addLyric({
            id: crypto.randomUUID(),
            text: data.text,
            time: callDuration,
            speaker: "you",
          });
          break;
        }
        case "assistant_text": {
          setLiveText((prev) => (prev ? `${prev} ${data.text}` : data.text));
          break;
        }
        case "speaking": {
          setIsSpeaking(data.speaking);
          break;
        }
        case "full_response": {
          recordActivity("full_response");
          setLiveText("");
          const newLyric = {
            id: crypto.randomUUID(),
            text: data.text,
            time: callDuration,
          };
          addLyric(newLyric);
          setLatency(data.latency_ms);
          break;
        }
        case "call_warning": {
          setLimitWarning(warningText(data.reason, data.seconds_left));
          break;
        }
        case "call_warning_cleared": {
          setLimitWarning(null);
          break;
        }
        case "call_ended": {
          handleEndCall();
          setEndedNotice(endedText(data.reason));
          break;
        }
        case "grammar_insight": {
          addInsight({
            original: data.original,
            corrected: data.corrected,
            suggestions: data.suggestions,
            latency_ms: data.latency_ms,
          });
          break;
        }
      }
    },
    onError: (code) => console.log("WebSocketStream Error:", code),
  });

  const handleStartCall = async () => {
    setEndedNotice(null);
    createSession.mutate(undefined, {
      onSuccess: (response) => {
        setSessionId(response.session_id);
        audioPlayerRef.current = new AudioPlaybackService();
        startedRef.current = false;
        setIsConnecting(true);
        setIsCallActive(true);
      },
    });
  };

  const handleEndCall = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    audioPlayerRef.current?.destroy();
    audioPlayerRef.current = null;
    setIsCallActive(false);
    setIsConnecting(false);
    setOverloadNotice(null);
    setIsSpeaking(false);
    clearLyrics();
    setLiveText("");
    setLimitWarning(null);
    clearInsights();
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

  if (!isCallActive) {
    return (
      <div className="h-full bg-background flex flex-col items-center justify-center p-6">
        {endedNotice && (
          <p
            role="status"
            className="mb-4 max-w-md rounded-md border border-hairline bg-card px-3 py-2 text-center text-xs text-foreground"
          >
            {endedNotice}
          </p>
        )}
        <StartCallScreen
          onStartCall={() => handleStartCall()}
          isStarting={createSession.isPending}
        />
      </div>
    );
  }

  return (
    <div className="h-full bg-background text-foreground flex flex-col lg:flex-row w-full overflow-hidden min-h-0">
      {/* Left Focus Panel: Main Avatar Canvas & Visualizer */}
      <div className="flex-1 flex flex-col items-center justify-between p-6 md:p-8 relative border-b lg:border-b-0 lg:border-r border-hairline bg-background min-h-0">
        {/* Top Status HUD */}
        <CallStatusHud
          callDuration={callDuration}
          label={isConnecting ? "Connecting" : label}
          color={color}
          bgColor={bgColor}
          latency={latency}
        />

        {limitWarning && (
          <p
            role="alert"
            className="absolute top-28 inset-x-6 mx-auto max-w-md rounded-md border border-hairline bg-card px-3 py-2 text-center text-xs text-foreground"
          >
            {limitWarning}
          </p>
        )}

        {overloadNotice && (
          <p
            role="status"
            className="absolute top-40 inset-x-6 mx-auto max-w-md rounded-md border border-hairline bg-card px-3 py-2 text-center text-xs text-foreground"
          >
            {overloadNotice}
          </p>
        )}

        {micWarning && (
          <p
            role="status"
            className="absolute top-16 inset-x-6 mx-auto max-w-md rounded-md border border-hairline bg-card px-3 py-2 text-center text-xs text-foreground"
          >
            {micWarning}
          </p>
        )}

        {/* Avatar Central Arena */}
        <div className="flex flex-col items-center justify-center my-auto gap-6">
          <div
            className={cn(
              "relative rounded-full transition-all duration-500",
              activity !== "ready" && "outline-[3px] outline-offset-2",
            )}
            style={{
              outlineColor:
                activity !== "ready" ? `var(${avatarColor})` : undefined,
            }}
          >
            <Suspense>
              <AuroraCanvas
                volume={volume}
                color={avatarColor}
                className="relative w-44 h-44 md:w-56 md:h-56"
                label={`Dundie avatar — ${activity}`}
              />
            </Suspense>
          </div>
          <div className="text-center space-y-1">
            <p className="text-xs font-medium text-muted-foreground">
              {isConnecting
                ? "Connecting to Emma..."
                : isListening
                  ? "Listening intently..."
                  : "Speaking gracefully..."}
            </p>
          </div>
        </div>

        {/* Call Controller */}
        <div className="w-full max-w-lg">
          <CallControls
            isMuted={isMuted}
            isListening={isListening}
            onMute={toggleMute}
            onEndCall={handleEndCall}
          />
        </div>
      </div>

      {/* Right Interactive Sidebar: Transcript and Contextual Learning insights */}
      <div className="w-full lg:w-96 xl:w-105 shrink-0 bg-card flex flex-col h-[50vh] lg:h-full min-h-0">
        {/* Tab Header Selector */}
        <div className="flex items-center justify-between border-b border-hairline p-4 shrink-0 bg-card">
          <div
            role="tablist"
            className="flex items-center gap-1 p-1 bg-card border border-hairline rounded-lg"
            onKeyDown={(e) => {
              if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
                e.preventDefault();
                setActiveTab(
                  activeTab === "transcript" ? "insights" : "transcript",
                );
              }
            }}
          >
            <Button
              role="tab"
              aria-selected={activeTab === "transcript"}
              aria-controls="panel-transcript"
              variant={activeTab === "transcript" ? "secondary" : "ghost"}
              onClick={() => setActiveTab("transcript")}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold"
            >
              <MessageSquare className="w-3.5 h-3.5 text-primary" />
              Transcript
            </Button>
            <Button
              role="tab"
              aria-selected={activeTab === "insights"}
              aria-controls="panel-insights"
              variant={activeTab === "insights" ? "secondary" : "ghost"}
              onClick={() => setActiveTab("insights")}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold"
            >
              <Sparkles className="w-3.5 h-3.5 text-muted-foreground" />
              Grammar Lab
            </Button>
          </div>

          <div className="text-xs text-muted-foreground font-mono flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="w-1.5 h-1.5 rounded-full bg-success animate-pulse"
            />
            SYNCED
          </div>
        </div>

        {/* Content Panel Area */}
        <div className="flex-1 overflow-hidden min-h-0 relative">
          {activeTab === "transcript" ? (
            <TranscriptTab
              currentTime={callDuration}
              lyrics={
                liveText
                  ? [...lyrics, { id: "live", text: liveText, time: callDuration }]
                  : lyrics
              }
            />
          ) : (
            <GrammarLabPanel insights={insights} />
          )}
        </div>
      </div>
    </div>
  );
}
