import { create } from "zustand";
import type { Suggestion } from "../engine/types";

export interface Turn {
	id: string;
	speaker: "you" | "eimy";
	text: string;
}

export interface GrammarInsight {
	id: string;
	original: string;
	corrected: string;
	suggestions: Suggestion[];
}

const OVERLOAD_NOTICE_MS = 4000;
let overloadTimer: ReturnType<typeof setTimeout> | undefined;

/** What the server told us during the call. Call lifecycle, mute and mic live in the engine. */
interface CallState {
	startedAt: number | null;
	turns: Turn[];
	/** Eimy's words for the reply in progress. */
	liveText: string;
	insights: GrammarInsight[];
	latency: number;
	speaking: boolean;
	/** The user finished a sentence and Eimy has not started to answer yet. */
	thinking: boolean;
	/** Heads-up before a call limit. */
	warning: string | null;
	overload: string | null;
	/** Why the last call ended. Shown on the start screen. */
	ended: string | null;

	begin: (startedAt: number) => void;
	reset: () => void;
	end: (notice: string | null) => void;
	addTurn: (speaker: Turn["speaker"], text: string) => void;
	/** Adds a piece of Eimy's speech. A leading space starts a new word. */
	appendLive: (piece: string) => void;
	clearLive: () => void;
	addInsight: (insight: Omit<GrammarInsight, "id">) => void;
	setLatency: (latency: number) => void;
	setSpeaking: (speaking: boolean) => void;
	setThinking: (thinking: boolean) => void;
	setWarning: (warning: string | null) => void;
	flashOverload: (text: string) => void;
}

const INITIAL = {
	startedAt: null,
	turns: [],
	liveText: "",
	insights: [],
	latency: 0,
	speaking: false,
	thinking: false,
	warning: null,
	overload: null,
	ended: null,
} satisfies Partial<CallState>;

export const useCallStore = create<CallState>((set) => ({
	...INITIAL,

	begin: (startedAt) => set({ ...INITIAL, startedAt }),
	reset: () => {
		clearTimeout(overloadTimer);
		set(INITIAL);
	},
	end: (notice) => {
		clearTimeout(overloadTimer);
		set({ ...INITIAL, ended: notice });
	},

	addTurn: (speaker, text) => set((s) => ({ turns: [...s.turns, { id: crypto.randomUUID(), speaker, text }] })),
	appendLive: (piece) => set((s) => ({ liveText: (s.liveText + piece).trimStart() })),
	clearLive: () => set({ liveText: "" }),
	addInsight: (insight) => set((s) => ({ insights: [...s.insights, { ...insight, id: crypto.randomUUID() }] })),
	setLatency: (latency) => set({ latency }),
	setSpeaking: (speaking) => set((s) => ({ speaking, thinking: speaking ? false : s.thinking })),
	setThinking: (thinking) => set({ thinking }),
	setWarning: (warning) => set({ warning }),
	flashOverload: (text) => {
		clearTimeout(overloadTimer);
		set({ overload: text });
		overloadTimer = setTimeout(() => set({ overload: null }), OVERLOAD_NOTICE_MS);
	},
}));
