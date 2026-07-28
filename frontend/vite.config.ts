import babel from "@rolldown/plugin-babel";
import tailwindcss from "@tailwindcss/vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import viteReact, { reactCompilerPreset } from "@vitejs/plugin-react";
import Unfonts from "unplugin-fonts/vite";
import { devtools as tanStackDevtools } from '@tanstack/devtools-vite'
import { defineConfig } from "vite";

const config = defineConfig({
	envPrefix: ["VITE_", "DD_"],
	resolve: { tsconfigPaths: true },
	plugins: [
		tailwindcss(),
		tanStackDevtools(),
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
