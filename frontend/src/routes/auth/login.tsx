import { LoginPage as LoginPageComp } from "@/modules/auth/pages/login.page";
import { createFileRoute, redirect } from "@tanstack/react-router";

export const Route = createFileRoute("/auth/login")({
  validateSearch: (search) => ({
    redirect_to: (search.redirect_to as string) || undefined,
    failure_redirect_to: (search.failure_redirect_to as string) || undefined,
  }),
  beforeLoad: ({ context }) => {
    const isLogged = context.session.isLogged;

    if (isLogged) {
      throw redirect({ to: "/session" });
    }
  },
  component: LoginPage,
});

function LoginPage() {
  const { redirect_to } = Route.useSearch();
  return <LoginPageComp redirect_to={redirect_to ?? "/"} />;
}
