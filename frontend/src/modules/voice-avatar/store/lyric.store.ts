import { create } from "zustand";

export interface ILyric {
	id: string;
	text: string;
	time: number;
	speaker?: "you";
}

interface LyricState {
	lyrics: ILyric[];
	addLyric: (lyric: ILyric | ((state: LyricState) => ILyric)) => void;
	removeLyric: (id: string) => void;
	clearLyrics: () => void;
}

export const useLyricStore = create<LyricState>((set) => ({
	lyrics: [],
	addLyric: (lyric) => {
		set((state) => ({ lyrics: [...state.lyrics, typeof lyric === "function" ? lyric(state) : lyric] }));
	},
	removeLyric: (id) => {
		set((state) => ({
			lyrics: state.lyrics.filter((l) => l.id !== id),
		}));
	},
	clearLyrics: () => {
		set({ lyrics: [] });
	},
}));
