import { CircleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { Alert, AlertDescription } from "@/modules/ui/components/alert";
import type { AlertI } from "@/modules/ui/components/common/form-builder/types";
import {
  FormDescription,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/modules/ui/components/form";
import { cn } from "@/modules/ui/utils";
import { WrapperAlert } from "./WrapperAlert";

type Props = {
  label: ReactNode | string;
  description?: string;
  descriptionPosition?: "top" | "bottom";
  errorMessage?: string;
  className?: string;
  labelClassName?: string;
  descriptionClassName?: string;
  errorContainerClassName?: string;
  errorIconClassName?: string;
  children: ReactNode;
  alert?: AlertI;
  inputType?: string;
  buttonAction?: ReactNode;
};

export type FormFieldWrapperProps = Omit<
  Props,
  | "children"
  | "errorIconClassName"
  | "errorContainerClassName"
  | "descriptionClassName"
  | "labelClassName"
  | "className"
  | "inputType"
>;

export function FormFieldWrapper({
  label,
  description,
  descriptionPosition = "bottom",
  errorMessage,
  className,
  labelClassName,
  descriptionClassName,
  errorContainerClassName,
  errorIconClassName,
  children,
  alert,
  inputType,
  ...props
}: Props) {
  return (
    <FormItem className={cn("w-full gap-0", className)}>
      {typeof label === "string" ? (
        <FormLabel
          className={cn(
            "text-sm font-semibold text-foreground leading-[120%]",
            labelClassName,
          )}
        >
          {label}
        </FormLabel>
      ) : (
        label
      )}
      <div className="space-y-3">
        {description && descriptionPosition === "top" && (
          <FormDescription
            className={cn(
              "font-inter text-[14px] leading-[140%] font-normal text-secondary-text",
              descriptionClassName,
            )}
          >
            {description}
          </FormDescription>
        )}

        {alert?.position === "top" && <WrapperAlert {...alert} />}

        {inputType === "file" && errorMessage && (
          <div className="my-3">
            <Alert className="gap-3 border-none bg-red-highlight [&>svg]:size-8 [&>svg]:transition-none flex items-start justify-center flex-col p-0">
              <AlertDescription className="p-6 text-destructive font-normal text-base leading-[150%] block">
                {errorMessage}
              </AlertDescription>
            </Alert>
          </div>
        )}

        {children}

        {description && descriptionPosition === "bottom" && (
          <FormDescription
            className={cn(
              "font-inter text-[14px] leading-[140%] font-normal text-secondary-text",
              descriptionClassName,
            )}
          >
            {description}
          </FormDescription>
        )}

        {props.buttonAction}

        {errorMessage && (
          <div
            role="alert"
            aria-live="polite"
            aria-atomic="true"
            className={cn(
              "flex items-start justify-start gap-1.5",
              errorContainerClassName,
            )}
          >
            <div className="max-h-5 flex items-center">
              <CircleAlert
                aria-hidden="true"
                className={cn(
                  "text-sm font-medium text-destructive size-5",
                  errorIconClassName,
                )}
              />
            </div>
            <FormMessage className="text-[14px] leading-[140%]">
              {errorMessage}
            </FormMessage>
          </div>
        )}

        {alert?.position === "bottom" && (
          <WrapperAlert className="mt-6" {...alert} />
        )}
      </div>
    </FormItem>
  );
}
