import { create } from "zustand";
import type { ChatMessage } from "../types";

interface MessageState {
    messages: ChatMessage[];
    addMessage: (message: ChatMessage) => void;
    removeMessage: (id: string) => void;
    clearMessages: () => void;
}

export const useMessageStore = create<MessageState>((set) => ({
    messages: [],
    addMessage: (message) => {
        set((state) => ({ messages: [...state.messages, message] }));
    },
    removeMessage: (id) => {
        set((state) => ({
            messages: state.messages.filter((m) => m.id !== id),
        }));
    },
    clearMessages: () => {
        set({ messages: [] });
    },
}));