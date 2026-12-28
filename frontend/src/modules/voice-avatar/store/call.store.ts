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
	/** When the model was first ready. The call length counts from here, reconnects included. */
	startedAt: number | null;
	/** Kept after the call for review, until the next one connects. */
	turns: Turn[];
	/** Eimy's words for the reply in progress. */
	liveText: string;
	insights: GrammarInsight[];
	speaking: boolean;
	/** We do not hear the learner, and the call ends at `endsAt`. */
	warning: { endsAt: number } | null;
	overload: string | null;
	/** Why the last call ended. Null when the learner hung up. */
	ended: string | null;
	/** Length of the last call in seconds. Null when it never went live. A new call that stops before its mic opens leaves it as it was. */
	endedAfter: number | null;

	begin: () => void;
	goLive: (now: number) => void;
	/** The connection dropped. Keeps the transcript, and clears what belonged to the old conversation. */
	interrupt: () => void;
	reset: () => void;
	end: (notice: string | null, now: number) => void;
	addTurn: (speaker: Turn["speaker"], text: string) => void;
	/** Adds a piece of Eimy's speech. A leading space starts a new word. */
	appendLive: (piece: string) => void;
	clearLive: () => void;
	addInsight: (insight: Omit<GrammarInsight, "id">) => void;
	setSpeaking: (speaking: boolean) => void;
	setWarning: (warning: CallState["warning"]) => void;
	flashOverload: (text: string) => void;
}

const INITIAL = {
	startedAt: null,
	turns: [],
	liveText: "",
	insights: [],
	speaking: false,
	warning: null,
	overload: null,
	ended: null,
	endedAfter: null,
} satisfies Partial<CallState>;

/** The transcript, with the reply in progress as its last turn. */
const allTurns = ({ turns, liveText }: CallState): Turn[] =>
	liveText ? [...turns, { id: crypto.randomUUID(), speaker: "eimy", text: liveText }] : turns;

export const useCallStore = create<CallState>((set) => ({
	...INITIAL,

	begin: () => set(INITIAL),
	goLive: (now) => set((s) => ({ startedAt: s.startedAt ?? now })),
	interrupt: () => set((s) => ({ turns: allTurns(s), liveText: "", speaking: false, warning: null })),
	reset: () => {
		clearTimeout(overloadTimer);
		set(INITIAL);
	},
	end: (notice, now) => {
		clearTimeout(overloadTimer);
		set((s) => ({
			...INITIAL,
			turns: allTurns(s),
			ended: notice,
			endedAfter: s.startedAt === null ? s.endedAfter : Math.max(0, Math.floor((now - s.startedAt) / 1000)),
		}));
	},

	addTurn: (speaker, text) => set((s) => ({ turns: [...s.turns, { id: crypto.randomUUID(), speaker, text }] })),
	appendLive: (piece) => set((s) => ({ liveText: (s.liveText + piece).trimStart() })),
	clearLive: () => set({ liveText: "" }),
	addInsight: (insight) => set((s) => ({ insights: [...s.insights, { ...insight, id: crypto.randomUUID() }] })),
	setSpeaking: (speaking) => set({ speaking }),
	setWarning: (warning) => set({ warning }),
	flashOverload: (text) => {
		clearTimeout(overloadTimer);
		set({ overload: text });
		overloadTimer = setTimeout(() => set({ overload: null }), OVERLOAD_NOTICE_MS);
	},
}));
