import { createRootRouteWithContext } from "@tanstack/react-router";
import { createServerFn } from "@tanstack/react-start";
import { RootDocument } from "@/modules/core/root-document";
import type { RouterContext } from "@/router";
import { getCookie, getRequest } from "@tanstack/react-start/server";
import { useAppSession } from "@/modules/auth/session";
import { authProvider } from "@/modules/auth/services/api";
import "unfonts.css";
import "@/modules/ui/styles/globals.css";

const fetchSession = createServerFn({ method: "GET" }).handler(async () => {
  const request = getRequest();
  const session = await useAppSession();
  const authToken = getCookie("auth_token");

  const user = await authProvider
    .me({
      headers: {
        cookie: request.headers.get("cookie") || "",
      },
    })
    .catch(() => null);

  if (!authToken || !user) {
    await session.update({
      authToken: "",
      isLogged: false,
      user: null,
    });
    return session.data;
  }

  await session.update({
    authToken,
    isLogged: true,
    user,
  });

  return session.data;
});

export const Route = createRootRouteWithContext<RouterContext>()({
  beforeLoad: async ({ context }) => {
    const session = await context.queryClient.ensureQueryData({
      queryKey: ["session"],
      queryFn: fetchSession,
      staleTime: 1000 * 60 * 5,
      gcTime: 1000 * 60 * 5,
    });
    return {
      session,
    };
  },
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
  }),
  shellComponent: RootDocument,
});
