const env = import.meta.env;

const trimSlash = (url: string) => url.replace(/\/$/, "");

/** The fallback is for dev: `vite.config.ts` stops a build without the variable. */
const backendUrl = trimSlash(env.DD_BACKEND_URL || "http://localhost:4000");

export const appConfig = {
	/** WebSocket base: `DD_WS_BASE_URL`, else the backend origin on `/ws`. */
	wsUrl: trimSlash(env.DD_WS_BASE_URL || `${backendUrl.replace(/^http/, "ws")}/ws`),
};
