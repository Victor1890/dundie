import { Link, useNavigate } from "@tanstack/react-router";
import { useForm } from "react-hook-form";
import { Button } from "@/modules/ui/components/button";
import { FormFieldBuild } from "@/modules/ui/components/common/form-builder";
import { Form } from "@/modules/ui/components/form";
import { zodResolver } from "@/modules/ui/components/form/resolver";
import { AuthLayout } from "../../ui/components/layout/auth";
import { useRegister } from "../hooks/use-auth";
import { SchemaPathBuilder } from "@/modules/ui/components/common/form-builder/libs/schema-path-builder";
import {
  FieldWizardActionTypeEnum,
  FieldWizardOperatorEnum,
  type IFormWizardField,
  type IFormWizardLogic,
} from "@/modules/ui/components/common/form-builder/form.types";

interface SignupFormData {
  name: string;
  email: string;
  password: string;
  confirmPassword: string;
}

// const signupSchema = z
//   .object({
//     name: z.string().min(1, "Name is required"),
//     email: z.string().email("Email should be valid"),
//     password: z.string().min(8, "Password must be at least 8 characters"),
//     confirmPassword: z.string(),
//   })
//   .refine((data) => data.password === data.confirmPassword, {
//     message: "Passwords don't match",
//     path: ["confirmPassword"],
//   });

const fields: Array<IFormWizardField> = [
  {
    label: "Full Name",
    name: "name",
    type: "text",
    placeholder: "John Doe",
    rules: [
      {
        type: "nonempty",
        message: "Name is required.",
      },
    ],
  },
  {
    label: "Email",
    name: "email",
    type: "text",
    placeholder: "m@example.com",
    description: {
      content:
        "We'll use this to contact you. We will not share your email with anyone else.",
    },
    rules: [
      {
        type: "nonempty",
        message: "Email is required.",
      },
      {
        type: "email",
        message: "Please enter a valid email address.",
      },
    ],
  },
  {
    label: "Password",
    name: "password",
    type: "password",
    description: {
      content: "Must be at least 8 characters long.",
    },
    rules: [
      {
        type: "nonempty",
        message: "Password is required.",
      },
      {
        type: "min",
        value: 8,
        message: "Password must be at least 8 characters long.",
      },
    ],
  },
  {
    label: "Confirm Password",
    name: "confirmPassword",
    type: "password",
    description: {
      content: "Please confirm your password.",
    },
    rules: [
      {
        type: "nonempty",
        message: "Please confirm your password.",
      },
    ],
  },
];

const logins: IFormWizardLogic[] = [
  {
    operator: FieldWizardOperatorEnum.AND,
    conditions: [
      {
        fieldName: "password",
        operator: FieldWizardOperatorEnum.NOT_EQUALS,
        actions: [
          {
            targetFieldName: "confirmPassword",
            type: FieldWizardActionTypeEnum.SET_ERROR_MESSAGE,
            value: "Passwords don't match",
          },
        ],
      },
    ],
  },
];

export function SignUpPage() {
  const navigate = useNavigate();
  const register = useRegister();

  const schema = new SchemaPathBuilder([{ fields }], logins).build();
  const form = useForm({
    resolver: zodResolver(schema),
    mode: "onSubmit",
  });

  const handleSubmit = (data: Record<string, unknown>) => {
    register.mutate(
      { ...(data as any as SignupFormData) },
      {
        onSuccess: () => {
          navigate({ to: "/" });
        },
      },
    );
  };

  return (
    <AuthLayout>
      <Form {...form}>
        <form onSubmit={form.handleSubmit(handleSubmit)} className="space-y-4">
          <div className="text-center space-y-2">
            <h1 className="text-4xl font-normal tracking-tight text-foreground">
              Create your account
            </h1>
            <p className="text-body">
              Fill in the form below to create your account
            </p>
          </div>

          <FormFieldBuild
            className="space-y-4"
            control={form.control}
            fields={fields}
          />

          <Button
            type="submit"
            className="w-full"
            disabled={register.isPending}
          >
            {register.isPending ? "Creating account..." : "Create Account"}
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
      </Form>
    </AuthLayout>
  );
}
