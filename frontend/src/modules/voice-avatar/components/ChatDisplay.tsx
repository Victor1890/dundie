import { useEffect, useRef } from "react";
import type { ChatMessage } from "../types";

interface ChatDisplayProps {
  messages: ChatMessage[];
  callerName: string;
  isListening?: boolean;
  currentTranscript?: string;
}

export function ChatDisplay({
  messages,
  callerName,
  isListening,
  currentTranscript,
}: ChatDisplayProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (bottomRef.current) {
      bottomRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, currentTranscript]);

  const formatTime = (date: Date) => {
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  };

  return (
    <div className="h-full flex flex-col bg-background">
      {/* Header */}
      <div className="shrink-0 px-6 py-4 border-b border-border">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-linear-to-br from-avatar-color to-avatar-color flex items-center justify-center shadow-lg">
            <span className="text-sm font-bold text-primary-foreground">
              {callerName.charAt(0).toUpperCase()}
            </span>
          </div>
          <div>
            <h2 className="text-base font-bold text-foreground tracking-tight">
              {callerName}
            </h2>
            <p className="text-xs text-muted-foreground">
              {isListening ? "Listening..." : "In call"}
            </p>
          </div>
          {/*{isListening && (
						<div className="ml-auto flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-avatar-color/10">
							<span className="w-2 h-2 rounded-full bg-avatar-color animate-pulse" />
							<span className="text-xs font-semibold text-avatar-color">
								Live
							</span>
						</div>
					)}*/}
        </div>
      </div>

      {/* Messages */}
      <div
        ref={containerRef}
        className="flex-1 overflow-y-auto scrollbar-hide px-4 py-4"
      >
        <div className="space-y-3 pb-4 last:pb-20">
          {messages.map((message) => {
            return (
              <div
                key={message.id}
                className={
                  "flex gap-3 animate-in fade-in slide-in-from-bottom-2 duration-300 flex-row"
                }
              >
                {/* Avatar */}
                <div
                  className={
                    "shrink-0 w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold bg-linear-to-br from-avatar-color to-avatar-color text-primary-foreground"
                  }
                >
                  {callerName.charAt(0).toUpperCase()}
                </div>

                {/* Message bubble */}
                <div className={"flex flex-col gap-1 max-w-[75%] items-start"}>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-medium text-muted-foreground">
                      {callerName}
                    </span>
                    <span className="text-xs text-muted-foreground/60">
                      {formatTime(message.timestamp)}
                    </span>
                  </div>
                  <div
                    className={
                      "px-4 py-2.5 rounded-2xl text-sm leading-relaxed font-medium bg-secondary text-foreground rounded-tl-sm"
                    }
                  >
                    {message.isTyping ? (
                      <div className="flex items-center gap-1 py-0.5 px-1">
                        <span className="w-1.5 h-1.5 bg-muted-foreground rounded-full animate-bounce" />
                        <span
                          className="w-1.5 h-1.5 bg-muted-foreground rounded-full animate-bounce"
                          style={{ animationDelay: "150ms" }}
                        />
                        <span
                          className="w-1.5 h-1.5 bg-muted-foreground rounded-full animate-bounce"
                          style={{ animationDelay: "300ms" }}
                        />
                      </div>
                    ) : (
                      message.text
                    )}
                  </div>
                </div>
              </div>
            );
          })}

          {/* Live transcript while user is speaking */}
          {isListening && currentTranscript && (
            <div className="flex gap-3 flex-row-reverse animate-in fade-in duration-200">
              <div className="shrink-0 w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold bg-muted text-foreground ring-2 ring-avatar-color">
                Y
              </div>
              <div className="flex flex-col gap-1 max-w-[75%] items-end">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-medium text-muted-foreground">
                    You
                  </span>
                  <span className="text-xs text-avatar-color flex items-center gap-1">
                    <span className="w-1.5 h-1.5 bg-avatar-color rounded-full animate-pulse" />
                    Speaking
                  </span>
                </div>
                <div className="px-4 py-2.5 rounded-2xl rounded-tr-sm text-sm leading-relaxed font-medium bg-avatar-color/80 text-primary-foreground">
                  {currentTranscript}
                  <span className="inline-block w-0.5 h-4 bg-foreground ml-1 animate-pulse align-middle" />
                </div>
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>
      </div>
    </div>
  );
}