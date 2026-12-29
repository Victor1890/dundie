import tailwindcss from "@tailwindcss/vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import viteReact from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

const config = defineConfig(({ command, mode }) => {
	// Without it the build succeeds, but the page only shows an error.
	if (command === "build" && !loadEnv(mode, process.cwd(), "DD_").DD_BACKEND_URL) {
		throw new Error("Set DD_BACKEND_URL to build. See .env.example.");
	}

	return {
		envPrefix: ["VITE_", "DD_"],
		resolve: { tsconfigPaths: true },
		// The build opens this server to write the static page. In a container, `localhost` may not reach it.
		preview: { host: "127.0.0.1" },
		test: { include: ["src/**/*.test.{ts,tsx}"] },
		plugins: [
			tailwindcss(),
			// One static page for every route, so any file server can host the build.
			tanstackStart({ spa: { enabled: true, prerender: { outputPath: "/index" } } }),
			viteReact(),
		],
	};
});

export default config;
