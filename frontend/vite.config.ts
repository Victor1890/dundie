import babel from "@rolldown/plugin-babel";
import tailwindcss from "@tailwindcss/vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import viteReact, { reactCompilerPreset } from "@vitejs/plugin-react";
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
		test: { include: ["src/**/*.test.{ts,tsx}"] },
		plugins: [tailwindcss(), tanstackStart(), viteReact(), babel({ presets: [reactCompilerPreset()] })],
	};
});

export default config;
