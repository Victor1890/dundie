import { useMutation } from "@tanstack/react-query";
import { authProvider } from "../services/api";
import type { RegisterPayload } from "../services/interface";
import { useAuthStore } from "../store/auth.store";

export function useRegister() {
	const setAuth = useAuthStore((s) => s.setAuth);

	return useMutation({
		mutationFn: (payload: RegisterPayload) => authProvider.register(payload),
		onSuccess: async () => {
			const user = await authProvider.me();
			setAuth(user);
		},
	});
}
