import { createRouter as createTanStackRouter } from "@tanstack/react-router";
import { setupRouterSsrQueryIntegration } from "@tanstack/react-router-ssr-query";
import * as TanstackQuery from "@/modules/core/integrations/tanstack-query/root-provider";
import { routeTree } from "@/routeTree.gen";
import type { QueryClient } from "@tanstack/react-query";
import type { SessionDataType } from "@/modules/auth/session";

export type RouterContext = {
  queryClient: QueryClient;
  session: SessionDataType;
};

export function getRouter() {
  const rqContext = TanstackQuery.getContext();

  const router = createTanStackRouter({
    routeTree,
    context: {
      ...rqContext,
      session: undefined!,
    },
    scrollRestoration: true,
    defaultPreload: "intent",
    defaultPreloadStaleTime: 0,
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
