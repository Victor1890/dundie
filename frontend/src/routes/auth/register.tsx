import { RegisterPage as RegisterPageComp } from "@/modules/auth/pages/register.page";
import { createFileRoute, redirect } from "@tanstack/react-router";

export const Route = createFileRoute("/auth/register")({
  beforeLoad: ({ context }) => {
    if (context.session.isLogged) {
      throw redirect({ to: "/session" });
    }
  },
  component: RegisterPage,
});

function RegisterPage() {
  return <RegisterPageComp />;
}
