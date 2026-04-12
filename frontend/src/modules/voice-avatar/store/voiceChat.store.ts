import { create } from "zustand";
import type { ChatMessage } from "../types";

interface VoiceChatState {
    messages: ChatMessage[];
    isMuted: boolean;
    isListening: boolean;
    isSpeaking: boolean;
    isCallActive: boolean;
    showChat: boolean;
    currentTranscript: string;
    callDuration: number;

    addMessage: (message: ChatMessage) => void;
    removeMessage: (id: string) => void;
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
    messages: [],
    isMuted: false,
    isListening: false,
    isSpeaking: false,
    isCallActive: false,
    showChat: false,
    currentTranscript: "",
    callDuration: 0,

    addMessage: (message) => {
        set((state) => ({ messages: [...state.messages, message] }));
    },

    removeMessage: (id) => {
        set((state) => ({
            messages: state.messages.filter((m) => m.id !== id),
        }));
    },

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
                messages: [],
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
            messages: [],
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
