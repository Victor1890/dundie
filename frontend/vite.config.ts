import babel from "@rolldown/plugin-babel";
import tailwindcss from "@tailwindcss/vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import viteReact, { reactCompilerPreset } from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const config = defineConfig({
	envPrefix: ["VITE_", "DD_"],
	resolve: { tsconfigPaths: true },
	test: { include: ["src/**/*.test.{ts,tsx}"] },
	plugins: [tailwindcss(), tanstackStart(), viteReact(), babel({ presets: [reactCompilerPreset()] })],
});

export default config;
