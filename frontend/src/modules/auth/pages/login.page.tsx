import { useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { useLogin } from "../hooks";
import type { LoginPayload } from "@/modules/auth/services/interface";

interface LoginPageProps {
  redirect_to: string;
}

export function LoginPage({ redirect_to }: LoginPageProps) {
  const navigate = useNavigate();
  const login = useLogin();
  const [payload, setPayload] = useState<LoginPayload>({
    email: "",
    password: "",
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    login.mutate(payload, {
      onSuccess: () => {
        navigate({ to: redirect_to });
      },
    });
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
