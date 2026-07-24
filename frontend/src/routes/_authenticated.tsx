import { createFileRoute, Outlet, redirect } from "@tanstack/react-router";
import { authProvider } from "@/modules/auth/services/api";

export const Route = createFileRoute("/_authenticated")({
	beforeLoad: async ({ context, location }) => {
		const { authStore } = context;
		const { isAuthenticated } = authStore.getState();

		if (!isAuthenticated) {
			try {
				const user = await authProvider.me();
				authStore.getState().setAuth(user);
			} catch {
				throw redirect({
					to: "/login",
					search: {
						redirect: location.href,
					},
				});
			}
		}
	},
	component: AuthenticatedLayout,
});

function AuthenticatedLayout() {
	return <Outlet />;
}
