import { Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import type { LoginPayload } from "@/modules/auth/services/interface";
import { useLogin } from "../hooks/use-auth";
import { AuthCard } from "../components/auth-card";
import { Label } from "@/modules/ui/components/label";
import { Input } from "@/modules/ui/components/input";
import { Button } from "@/modules/ui/components/button";

export function LoginPage() {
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
        navigate({ to: "/session" });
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
          <Link to="/auth/register" className="text-primary hover:underline">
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
            value={payload.email}
            onChange={(e) =>
              setPayload((prev) => ({ ...prev, email: e.target.value }))
            }
            required
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            type="password"
            placeholder="••••••••"
            value={payload.password}
            onChange={(e) =>
              setPayload((prev) => ({ ...prev, password: e.target.value }))
            }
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
