import { create } from "zustand";

interface VoiceChatState {
	sessionId: string | null;
	isMuted: boolean;
	isListening: boolean;
	isSpeaking: boolean;
	isCallActive: boolean;
	callDuration: number;
	latency: number;

	setSessionId: (id: string) => void;
	toggleMute: () => void;
	setIsListening: (listening: boolean) => void;
	setIsSpeaking: (speaking: boolean) => void;
	setIsCallActive: (active: boolean) => void;
	setLatency: (latency: number) => void;
	incrementDuration: () => void;
	reset: () => void;
}

export const useVoiceChatStore = create<VoiceChatState>((set) => ({
	sessionId: null,
	isMuted: false,
	isListening: false,
	isSpeaking: false,
	isCallActive: false,
	callDuration: 0,
	latency: 0,

	setLatency: (latency) => set({ latency }),

	setSessionId: (id) => set({ sessionId: id }),

	toggleMute: () => {
		set((state) => ({ isMuted: !state.isMuted }));
	},

	setIsListening: (listening) => {
		set({ isListening: listening });
	},

	setIsSpeaking: (speaking) => {
		set({ isSpeaking: speaking });
	},

	setIsCallActive: (active) => {
		if (active) {
			set({
				isCallActive: true,
				isListening: true,
				callDuration: 0,
			});
		} else {
			set({
				sessionId: null,
				isCallActive: false,
				isListening: false,
				isSpeaking: false,
			});
		}
	},

	incrementDuration: () => {
		set((state) => ({ callDuration: state.callDuration + 1 }));
	},

	reset: () => {
		set({
			sessionId: null,
			isMuted: false,
			isListening: false,
			isSpeaking: false,
			isCallActive: false,
			callDuration: 0,
			latency: 0,
		});
	},
}));
