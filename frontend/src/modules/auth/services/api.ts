import { BaseFetchProvider } from "@/modules/utils";
import type { LoginPayload, RegisterPayload, TokenResponse, UserResponse } from "./interface";

class AuthProvider extends BaseFetchProvider {
	async register(payload: RegisterPayload) {
		return this._post<TokenResponse>("/auth/register", payload);
	}

	async login(payload: LoginPayload) {
		return this._post<TokenResponse>("/auth/login", payload);
	}

	async me(options?: { query?: Record<string, any>; headers?: Record<string, string> }) {
		return this.get<UserResponse>("/auth/me", options?.query, options?.headers);
	}

	async logout() {
		return this._post<{ detail: string }>("/auth/logout", {});
	}
}

export const authProvider = new AuthProvider();
