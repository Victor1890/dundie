import { createRouter as createTanStackRouter } from "@tanstack/react-router";
import { routeTree } from "@/routeTree.gen";
import { ErrorPage, NotFoundPage } from "@/shared/components/message-page";

export function getRouter() {
	return createTanStackRouter({
		routeTree,
		defaultNotFoundComponent: NotFoundPage,
		defaultErrorComponent: ErrorPage,
	});
}

declare module "@tanstack/react-router" {
	interface Register {
		router: ReturnType<typeof getRouter>;
	}
}
