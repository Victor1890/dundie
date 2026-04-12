import { create } from "zustand";

interface VoiceChatState {
    isMuted: boolean;
    isListening: boolean;
    isSpeaking: boolean;
    isCallActive: boolean;
    showChat: boolean;
    currentTranscript: string;
    callDuration: number;

    setCurrentTranscript: (transcript: string) => void;
    toggleMute: () => void;
    setIsListening: (listening: boolean) => void;
    setIsSpeaking: (speaking: boolean) => void;
    setIsCallActive: (active: boolean) => void;
    toggleChat: () => void;
    incrementDuration: () => void;
    reset: () => void;
}

export const useVoiceChatStore = create<VoiceChatState>((set) => ({
    isMuted: false,
    isListening: false,
    isSpeaking: false,
    isCallActive: false,
    showChat: false,
    currentTranscript: "",
    callDuration: 0,

    setCurrentTranscript: (transcript) => {
        set({ currentTranscript: transcript });
    },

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
                currentTranscript: "",
            });
        } else {
            set({
                isCallActive: false,
                isListening: false,
                isSpeaking: false,
                currentTranscript: "",
            });
        }
    },

    toggleChat: () => {
        set((state) => ({ showChat: !state.showChat }));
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
            showChat: false,
            currentTranscript: "",
            callDuration: 0,
        });
    },
}));
