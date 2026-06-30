import babel from "@rolldown/plugin-babel";
import tailwindcss from "@tailwindcss/vite";
// import { devtools } from "@tanstack/devtools-vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import viteReact, { reactCompilerPreset } from "@vitejs/plugin-react";
import Unfonts from "unplugin-fonts/vite";
import { defineConfig } from "vite";

const config = defineConfig({
	envPrefix: ["VITE_", "DD_"],
	resolve: { tsconfigPaths: true },
	plugins: [
		// devtools(),
		tailwindcss(),
		Unfonts({
			google: {
				families: [
					{
						name: "Geist",
						styles: "wght@400;500;600;700",
						defer: true,
					},
					{
						name: "Geist Mono",
						styles: "wght@400;500;600;700",
						defer: true,
					},
					{
						name: "Geist Fallback",
						styles: "wght@400;500;600;700",
						defer: true,
					},
					{
						name: "Geist Mono Fallback",
						styles: "wght@400;500;600;700",
						defer: true,
					},
					{
						name: "Inter",
						styles: "wght@400;500;600;700",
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
