import type { QueryClient } from "@tanstack/react-query";
import { createRouter as createTanStackRouter } from "@tanstack/react-router";
import { setupRouterSsrQueryIntegration } from "@tanstack/react-router-ssr-query";
import { routeTree } from "@/routeTree.gen";
import { ErrorPage, NotFoundPage } from "@/shared/components/message-page";
import * as TanstackQuery from "@/shared/integrations/tanstack-query/root-provider";

export type RouterContext = {
	queryClient: QueryClient;
};

export function getRouter() {
	const rqContext = TanstackQuery.getContext();

	const router = createTanStackRouter({
		routeTree,
		context: {
			...rqContext,
		},
		scrollRestoration: true,
		defaultPreload: "intent",
		defaultPreloadStaleTime: 0,
		defaultNotFoundComponent: NotFoundPage,
		defaultErrorComponent: ErrorPage,
	});

	setupRouterSsrQueryIntegration({
		router,
		queryClient: rqContext.queryClient,
	});

	return router;
}

declare module "@tanstack/react-router" {
	interface Register {
		router: ReturnType<typeof getRouter>;
	}
}
