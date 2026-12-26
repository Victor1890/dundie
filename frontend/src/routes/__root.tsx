import { createRootRouteWithContext } from "@tanstack/react-router";
import type { RouterContext } from "@/router";
import { RootDocument } from "@/shared/root-document";
import interLatin from "@/shared/styles/fonts/inter-latin-wght-normal.woff2?url";
import "@/shared/styles/globals.css";

const TITLE = "Dundie - Your AI Teacher for Learning English";
const DESCRIPTION =
	"Eimy is your AI English teacher. Say hello to start, and she answers you in real time. You can interrupt her at any moment.";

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
				title: TITLE,
			},
			{ name: "description", content: DESCRIPTION },
			{ property: "og:type", content: "website" },
			{ property: "og:site_name", content: "Dundie" },
			{ property: "og:title", content: TITLE },
			{ property: "og:description", content: DESCRIPTION },
			// Link previews need a full address, so this is the website's image.
			{ property: "og:image", content: "https://dundie.victorrosario.dev/og-image.png" },
			{ name: "twitter:card", content: "summary_large_image" },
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
