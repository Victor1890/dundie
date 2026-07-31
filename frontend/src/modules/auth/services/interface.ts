export interface RegisterPayload {
	email: string;
	password: string;
}

export interface LoginPayload {
	email: string;
	password: string;
}

export interface TokenResponse {
	jwt: string;
	user_uuid: string;
}

export interface UserResponse {
	uuid: string;
	email: string;
	createdAt: string;
	lastLoginAt?: string;
}

export type User = UserResponse;
