/* eslint-disable @typescript-eslint/ban-ts-comment */
import { memo, useEffect, useMemo, useRef, useState } from "react";
import type { FieldValues, UseControllerProps } from "react-hook-form";
import { useFormContext } from "react-hook-form";

import type {
  ComboboxOption,
  ComboboxProps,
} from "@/modules/ui/components/combobox";
import { Combobox } from "@/modules/ui/components/combobox";
import {
  FormFieldWrapper,
  type FormFieldWrapperProps,
} from "@/modules/ui/components/common/form-builder/rhf/Wrapper";
import { FormControl, FormField } from "@/modules/ui/components/form";
import { cn } from "@/modules/ui/utils";

type Props<T extends FieldValues> = UseControllerProps<T> &
  Omit<ComboboxProps, "options"> &
  FormFieldWrapperProps & {
    isLoading?: boolean;
    dependentOn?: string | string[];
    options:
      | Array<ComboboxOption>
      | ((
          dependentValue: string | Record<string, string>,
          ctx: { signal: AbortSignal },
        ) => MaybePromise<Array<ComboboxOption>>);
    value?: string;
  };

export const RHFCombobox = memo(function RHFCombobox<T extends FieldValues>({
  name,
  control,
  label,
  description,
  className,
  dependentOn,
  options,
  isLoading: isLoadingProp,
  ...props
}: Props<T>) {
  const [resolvedOptions, setResolvedOptions] = useState<Array<ComboboxOption>>(
    Array.isArray(options) ? options : [],
  );
  const [isLoadingLocal, setIsLoadingLocal] = useState<boolean>(false);
  const requestCounter = useRef(0);

  const context = useFormContext();
  const deps = Array.isArray(dependentOn)
    ? dependentOn
    : dependentOn
      ? [dependentOn]
      : [];
  const depValues = deps.map((d) => context.watch(d));

  const watchDependentValue = useMemo(
    () =>
      deps.length === 1 && !Array.isArray(dependentOn)
        ? depValues[0]
        : Object.fromEntries(deps.map((key, i) => [key, depValues[i]])),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    depValues,
  );

  const shouldResolve = useMemo(
    () => typeof options === "function" && deps.length > 0,
    [options, deps.length],
  );

  useEffect(() => {
    if (!shouldResolve) {
      if (Array.isArray(options)) setResolvedOptions(options);
      setIsLoadingLocal(Boolean(isLoadingProp));
      return;
    }

    const current = ++requestCounter.current;
    const controller = new AbortController();
    setIsLoadingLocal(true);
    (async () => {
      try {
        const maybe = (
          options as (
            dep: string | Record<string, string>,
            ctx?: { signal?: AbortSignal },
          ) => MaybePromise<Array<ComboboxOption>>
        )(watchDependentValue, controller);
        const next = await Promise.resolve(maybe);

        if (!controller.signal.aborted && requestCounter.current === current) {
          setResolvedOptions(next);

          // @ts-ignore
          context.setValue(name, props.value || "");
        }
      } catch (err) {
        if (!(err instanceof DOMException && err.name === "AbortError")) {
          console.error("Error loading combobox options:", err);
        }
      } finally {
        if (!controller.signal.aborted && requestCounter.current === current) {
          setIsLoadingLocal(false);
        }
      }
    })();

    return () => {
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...depValues, shouldResolve, options]);

  return (
    <FormField
      control={control}
      name={name}
      defaultValue={props.value as any}
      render={({ field, fieldState }) => {
        return (
          <FormFieldWrapper
            label={label}
            description={description}
            errorMessage={fieldState.error?.message}
          >
            <FormControl className="mt-3">
              <Combobox
                {...field}
                {...props}
                value={field.value ?? props.value ?? ""}
                options={resolvedOptions}
                isLoading={Boolean(isLoadingProp) || isLoadingLocal}
                className={cn(
                  className,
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
