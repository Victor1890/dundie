import { useMutation } from "@tanstack/react-query";
import type { LoginPayload, RegisterPayload } from "../services/interface";
import { authProvider } from "../services/api";

export function useLogin() {
	return useMutation({
		mutationFn: (payload: LoginPayload) => authProvider.login(payload)
	});
}

export function useRegister() {
	return useMutation({
		mutationFn: (payload: RegisterPayload) => authProvider.register(payload)
	});
}
