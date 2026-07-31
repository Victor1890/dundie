import { SignUpPage as SignUpPageComp } from "@/modules/auth/pages/signup.page";
import { createFileRoute, redirect } from "@tanstack/react-router";

export const Route = createFileRoute("/auth/signup")({
  beforeLoad: ({ context }) => {
    if (context.session.isLogged) {
      throw redirect({ to: "/session" });
    }
  },
  component: SignUpPage,
});

function SignUpPage() {
  return <SignUpPageComp />;
}
