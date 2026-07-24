import { AudioWaveform, MessageSquare, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/modules/ui/components/button";
import { cn } from "@/modules/ui/utils";
import { AuroraCanvas } from "../components/AuroraCanvas";
import { CallStatusHud } from "../components/CallStatusHud";
import { CallControls } from "../components/Controls";
import { GrammarLabPanel } from "../components/GrammarLabPanel";
// import { PreCallModal } from "../components/PreCallModal";
import { StartCallScreen } from "../components/StartCallScreen";
import { TranscriptTab } from "../components/TranscriptTab";
import { useAudioAnalyser, useCreateSession, useWebSocketStream } from "../hooks";
import { AudioPlaybackService } from "../libs/audio-playback";
import { useLyricStore, useVoiceChatStore } from "../store";

export function VoiceAvatarPage() {
	const {
		isMuted,
		isListening,
		isCallActive,
		callDuration,
		toggleMute,
		setIsCallActive,
		setIsSpeaking,
		incrementDuration,
	} = useVoiceChatStore();

	const { lyrics, addLyric, clearLyrics } = useLyricStore();

	const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
	const abortRef = useRef<AbortController | null>(null);
	const audioPlayerRef = useRef<AudioPlaybackService | null>(null);

	const { volume } = useAudioAnalyser(isCallActive);
	const [activeTab, setActiveTab] = useState<"transcript" | "insights">("transcript");
	const createSession = useCreateSession();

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
					if (data.type === "chunk_response") return;
					setIsSpeaking(true);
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
		createSession.mutate(undefined, {
			onSuccess: () => {
				audioPlayerRef.current = new AudioPlaybackService();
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

	// if (!isCallActive && !userData?.name) {
	// 	return (
	// 		<main className="min-h-screen bg-background flex flex-col items-center justify-center gap-6 p-6">
	// 			<div className="flex flex-col items-center gap-4 animate-fade-in">
	// 				<div className="relative flex h-16 w-16 items-center justify-center rounded-2xl bg-card border border-border text-primary shadow-2xl">
	// 					<AudioWaveform className="w-8 h-8 text-primary" />
	// 					<span className="absolute -top-1 -right-1 flex h-3.5 w-3.5">
	// 						<span
	// 							aria-hidden="true"
	// 							className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary opacity-75"
	// 						/>
	// 						<span aria-hidden="true" className="relative inline-flex rounded-full h-3.5 w-3.5 bg-primary" />
	// 					</span>
	// 				</div>
	// 				<div className="text-center">
	// 					<h1 className="text-xl font-bold text-foreground">{ASSISTANT_NAME}</h1>
	// 					<p className="text-sm text-muted-foreground mt-1">Refined AI Language Companion</p>
	// 				</div>
	// 			</div>
	// 			<PreCallModal open callerName={ASSISTANT_NAME} onStart={handleStartCall} />
	// 		</main>
	// 	);
	// }

	if (!isCallActive) {
		return (
			<div className="min-h-screen bg-background flex flex-col items-center justify-center p-6">
				<div className="max-w-md w-full bg-card/40 border border-border/80 rounded-3xl p-8 backdrop-blur-xl shadow-2xl text-center space-y-6">
					<div className="mx-auto flex h-20 w-20 items-center justify-center rounded-full bg-primary/10 border border-primary/20 text-primary">
						<AudioWaveform className="h-10 w-10" />
					</div>
					<div>
						<h2 className="text-2xl font-bold text-foreground tracking-tight">Ready for your practice session?</h2>
						<p className="text-muted-foreground mt-2">
							Dundie is waiting. Click below to start your real-time English conversation.
						</p>
					</div>
					<StartCallScreen onStartCall={() => handleStartCall()} isStarting={createSession.isPending} />
				</div>
			</div>
		);
	}

	return (
		<div className="h-[calc(100vh-var(--header-height))] bg-background text-foreground flex flex-col lg:flex-row w-full overflow-hidden">
			{/* Left Focus Panel: Main Avatar Canvas & Visualizer */}
			<div className="flex-1 flex flex-col items-center justify-between p-8 relative border-r border-border bg-linear-to-b from-background to-card/20">
				{/* Top Status HUD */}
				<CallStatusHud />

				{/* Avatar Central Arena */}
				<div className="flex flex-col items-center justify-center my-auto gap-6">
					<div className="relative group transition-all duration-500">
						<div className="absolute -inset-4 bg-primary/5 rounded-full blur-2xl group-hover:bg-primary/10 transition-all duration-500" />
						<AuroraCanvas
							volume={volume}
							className="relative w-44 h-44 md:w-56 md:h-56 filter drop-shadow-[0_0_24px_var(--primary-glow)]"
						/>
					</div>
					<div className="text-center space-y-1">
						<p className="text-xs font-medium text-muted-foreground">
							{isListening ? "Listening intently..." : "Speaking gracefully..."}
						</p>
					</div>
				</div>

				{/* Call Controller */}
				<div className="w-full max-w-lg">
					<CallControls isMuted={isMuted} isListening={isListening} onMute={toggleMute} onEndCall={handleEndCall} />
				</div>
			</div>

			{/* Right Interactive Sidebar: Transcript and Contextual Learning insights */}
			<div className="w-full lg:w-105 shrink-0 border-t lg:border-t-0 border-border bg-card/30 flex flex-col h-[50vh] lg:h-full">
				{/* Tab Header Selector */}
				<div className="flex items-center justify-between border-b border-border p-4 shrink-0 bg-background/40">
					<div
						role="tablist"
						className="flex items-center gap-1 p-1 bg-background border border-border rounded-xl"
						onKeyDown={(e) => {
							if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
								e.preventDefault();
								setActiveTab(activeTab === "transcript" ? "insights" : "transcript");
							}
						}}
					>
						<Button
							role="tab"
							aria-selected={activeTab === "transcript"}
							aria-controls="panel-transcript"
							variant={activeTab === "transcript" ? "secondary" : "ghost"}
							onClick={() => setActiveTab("transcript")}
							className={cn(
								"flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold",
								activeTab === "transcript"
									? "shadow-inner hover:bg-secondary hover:text-foreground dark:hover:bg-secondary dark:hover:text-foreground"
									: "hover:bg-muted hover:text-foreground dark:hover:bg-muted dark:hover:text-foreground",
							)}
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
							className={cn(
								"flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold",
								activeTab === "insights"
									? "shadow-inner hover:bg-secondary hover:text-foreground dark:hover:bg-secondary dark:hover:text-foreground"
									: "hover:bg-muted hover:text-foreground dark:hover:bg-muted dark:hover:text-foreground",
							)}
						>
							<Sparkles className="w-3.5 h-3.5 text-info" />
							Grammar Lab
						</Button>
					</div>

					<div className="text-xs text-muted-foreground font-mono flex items-center gap-1.5">
						<span aria-hidden="true" className="w-1.5 h-1.5 rounded-full bg-success animate-pulse" />
						SYNCED
					</div>
				</div>

				{/* Content Panel Area */}
				<div className="flex-1 overflow-hidden min-h-0 relative">
					{activeTab === "transcript" ? (
						<TranscriptTab currentTime={callDuration} lyrics={lyrics} />
					) : (
						<GrammarLabPanel lyrics={lyrics} />
					)}
				</div>
			</div>
		</div>
	);
}
