import { FormFieldWrapper, FormFieldWrapperProps } from '@/modules/ui/components/common/form-field-build/rhf/Wrapper'
import { FormControl, FormField } from '@/modules/ui/components/form'
import type { TextMaskProps } from '@/modules/ui/components/text-mask'
import { TextMask } from '@/modules/ui/components/text-mask'
import { cn } from '@/modules/ui/utils'
import type { FieldValues, UseControllerProps } from 'react-hook-form'

type Props<T extends FieldValues> = UseControllerProps<T> & TextMaskProps & FormFieldWrapperProps & {}

export function RHFOTP<T extends FieldValues>({ name, control, label, description, className, buttonAction, alert, ...props }: Props<T>) {
  return (
    <FormField
      control={control}
      name={name}
      render={({ field, fieldState }) => {
        return (
          <FormFieldWrapper label={label} description={description} errorMessage={fieldState.error?.message} errorIconClassName="size-4 fill-psInstitutionalRed" alert={alert} buttonAction={buttonAction}>
            <FormControl className="mt-3">
              <TextMask
                {...props}
                {...field}
                value={field.value ?? props.value ?? ''}
                autoComplete="one-time-code"
                inputMode="numeric"
                className={cn(className, fieldState.error?.message && 'border-destructive border-2')}
                onChange={(value) => {
                  props.onChange?.(value)
                  field.onChange(value)
                }}
              />
            </FormControl>
          </FormFieldWrapper>
        )
      }}
    />
  )
}
