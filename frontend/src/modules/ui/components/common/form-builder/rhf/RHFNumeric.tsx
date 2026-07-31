import type { KeyboardEvent } from 'react'
import type { FieldValues, UseControllerProps } from 'react-hook-form'
import { FormControl, FormDescription, FormField, FormItem, FormLabel, FormMessage } from '@/modules/ui/components/form'
import type { InputProps } from '@/modules/ui/components/input'
import { Input } from '@/modules/ui/components/input'
import { FormFieldWrapperProps } from './Wrapper'

type Props<T extends FieldValues> = UseControllerProps<T> & InputProps & FormFieldWrapperProps & {}

const validateNumber = (event: KeyboardEvent<HTMLInputElement>) => {
  if (!((event.key >= '0' && event.key <= '9') || event.key === 'Backspace' || event.key === 'Delete' || event.key === 'ArrowLeft' || event.key === 'ArrowRight' || event.key === 'Tab' || event.key === 'Enter')) {
    event.preventDefault()
  }
}

export function RHFNumeric<T extends FieldValues>({ name, control, label, description, ...props }: Props<T>) {
  return (
    <FormField
      control={control}
      name={name}
      render={({ field }) => (
        <FormItem className="w-full">
          {typeof label === 'string' ? <FormLabel className="text-base leading-7 md:leading-[18.75px] font-semibold text-heading">{label}</FormLabel> : label}
          <FormControl className="mt-3">
            <Input {...field} {...props} value={field.value ?? props.value ?? ''} type="number" onKeyDown={validateNumber} />
          </FormControl>
          <FormDescription>{description}</FormDescription>
          <FormMessage />
        </FormItem>
      )}
    />
  )
}
