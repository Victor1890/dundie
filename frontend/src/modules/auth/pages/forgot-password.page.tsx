import { AuthLayout } from "../../ui/components/layout/auth";
import { Link } from "@tanstack/react-router";

export function ForgotPasswordPage() {
  return (
    <AuthLayout>
      <div className="text-center space-y-2">
        <h1 className="text-4xl font-normal tracking-tight text-foreground">
          Forgot password
        </h1>
        <p className="text-body">This feature is coming soon.</p>
      </div>

      <p className="text-center text-sm text-muted-foreground">
        Back to{" "}
        <Link
          to="/auth/login"
          search={{ redirect_to: "/session", failure_redirect_to: "/" }}
          className="text-primary hover:underline"
        >
          Sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
