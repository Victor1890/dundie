/// <reference types="vite/client" />

interface ImportMetaEnv {
	readonly DD_PROXY: string;
	readonly DD_FRONTEND_URL: string;
	readonly DD_BACKEND_URL: string;
	readonly DD_API_BASE_URL: string;
	readonly DD_SESSION_COOKIE_NAME: string;
	readonly DD_SESSION_SECRET: string;
}

interface ImportMeta {
	readonly env: ImportMetaEnv;
}
