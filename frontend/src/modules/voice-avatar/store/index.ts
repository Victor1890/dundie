import { create } from "zustand";
import type { ChatMessage } from "../types";

const CALLER_RESPONSES = [
    "That's really interesting! Tell me more about that.",
    "I understand what you mean. How does that make you feel?",
    "I've been thinking about something similar lately.",
    "That sounds like a great idea!",
    "I appreciate you sharing that with me.",
    "What made you think of that?",
    "I couldn't agree more!",
    "That's a unique perspective. I hadn't considered it that way.",
];

interface VoiceChatState {
    messages: ChatMessage[];
    isMuted: boolean;
    isListening: boolean;
    isSpeaking: boolean;
    isCallActive: boolean;
    showChat: boolean;
    currentTranscript: string;
    callDuration: number;

    addUserMessage: (text: string) => void;
    addCallerMessage: (text: string) => void;
    setCurrentTranscript: (transcript: string) => void;
    toggleMute: () => void;
    setIsListening: (listening: boolean) => void;
    setIsSpeaking: (speaking: boolean) => void;
    startCall: () => void;
    endCall: () => void;
    toggleChat: () => void;
    incrementDuration: () => void;
    reset: () => void;
}

let responseIndex = 0;

function getNextResponse(): string {
    const response = CALLER_RESPONSES[responseIndex % CALLER_RESPONSES.length];
    responseIndex++;
    return response;
}

export const useVoiceChatStore = create<VoiceChatState>((set, get) => ({
    messages: [],
    isMuted: false,
    isListening: false,
    isSpeaking: false,
    isCallActive: false,
    showChat: false,
    currentTranscript: "",
    callDuration: 0,

    addUserMessage: (text: string) => {
        const userMsg: ChatMessage = {
            id: `user-${Date.now()}`,
            text,
            sender: "user",
            timestamp: new Date(),
        };
        set((state) => ({ messages: [...state.messages, userMsg] }));

        // Simulate caller typing
        const typingId = `typing-${Date.now()}`;
        setTimeout(() => {
            set((state) => ({
                messages: [
                    ...state.messages,
                    {
                        id: typingId,
                        text: "",
                        sender: "caller",
                        timestamp: new Date(),
                        isTyping: true,
                    },
                ],
                isSpeaking: true,
            }));
        }, 500);

        // Replace typing with actual response
        const delay = 1500 + Math.random() * 1500;
        setTimeout(() => {
            const response = getNextResponse();
            set((state) => ({
                messages: [
                    ...state.messages.filter((m) => m.id !== typingId),
                    {
                        id: `caller-${Date.now()}`,
                        text: response,
                        sender: "caller",
                        timestamp: new Date(),
                    },
                ],
                isSpeaking: false,
            }));
        }, delay);
    },

    addCallerMessage: (text: string) => {
        const msg: ChatMessage = {
            id: `caller-${Date.now()}`,
            text,
            sender: "caller",
            timestamp: new Date(),
        };
        set((state) => ({ messages: [...state.messages, msg] }));
    },

    setCurrentTranscript: (transcript: string) => {
        set({ currentTranscript: transcript });
    },

    toggleMute: () => {
        set((state) => ({ isMuted: !state.isMuted }));
    },

    setIsListening: (listening: boolean) => {
        set({ isListening: listening });
    },

    setIsSpeaking: (speaking: boolean) => {
        set({ isSpeaking: speaking });
    },

    startCall: () => {
        set({
            isCallActive: true,
            isListening: true,
            callDuration: 0,
            messages: [],
            currentTranscript: "",
        });
    },

    endCall: () => {
        set({
            isCallActive: false,
            isListening: false,
            isSpeaking: false,
            currentTranscript: "",
        });
    },

    toggleChat: () => {
        set((state) => ({ showChat: !state.showChat }));
    },

    incrementDuration: () => {
        set((state) => ({ callDuration: state.callDuration + 1 }));
    },

    reset: () => {
        responseIndex = 0;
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
