"use client";

import { cn } from "@/modules/ui/utils";
import { VoiceAvatar } from "@/modules/voice-avatar/components/Avatar";
import { ChatDisplay } from "@/modules/voice-avatar/components/ChatDisplay";
import { CallControls } from "@/modules/voice-avatar/components/Controls";
import { formatDuration } from "@/modules/voice-avatar/utils/format";
import { AudioWaveform, User } from "lucide-react";
import { useState } from "react";

const ASSISTANT_NAME = "Maya";

const MAYA_RESPONSES = [
  "That's really interesting! Tell me more about that.",
  "I understand what you mean. How does that make you feel?",
  "I've been thinking about something similar lately.",
  "That sounds like a great idea!",
  "I appreciate you sharing that with me.",
  "What made you think of that?",
  "I couldn't agree more!",
  "That's a unique perspective. I hadn't considered it that way.",
];

export default function VoiceAvatarPage() {
  const [
    {
      isMuted,
      isListening,
      isSpeaking,
      isCallActive,
      showChat,
      currentTranscript,
      callDuration,
    },
    setController,
  ] = useState({
    isMuted: false,
    isListening: false,
    isSpeaking: false,
    isCallActive: false,
    showChat: false,
    currentTranscript: "",
    callDuration: 0,
  });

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
          onClick={() =>
            setController((prev) => ({ ...prev, showChat: !prev.showChat }))
          }
          className="mt-8 px-4 py-2 rounded-full bg-secondary text-secondary-foreground text-sm font-medium transition-all hover:bg-secondary/80 lg:hidden"
        >
          {showChat ? "Hide Chat" : "Show Chat"}
        </button>

        {/* Controls */}
        <div className="absolute bottom-6 left-6 right-6">
          <CallControls
            isMuted={isMuted}
            isListening={isListening}
            onMute={() =>
              setController((prev) => ({ ...prev, isMuted: !prev.isMuted }))
            }
            onEndCall={() =>
              setController((prev) => ({ ...prev, isCallActive: false }))
            }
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
            messages={[
              {
                id: "1",
                text: "Hey Maya, how's it going?",
                sender: "user",
                timestamp: new Date(),
                isTyping: false,
              },
            ]}
            callerName={ASSISTANT_NAME}
            isListening={isListening && !isMuted}
            currentTranscript={currentTranscript}
          />
        </div>
      </div>
    </div>
  );
}
