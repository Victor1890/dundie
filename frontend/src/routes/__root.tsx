import { createRootRouteWithContext } from "@tanstack/react-router";
import type { RouterContext } from "@/router";
import { RootDocument } from "@/shared/root-document";
import interLatin from "@/shared/styles/fonts/inter-latin-wght-normal.woff2?url";
import "@/shared/styles/globals.css";

export const Route = createRootRouteWithContext<RouterContext>()({
	head: () => ({
		meta: [
			{
				charSet: "utf-8",
			},
			{
				name: "viewport",
				content: "width=device-width, initial-scale=1",
			},
			{
				title: "Dundie - Your AI Teacher for Learning English",
			},
			{
				name: "theme-color",
				content: "#fff9ee",
			},
		],
		links: [
			{ rel: "icon", type: "image/png", sizes: "32x32", href: "/favicon-32.png" },
			{ rel: "apple-touch-icon", href: "/favicon-180.png" },
			{ rel: "manifest", href: "/manifest.json" },
			{ rel: "preload", href: interLatin, as: "font", type: "font/woff2", crossOrigin: "anonymous" },
		],
	}),
	shellComponent: RootDocument,
});
