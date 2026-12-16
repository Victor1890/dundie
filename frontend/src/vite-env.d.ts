/// <reference types="vite/client" />

interface ImportMetaEnv {
	readonly DD_PROXY?: string;
	readonly DD_FRONTEND_URL?: string;
	readonly DD_BACKEND_URL?: string;
	readonly DD_API_BASE_URL?: string;
	/** Optional override; defaults to the backend origin on `/ws`. */
	readonly DD_WS_BASE_URL?: string;
}

interface ImportMeta {
	readonly env: ImportMetaEnv;
}
