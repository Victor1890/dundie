import { create } from "zustand";

interface VoiceChatState {
	isMuted: boolean;
	isListening: boolean;
	isSpeaking: boolean;
	isCallActive: boolean;
	showLyrics: boolean;
	callDuration: number;

	toggleMute: () => void;
	setIsListening: (listening: boolean) => void;
	setIsSpeaking: (speaking: boolean) => void;
	setIsCallActive: (active: boolean) => void;
	toggleLyrics: () => void;
	incrementDuration: () => void;
	reset: () => void;
}

export const useVoiceChatStore = create<VoiceChatState>((set) => ({
	isMuted: false,
	isListening: false,
	isSpeaking: false,
	isCallActive: false,
	showLyrics: false,
	callDuration: 0,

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
				isCallActive: false,
				isListening: false,
				isSpeaking: false,
			});
		}
	},

	toggleLyrics: () => {
		set((state) => ({ showLyrics: !state.showLyrics }));
	},

	incrementDuration: () => {
		set((state) => ({ callDuration: state.callDuration + 1 }));
	},

	reset: () => {
		set({
			isMuted: false,
			isListening: false,
			isSpeaking: false,
			isCallActive: false,
			showLyrics: false,
			callDuration: 0,
		});
	},
}));
