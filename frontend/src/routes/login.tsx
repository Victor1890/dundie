import { createFileRoute, Link, redirect, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { useLogin } from "@/modules/auth/hooks";
import { AuthCard } from "@/modules/ui/components/auth/auth-card";
import { Button } from "@/modules/ui/components/button";
import { Input } from "@/modules/ui/components/input";
import { Label } from "@/modules/ui/components/label";

export const Route = createFileRoute("/login")({
	validateSearch: (search: Record<string, unknown>) => ({
		redirect: (search.redirect as string) || "/",
	}),
	beforeLoad: ({ context, search }) => {
		const { authStore } = context;
		const { isAuthenticated } = authStore.getState();

		if (isAuthenticated) {
			throw redirect({ to: search.redirect });
		}
	},
	component: LoginPage,
});

function LoginPage() {
	const navigate = useNavigate();
	const { redirect } = Route.useSearch();
	const login = useLogin();
	const [email, setEmail] = useState("");
	const [password, setPassword] = useState("");

	const handleSubmit = (e: React.FormEvent) => {
		e.preventDefault();
		login.mutate(
			{ email, password },
			{
				onSuccess: () => {
					navigate({ to: redirect });
				},
			},
		);
	};

	return (
		<AuthCard
			title="Welcome back"
			description="Sign in to your account"
			footer={
				<p className="text-center text-sm text-muted-foreground">
					Don't have an account?{" "}
					<Link to="/register" className="text-primary hover:underline">
						Sign up
					</Link>
				</p>
			}
		>
			<form onSubmit={handleSubmit} className="space-y-4">
				<div className="space-y-2">
					<Label htmlFor="email">Email</Label>
					<Input
						id="email"
						type="email"
						placeholder="user@example.com"
						value={email}
						onChange={(e) => setEmail(e.target.value)}
						required
					/>
				</div>

				<div className="space-y-2">
					<Label htmlFor="password">Password</Label>
					<Input
						id="password"
						type="password"
						placeholder="••••••••"
						value={password}
						onChange={(e) => setPassword(e.target.value)}
						required
					/>
				</div>

				{login.isError && (
					<p className="text-sm text-destructive" role="alert">
						{login.error.message}
					</p>
				)}

				<Button type="submit" className="w-full" disabled={login.isPending}>
					{login.isPending ? "Signing in..." : "Sign in"}
				</Button>
			</form>
		</AuthCard>
	);
}
