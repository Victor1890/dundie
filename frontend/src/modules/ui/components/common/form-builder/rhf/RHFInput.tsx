import { memo } from "react";
import type { FieldValues, UseControllerProps } from "react-hook-form";
import {
  FormFieldWrapper,
  type FormFieldWrapperProps,
} from "@/modules/ui/components/common/form-builder/rhf/Wrapper";
import { FormControl, FormField } from "@/modules/ui/components/form";
import { Input } from "@/modules/ui/components/input";
import { cn } from "@/modules/ui/utils";

type Props<T extends FieldValues> = UseControllerProps<T> &
  React.ComponentProps<"input"> &
  FormFieldWrapperProps & {};

export const RHFInput = memo(function RHFInput<T extends FieldValues>({
  name,
  control,
  label,
  description,
  descriptionPosition = "bottom",
  className,
  ...props
}: Props<T>) {
  return (
    <FormField
      control={control}
      name={name}
      defaultValue={props.defaultValue}
      render={({ field, fieldState }) => {
        return (
          <FormFieldWrapper
            label={label}
            description={description}
            descriptionPosition={descriptionPosition}
            errorMessage={fieldState.error?.message}
            alert={props.alert}
            className="font-inter"
          >
            <FormControl className="mt-2">
              <Input
                {...field}
                {...props}
                value={field.value ?? props.value ?? props.defaultValue ?? ""}
                className={cn(
                  className,
                  "disabled:opacity-100",
                  fieldState.error?.message && "border-destructive border-2",
                )}
                onChange={(event) => {
                  props.onChange?.(event);
                  field.onChange(event);
                }}
              />
            </FormControl>
          </FormFieldWrapper>
        );
      }}
    />
  );
});
