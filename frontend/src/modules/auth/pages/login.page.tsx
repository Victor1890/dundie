import { Link, useNavigate } from "@tanstack/react-router";
import type { LoginPayload } from "@/modules/auth/services/interface";
import { useLogin } from "../hooks/use-auth";
import { AuthCard } from "../components/auth-card";
import { Button } from "@/modules/ui/components/button";
import { FormFieldBuild } from "@/modules/ui/components/common/form-builder";
import type { IFormWizard } from "@/modules/ui/components/common/form-builder/form.types";
import { SchemaPathBuilder } from "@/modules/ui/components/common/form-builder/libs/schema-path-builder";
import { useForm } from "react-hook-form";
import { Form } from "@/modules/ui/components/form";
import { zodResolver } from "@/modules/ui/components/form/resolver";

const formData: IFormWizard = {
  name: "login",
  sections: [
    {
      title: "Login",
      fields: [
        {
          label: "Email",
          name: "email",
          type: "text",
          rules: [
            {
              type: "email",
              message: "Email should be valid",
            },
          ],
        },
        {
          label: "Password",
          name: "password",
          type: "text",
          rules: [
            {
              type: "nonempty",
              message: "Password is required",
            },
          ],
        },
      ],
    },
  ],
};

export function LoginPage() {
  const navigate = useNavigate();
  const login = useLogin();

  const schema = new SchemaPathBuilder(
    formData.sections,
    formData.logic,
  ).build();

  const form = useForm({
    resolver: zodResolver(schema),
    mode: "onSubmit",
  });

  const handleSubmit = (data: Record<string, unknown>) => {
    console.log("data: ", data);
    login.mutate(data as any as LoginPayload, {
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
      <Form {...form}>
        <form onSubmit={form.handleSubmit(handleSubmit)} className="space-y-4">
          <FormFieldBuild
            control={form.control}
            fields={formData.sections[0].fields}
          />

          <Button type="submit" className="w-full" disabled={login.isPending}>
            {login.isPending ? "Signing in..." : "Sign in"}
          </Button>
        </form>
      </Form>
    </AuthCard>
  );
}
