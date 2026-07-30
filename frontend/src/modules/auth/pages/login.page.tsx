import { Link, useNavigate } from "@tanstack/react-router";
import { useForm } from "react-hook-form";
import { z } from "zod";
import type { LoginPayload } from "@/modules/auth/services/interface";
import { Button } from "@/modules/ui/components/button";
import { FormFieldBuild } from "@/modules/ui/components/common/form-builder";
import type { IFieldConfig } from "@/modules/ui/components/common/form-builder/types";
import { Form } from "@/modules/ui/components/form";
import { zodResolver } from "@/modules/ui/components/form/resolver";
import { useLogin } from "../hooks/use-auth";
import { AuthLayout } from "../components/auth-layout";
import { SchemaPathBuilder } from "@/modules/ui/components/common/form-builder/libs/schema-path-builder";

const fields: Array<IFieldConfig<LoginPayload>> = [
  {
    label: "Email",
    name: "email",
    type: "text",
    placeholder: "user@example.com",
  },
  {
    label: "Password",
    name: "password",
    type: "text",
    placeholder: "••••••••",
  },
];

const schema = new SchemaPathBuilder([{ fields }]).build();

export function LoginPage() {
  const navigate = useNavigate();
  const login = useLogin();

  const form = useForm({
    resolver: zodResolver(schema),
    mode: "onSubmit",
  });

  const handleSubmit = (data: Record<string, unknown>) => {
    login.mutate(data as any as LoginPayload, {
      onSuccess: () => {
        navigate({ to: "/session" });
      },
    });
  };

  return (
    <AuthLayout>
      <Form {...form}>
        <form onSubmit={form.handleSubmit(handleSubmit)} className="space-y-4">
          <div className="text-center space-y-2">
            <h1 className="text-4xl font-normal tracking-tight text-foreground">
              Welcome back
            </h1>
            <p className="text-body">Sign in to your account</p>
          </div>

          <FormFieldBuild control={form.control} fields={fields} />

          <Button type="submit" className="w-full" disabled={login.isPending}>
            {login.isPending ? "Signing in..." : "Sign in"}
          </Button>

          <p className="text-center text-sm">
            <Link
              to="/auth/forgot-password"
              className="text-muted-foreground hover:text-foreground"
            >
              Forgot your password?
            </Link>
          </p>

          <p className="text-center text-sm text-muted-foreground">
            Don't have an account?{" "}
            <Link to="/auth/register" className="text-primary hover:underline">
              Sign up
            </Link>
          </p>
        </form>
      </Form>
    </AuthLayout>
  );
}
