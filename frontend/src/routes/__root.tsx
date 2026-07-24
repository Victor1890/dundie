import type { QueryClient } from "@tanstack/react-query";
import { createRootRouteWithContext } from "@tanstack/react-router";
import type { StoreApi } from "zustand";
import type { AuthState } from "@/modules/auth/store/auth.store";
import { RootDocument } from "@/modules/core/root-document";
import "unfonts.css";
import "@/modules/ui/styles/globals.css";

interface MyRouterContext {
	queryClient: QueryClient;
	authStore: StoreApi<AuthState>;
}

export const Route = createRootRouteWithContext<MyRouterContext>()({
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
		],
		// links: [
		// 	{
		// 		rel: "stylesheet",
		// 		href: appCss,
		// 	},
		// 	{
		// 		rel: "stylesheet",
		// 		href: stylesCss,
		// 	},
		// ],
	}),
	shellComponent: RootDocument,
});
