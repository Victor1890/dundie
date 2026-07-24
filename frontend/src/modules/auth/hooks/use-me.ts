import { useQuery } from "@tanstack/react-query";
import { authProvider } from "../services/api";
import type { UserResponse } from "../services/interface";
import { useAuthStore } from "../store/auth.store";

export function useMe() {
	const setAuth = useAuthStore((s) => s.setAuth);
	const clearAuth = useAuthStore((s) => s.clearAuth);

	return useQuery({
		queryKey: ["auth", "me"],
		queryFn: async () => {
			const user = await authProvider.me();
			setAuth(user);
			return user;
		},
		retry: false,
		staleTime: 5 * 60 * 1000,
		throwOnError: false,
		meta: {
			onSettled: (_data: UserResponse | undefined, error: Error | null) => {
				if (error) clearAuth();
			},
		},
	});
}
