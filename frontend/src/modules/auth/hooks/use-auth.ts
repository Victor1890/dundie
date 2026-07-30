import { useMutation } from "@tanstack/react-query";
import { authProvider } from "../services/api";
import type { LoginPayload, RegisterPayload } from "../services/interface";
import { signInFn } from "../services/server";

export function useLogin() {
	return useMutation({
		mutationFn: (data: LoginPayload) => signInFn({ data }),
	});
}

export function useRegister() {
	return useMutation({
		mutationFn: (payload: RegisterPayload) => authProvider.register(payload),
	});
}
