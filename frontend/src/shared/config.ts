const env = import.meta.env;

/** Dev falls back to localhost; a production build must set the variable. */
function pick(key: keyof ImportMetaEnv, devDefault: string): string {
	const value = env[key];
	if (value) return value;
	if (env.DEV) return devDefault;
	throw new Error(`Missing environment variable ${key}`);
}

const trimSlash = (url: string) => url.replace(/\/$/, "");

const backendUrl = trimSlash(pick("DD_BACKEND_URL", "http://localhost:4000"));
const frontendUrl = trimSlash(pick("DD_FRONTEND_URL", "http://localhost:3000"));
const apiPath = pick("DD_API_BASE_URL", "/api");

export const appConfig = {
	/** REST base: the frontend origin when proxying, else the backend. */
	apiBase: `${env.DD_PROXY === "true" ? frontendUrl : backendUrl}${apiPath}`,
	/** WebSocket base: `DD_WS_BASE_URL`, else the backend origin on `/ws`. */
	wsUrl: trimSlash(env.DD_WS_BASE_URL || `${backendUrl.replace(/^http/, "ws")}/ws`),
};
