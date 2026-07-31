import { ForgotPasswordPage as ForgotPasswordPageComp } from "@/modules/auth/pages/forgot-password.page";
import { createFileRoute, redirect } from "@tanstack/react-router";

export const Route = createFileRoute("/auth/forgot-password")({
	beforeLoad: ({ context }) => {
		if (context.session.isLogged) {
			throw redirect({ to: "/session" });
		}
	},
	component: ForgotPasswordPage,
});

function ForgotPasswordPage() {
	return <ForgotPasswordPageComp />;
}
