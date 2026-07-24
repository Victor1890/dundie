import { create } from "zustand";
import type { UserResponse } from "../services/interface";

export interface AuthState {
	user: UserResponse | null;
	isAuthenticated: boolean;
	setAuth: (user: UserResponse) => void;
	clearAuth: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
	user: null,
	isAuthenticated: false,
	setAuth: (user) => set({ user, isAuthenticated: true }),
	clearAuth: () => set({ user: null, isAuthenticated: false }),
}));
