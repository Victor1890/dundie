const env = import.meta.env;

const trimSlash = (url: string) => url.replace(/\/$/, "");

/** The fallback is for dev: `vite.config.ts` stops a build without the variable. */
const backendUrl = trimSlash(env.DD_BACKEND_URL || "http://localhost:4000");

const wsBase = trimSlash(env.DD_WS_BASE_URL || `${backendUrl}/ws`);

export const appConfig = {
	/**
	 * WebSocket base: `DD_WS_BASE_URL`, else the backend origin on `/ws`.
	 * `DD_BACKEND_URL=/` means the page's own address, so read this in the browser only.
	 */
	get wsUrl() {
		return new URL(wsBase, window.location.href).href.replace(/^http/, "ws");
	},
};
