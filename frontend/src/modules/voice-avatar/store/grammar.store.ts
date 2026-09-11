import { create } from "zustand";

export interface GrammarSuggestion {
	type: "correction" | "vocabulary" | "tip";
	original: string;
	replacement: string;
	explanation: string;
}

export interface GrammarInsight {
	id: string;
	original: string;
	corrected: string;
	suggestions: GrammarSuggestion[];
	latency_ms: number;
	timestamp: number;
}

interface GrammarState {
	insights: GrammarInsight[];
	addInsight: (insight: Omit<GrammarInsight, "id" | "timestamp">) => void;
	clearInsights: () => void;
}

export const useGrammarStore = create<GrammarState>((set) => ({
	insights: [],
	addInsight: (insight) =>
		set((state) => ({
			insights: [
				...state.insights,
				{
					...insight,
					id: crypto.randomUUID(),
					timestamp: Date.now(),
				},
			],
		})),
	clearInsights: () => set({ insights: [] }),
}));
