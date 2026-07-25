import { createFileRoute, Link, redirect, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { useRegister } from "@/modules/auth/hooks";
import { AuthCard } from "@/modules/ui/components/auth/auth-card";
import { Button } from "@/modules/ui/components/button";
import { Input } from "@/modules/ui/components/input";
import { Label } from "@/modules/ui/components/label";

export const Route = createFileRoute("/register")({
	beforeLoad: ({ context }) => {
		const { authStore } = context;
		const { isAuthenticated } = authStore.getState();

		if (isAuthenticated) {
			throw redirect({ to: "/" });
		}
	},
	component: RegisterPage,
});

function RegisterPage() {
	const navigate = useNavigate();
	const register = useRegister();
	const [email, setEmail] = useState("");
	const [password, setPassword] = useState("");

	const handleSubmit = (e: React.FormEvent) => {
		e.preventDefault();
		register.mutate(
			{ email, password },
			{
				onSuccess: () => {
					navigate({ to: "/" });
				},
			},
		);
	};

	return (
		<AuthCard
			title="Create an account"
			description="Sign up to get started"
			footer={
				<p className="text-center text-sm text-muted-foreground">
					Already have an account?{" "}
					<Link to="/login" search={{ redirect: "/" }} className="text-primary hover:underline">
						Sign in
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
						minLength={8}
					/>
				</div>

				{register.isError && (
					<p className="text-sm text-destructive" role="alert">
						{register.error.message}
					</p>
				)}

				<Button type="submit" className="w-full" disabled={register.isPending}>
					{register.isPending ? "Creating account..." : "Sign up"}
				</Button>
			</form>
		</AuthCard>
	);
}
