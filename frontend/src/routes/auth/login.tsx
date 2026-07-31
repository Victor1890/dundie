import { LoginPage as LoginPageComp } from "@/modules/auth/pages/login.page";
import { createFileRoute, redirect } from "@tanstack/react-router";

export const Route = createFileRoute("/auth/login")({
  beforeLoad: ({ context }) => {
    const isLogged = context.session.isLogged;

    if (isLogged) {
      throw redirect({ to: "/session" });
    }
  },
  component: LoginPage,
});

function LoginPage() {
  return <LoginPageComp />;
}
