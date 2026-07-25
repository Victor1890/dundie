import { useCallback, useEffect, useState } from "react";
import { useVoiceChatStore } from "../store";

export type ConversationActivityEvent = "full_transcription" | "chunk_response" | "full_response" | "interrupted";

type Activity = "listening" | "thinking" | "speaking" | "ready";

const ACTIVITY_CONFIG: Record<
	Activity,
	{
		label: string;
		color: string;
		bgColor: string;
	}
> = {
	listening: {
		label: "Listening",
		color: "var(--primary)",
		bgColor: "var(--primary-glow)",
	},
	thinking: {
		label: "Thinking",
		color: "var(--timeline-thinking)",
		bgColor: "color-mix(in srgb, var(--timeline-thinking) 15%, transparent)",
	},
	speaking: {
		label: "Speaking",
		color: "var(--timeline-grep)",
		bgColor: "color-mix(in srgb, var(--timeline-grep) 15%, transparent)",
	},
	ready: {
		label: "Ready",
		color: "var(--muted-soft)",
		bgColor: "var(--surface-strong)",
	},
};

export function useConversationActivity() {
	const { isListening, isSpeaking } = useVoiceChatStore();
	const [processing, setProcessing] = useState(false);

	// Once Dundie starts speaking, the thinking phase is over.
	useEffect(() => {
		if (isSpeaking) {
			setProcessing(false);
		}
	}, [isSpeaking]);

	const recordActivity = useCallback((event: ConversationActivityEvent) => {
		switch (event) {
			case "full_transcription":
			case "chunk_response":
			case "full_response": {
				setProcessing(true);
				break;
			}
			case "interrupted": {
				setProcessing(false);
				break;
			}
		}
	}, []);

	let activity: Activity;
	if (isListening) {
		activity = "listening";
	} else if (isSpeaking) {
		activity = "speaking";
	} else if (processing) {
		activity = "thinking";
	} else {
		activity = "ready";
	}

	return {
		activity,
		recordActivity,
		...ACTIVITY_CONFIG[activity],
	};
}
