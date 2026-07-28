import type { UserResponse } from "./services/interface";

export type SessionData = {
    authToken: string;
    isLogged: boolean;
    user: UserResponse
}