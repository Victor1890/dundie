import { useMutation } from "@tanstack/react-query";
import { authProvider } from "../services/api";
import type { LoginPayload } from "../services/interface";
import { useAuthStore } from "../store/auth.store";

export function useLogin() {
	const setAuth = useAuthStore((s) => s.setAuth);

	return useMutation({
		mutationFn: (payload: LoginPayload) => authProvider.login(payload),
		onSuccess: async () => {
			const user = await authProvider.me();
			setAuth(user);
		},
	});
}
