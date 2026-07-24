import { useMutation } from "@tanstack/react-query";
import { authProvider } from "../services/api";
import { useAuthStore } from "../store/auth.store";

export function useLogout() {
	const clearAuth = useAuthStore((s) => s.clearAuth);

	return useMutation({
		mutationFn: () => authProvider.logout(),
		onSettled: () => {
			clearAuth();
		},
	});
}
