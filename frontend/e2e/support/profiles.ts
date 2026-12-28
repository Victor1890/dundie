export type ProfileName = "default" | "silence-short";
export type Limits = { silence_limit: number };

export const PROFILES: Record<ProfileName, Limits> = {
	default: { silence_limit: 180 },
	"silence-short": { silence_limit: 6 },
};

export const CONTROL_URL = "http://127.0.0.1:4101";
export const BACKEND_URL = "http://localhost:4000";
