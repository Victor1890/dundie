import { memo } from "react";
import type { FieldValues, UseControllerProps } from "react-hook-form";
import {
  FormFieldWrapper,
  type FormFieldWrapperProps,
} from "@/modules/ui/components/common/form-builder/rhf/Wrapper";
import { FormControl, FormField } from "@/modules/ui/components/form";
import type { TextMaskProps } from "@/modules/ui/components/text-mask";
import { TextMask } from "@/modules/ui/components/text-mask";
import { cn } from "@/modules/ui/utils";

type Props<T extends FieldValues> = UseControllerProps<T> &
  TextMaskProps &
  FormFieldWrapperProps;

export const RHFPatternInput = memo(function RHFPatternInput<
  T extends FieldValues,
>({
  name,
  control,
  label,
  description,
  descriptionPosition,
  className,
  value,
  defaultValue: _defaultValue,
  readOnly: _readOnly,
  ...props
}: Props<T>) {
  return (
    <FormField
      control={control}
      name={name}
      render={({ field, fieldState }) => {
        return (
          <FormFieldWrapper
            label={label}
            description={description}
            descriptionPosition={descriptionPosition}
            errorMessage={fieldState.error?.message}
          >
            <FormControl className="mt-3">
              <TextMask
                {...props}
                {...field}
                value={field.value ?? value ?? ""}
                className={cn(
                  className,
                  fieldState.error?.message && "border-destructive border-2",
                )}
                onChange={(value) => {
                  props.onChange?.(value);
                  field.onChange(value);
                }}
              />
            </FormControl>
          </FormFieldWrapper>
        );
      }}
    />
  );
});
