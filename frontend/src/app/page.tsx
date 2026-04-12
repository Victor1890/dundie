"use client";

import { cn } from "@/modules/ui/utils";
import { VoiceAvatar } from "@/modules/voice-avatar/components/Avatar";
import { ChatDisplay } from "@/modules/voice-avatar/components/ChatDisplay";
import { CallControls } from "@/modules/voice-avatar/components/Controls";
import {
  useAudioPlayback,
  useSpeechRecognition,
} from "@/modules/voice-avatar/hooks";
import { voiceChatAvatarProvider } from "@/modules/voice-avatar/services/api";
import { useMessageStore } from "@/modules/voice-avatar/store";
import { useVoiceChatStore } from "@/modules/voice-avatar/store/voiceChat.store";
import { formatDuration } from "@/modules/voice-avatar/utils/format";
import { AudioWaveform, Phone, User } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef } from "react";

const ASSISTANT_NAME = "Maya";

export default function VoiceAvatarPage() {
  const {
    isMuted,
    isListening,
    isSpeaking,
    isCallActive,
    showChat,
    currentTranscript,
    callDuration,
    toggleMute,
    setIsCallActive,
    setIsSpeaking,
    toggleChat,
    incrementDuration,
  } = useVoiceChatStore();

  const { messages, addMessage, removeMessage } = useMessageStore();

  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const { play: handlePlay, stop: handleStop } = useAudioPlayback({
    handlePlay: () => setIsSpeaking(true),
    handleEnd: () => setIsSpeaking(false),
  });

  // Handle final speech transcript → add user message, call API, play response
  const handleFinalTranscript = useCallback(
    (text: string) => {
      // Add user message
      addMessage({
        id: `user-${Date.now()}`,
        text,
        sender: "user",
        timestamp: new Date(),
      });

      // Show typing indicator
      const typingId = `typing-${Date.now()}`;
      addMessage({
        id: typingId,
        text: "",
        sender: "caller",
        timestamp: new Date(),
        isTyping: true,
      });

      // Cancel previous in-flight request
      abortRef.current?.abort();
      abortRef.current = new AbortController();

      voiceChatAvatarProvider
        .sendMessage(text, { signal: abortRef.current.signal })
        .then(({ text: responseText, audio }) => {
          removeMessage(typingId);
          addMessage({
            id: `caller-${Date.now()}`,
            text: responseText,
            sender: "caller",
            timestamp: new Date(),
          });

          if (audio.size > 0) {
            handlePlay(audio);
          }
        })
        .catch((err) => {
          if (err instanceof DOMException && err.name === "AbortError") return;
          console.error("Chat API error:", err);
          removeMessage(typingId);
        });
    },
    [addMessage, removeMessage, handlePlay],
  );

  const { isSupported } = useSpeechRecognition(handleFinalTranscript);

  const handleStartCall = useCallback(() => {
    voiceChatAvatarProvider.reset().catch(() => {});
    setIsCallActive(true);
  }, [setIsCallActive]);

  const handleEndCall = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    handleStop();
    setIsCallActive(false);
  }, [setIsCallActive, handleStop]);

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

  if (!isSupported) {
    return (
      <div className="h-screen flex flex-col items-center justify-center gap-4 p-6">
        <h1 className="text-2xl font-semibold text-foreground">
          Speech Recognition Not Supported
        </h1>
        <p className="text-muted-foreground text-center">
          Unfortunately, your browser does not support the Speech Recognition
          API, which is required for this demo to function. Please try using the
          latest version of Chrome or Edge for the best experience.
        </p>
      </div>
    );
  }

  if (!isCallActive) {
    return (
      <div className="h-screen flex flex-col items-center justify-center gap-8 p-6">
        <div className="text-center">
          <h1 className="text-3xl md:text-4xl font-semibold text-foreground mb-2">
            {ASSISTANT_NAME}
          </h1>
          <p className="text-muted-foreground">by sesame</p>
        </div>

        <VoiceAvatar isPlaying={false} />

        <button
          type="button"
          onClick={handleStartCall}
          className=" cursor-pointer flex items-center gap-3 px-8 py-4 rounded-full bg-avatar-color text-black font-semibold text-lg transition-all hover:scale-105 hover:shadow-lg hover:shadow-avatar-color/25 active:scale-95"
        >
          <Phone className="w-5 h-5" />
          Start Call
        </button>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col lg:flex-row">
      <div className="flex-1 flex flex-col items-center justify-center p-6 lg:p-12 relative">
        <header>
          <div className="absolute top-6 left-6 flex items-center gap-2 text-primary">
            <AudioWaveform className="w-5 h-5" />
            <span className="text-sm font-medium">Research Preview</span>
          </div>

          <div className="absolute top-6 right-6">
            <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center">
              <User className="w-4 h-4 text-muted-foreground" />
            </div>
          </div>
        </header>

        {/* Caller Info */}
        <div className="text-center mb-8">
          <h1 className="text-2xl md:text-3xl font-semibold text-foreground">
            {ASSISTANT_NAME}{" "}
            <span className="text-muted-foreground font-normal">
              {formatDuration(callDuration)}
            </span>
          </h1>
          <p className="text-muted-foreground mt-1">by sesame</p>
        </div>

        <VoiceAvatar isPlaying={isSpeaking} />

        {/* Chat Toggle (mobile) */}
        <button
          type="button"
          onClick={toggleChat}
          className="cursor-pointer mt-8 px-4 py-2 rounded-full bg-secondary text-secondary-foreground text-sm font-medium transition-all hover:bg-secondary/80 lg:hidden"
        >
          {showChat ? "Hide Chat" : "Show Chat"}
        </button>

        {/* Controls */}
        <div className="absolute bottom-6 left-6 right-6">
          <CallControls
            isMuted={isMuted}
            isListening={isListening}
            onMute={toggleMute}
            onEndCall={handleEndCall}
          />
        </div>
      </div>

      {/* Chat Section */}
      <div
        className={cn(
          "lg:w-[45%] transition-all duration-500 ease-out",
          showChat ? "h-[50vh] lg:h-full" : "h-0 lg:h-full",
          "overflow-hidden",
        )}
      >
        <div className="h-full relative">
          {/* Live indicator */}
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 z-10">
            <div className="flex items-center gap-2 px-4 py-2 bg-card/90 backdrop-blur-sm rounded-full shadow-lg">
              <div className="flex items-center gap-1">
                <span
                  className={cn(
                    "w-0.5 h-3 rounded-full",
                    isListening
                      ? "bg-primary animate-pulse"
                      : "bg-muted-foreground",
                  )}
                />
                <span
                  className={cn(
                    "w-0.5 h-4 rounded-full delay-75",
                    isListening
                      ? "bg-primary animate-pulse"
                      : "bg-muted-foreground",
                  )}
                />
                <span
                  className={cn(
                    "w-0.5 h-2 rounded-full delay-150",
                    isListening
                      ? "bg-primary animate-pulse"
                      : "bg-muted-foreground",
                  )}
                />
              </div>
              <span className="text-sm font-medium text-foreground">
                {isListening ? "Live" : "Sync"}
              </span>
            </div>
          </div>

          <ChatDisplay
            messages={messages}
            callerName={ASSISTANT_NAME}
            isListening={isListening && !isMuted}
            currentTranscript={currentTranscript}
          />
        </div>
      </div>
    </div>
  );
}
