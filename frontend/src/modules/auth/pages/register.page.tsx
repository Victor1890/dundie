import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { Button } from "@/modules/ui/components/button";
import { Input } from "@/modules/ui/components/input";
import { Label } from "@/modules/ui/components/label";
import { AuthLayout } from "../components/auth-layout";
import { useRegister } from "../hooks/use-auth";

export function RegisterPage() {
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
		<AuthLayout>
			<div className="text-center space-y-2">
				<h1 className="text-4xl font-normal tracking-tight text-foreground">Create an account</h1>
				<p className="text-body">Sign up to get started</p>
			</div>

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

				<p className="text-center text-sm text-muted-foreground">
					Already have an account?{" "}
					<Link
						to="/auth/login"
						search={{ redirect_to: "/session", failure_redirect_to: "/" }}
						className="text-primary hover:underline"
					>
						Sign in
					</Link>
				</p>
			</form>
		</AuthLayout>
	);
}
