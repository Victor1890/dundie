import { createFileRoute, redirect } from "@tanstack/react-router";

export const Route = createFileRoute("/_authed")({
  beforeLoad: ({ context, location }) => {
    if (context.session.isLogged) return;

    throw redirect({
      to: "/auth/login",
      statusCode: 302,
      search: {
        redirect_to: location.pathname,
        failure_redirect_to: "/",
      },
    });
  },
});
