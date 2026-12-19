import babel from "@rolldown/plugin-babel";
import tailwindcss from "@tailwindcss/vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import viteReact, { reactCompilerPreset } from "@vitejs/plugin-react";
import Unfonts from "unplugin-fonts/vite";
import { defineConfig } from "vitest/config";

const config = defineConfig({
	envPrefix: ["VITE_", "DD_"],
	resolve: { tsconfigPaths: true },
	test: { include: ["src/**/*.test.{ts,tsx}"] },
	plugins: [
		tailwindcss(),
		Unfonts({
			google: {
				families: [
					{
						name: "Inter",
						styles: "wght@400;500;600;700",
						defer: true,
					},
					{
						name: "JetBrains Mono",
						styles: "wght@400;500",
						defer: true,
					},
				],
			},
		}),
		tanstackStart(),
		viteReact(),
		babel({ presets: [reactCompilerPreset()] }),
	],
});

export default config;
