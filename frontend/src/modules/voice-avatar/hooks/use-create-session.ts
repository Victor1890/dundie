import { useMutation } from "@tanstack/react-query";
import { sessionProvider } from "../services/api";

export function useCreateSession() {
	return useMutation({
		mutationFn: () => sessionProvider.createSession(),
	});
}
