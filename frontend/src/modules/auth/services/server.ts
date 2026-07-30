import { createServerFn } from "@tanstack/react-start";
import { setCookie } from "@tanstack/react-start/server";
import { authProvider } from "./api";
import type { LoginPayload } from "./interface";

export const signInFn = createServerFn({ method: "POST" })
	.inputValidator((data) => data as LoginPayload)
	.handler(async ({ data }) => {
		const res = await authProvider.login(data);
		setCookie("auth_token", res.jwt, {
			httpOnly: true,
			secure: import.meta.env.PROD,
			sameSite: "lax",
			path: "/",
			domain: import.meta.env.DD_SESSION_COOKIE_NAME,
			maxAge: 60 * 60 * 24 * 7,
		});

		return { success: true };
	});
