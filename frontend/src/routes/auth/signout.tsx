import { createFileRoute, redirect } from "@tanstack/react-router";
import { createServerFn } from "@tanstack/react-start";
import { useAppSession } from "@/modules/auth/session";
import { deleteCookie } from "@tanstack/react-start/server";

const logoutFn = createServerFn({ method: "POST" }).handler(async () => {
  const session = await useAppSession();
  await session.clear();

  deleteCookie("auth_token", {
    path: "/",
    maxAge: 0,
    httpOnly: true,
    sameSite: "lax",
    secure: import.meta.env.PROD,
    domain: import.meta.env.DD_SESSION_COOKIE_NAME,
  });

  throw redirect({
    to: "/",
    statusCode: 302,
  });
});

export const Route = createFileRoute("/auth/signout")({
  beforeLoad: async ({ context }) => {
    context.queryClient.removeQueries({ queryKey: ["session"] });
    await context.queryClient.invalidateQueries({ queryKey: ["session"] });
  },
  loader: () => logoutFn(),
});
