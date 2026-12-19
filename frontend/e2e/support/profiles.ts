export type ProfileName = "default" | "time-short" | "silence-short";
export type Limits = { time_limit: number; silence_limit: number };

export const PROFILES: Record<ProfileName, Limits> = {
	default: { time_limit: 900, silence_limit: 180 },
	"time-short": { time_limit: 8, silence_limit: 180 },
	"silence-short": { time_limit: 900, silence_limit: 6 },
};

export const CONTROL_URL = "http://127.0.0.1:4101";
export const BACKEND_URL = "http://localhost:4000";
