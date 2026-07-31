import type { CalendarDatePickerProps } from "@/modules/ui/components/calendar-date-picker";
import { CalendarDatePicker } from "@/modules/ui/components/calendar-date-picker";
import {
  FormFieldWrapper,
  type FormFieldWrapperProps,
} from "@/modules/ui/components/common/form-builder/rhf/Wrapper";
import { FormControl, FormField } from "@/modules/ui/components/form";
import { cn } from "@/modules/ui/utils";
import { es } from "date-fns/locale";
import type { ReactNode } from "react";
import { memo, useEffect, useId, useState } from "react";
import type { FieldValues, UseControllerProps } from "react-hook-form";

type Props<T extends FieldValues> = UseControllerProps<T> &
  Omit<CalendarDatePickerProps, "mode" | "date" | "onDateSelect"> &
  FormFieldWrapperProps & {
    placeholder?: string;
    minDate?: Date;
    maxDate?: Date;
    isDateUnavailable?: (_date: Date) => boolean;
    onSelect?: (_date: Date) => void;
    onDateSelect?: (_range: { from: Date; to: Date }) => void;
    required?: boolean;
    value?: string | Date;
    isDisabled?: boolean;
    isReadOnly?: boolean;
    endIcon?: ReactNode;
    className?: string;
  };

export const RHFDatePicker = memo(function RHFDatePicker<
  T extends FieldValues,
>({
  name,
  control,
  label,
  description,
  className,
  placeholder = "Selecciona una fecha",
  onSelect,
  value,
  isDisabled,
  ...props
}: Props<T>) {
  const [selectedDate, setSelectedDate] = useState<{
    from?: Date;
    to?: Date;
  }>({});

  const id = useId();

  useEffect(() => {
    if (!value) {
      setSelectedDate({ from: undefined, to: undefined });
      return;
    }

    const date = value instanceof Date ? value : new Date(value);
    if (!Number.isNaN(date.getTime())) {
      setSelectedDate({ from: date });
    }
  }, [value]);

  return (
    <FormField
      control={control}
      name={name}
      render={({ field, fieldState }) => {
        return (
          <FormFieldWrapper
            label={label}
            description={description}
            errorMessage={fieldState.error?.message}
          >
            <FormControl className="mt-3">
              <CalendarDatePicker
                id={id}
                name={name}
                {...props}
                locale={es}
                placeholder={placeholder}
                className={cn(
                  className,
                  "w-full flex items-center justify-start font-normal gap-2.5",
                  !field.value && "text-muted-foreground",
                  fieldState.error?.message && "border-destructive border-2",
                )}
                date={{
                  from: field.value
                    ? new Date(field.value)
                    : value
                      ? new Date(value)
                      : selectedDate.from,
                }}
                onDateSelect={({ from }) => {
                  setSelectedDate({ from });
                  field.onChange(from);
                  onSelect?.(from);
                }}
                variant="outline"
                numberOfMonths={1}
                fromDate={props.minDate}
                toDate={props.maxDate}
                disabled={(date) => {
                  if (isDisabled) return true;
                  if (props.isDateUnavailable)
                    return props.isDateUnavailable(date);
                  return false;
                }}
              />
            </FormControl>
          </FormFieldWrapper>
        );
      }}
    />
  );
});
