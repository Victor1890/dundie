import { memo } from 'react'
import type { FieldValues, UseControllerProps } from 'react-hook-form'
import { FormFieldWrapper, FormFieldWrapperProps } from '@/modules/ui/components/common/form-field-build/rhf/Wrapper'
import { FormControl, FormField } from '@/modules/ui/components/form'
import { cn } from '@/modules/ui/utils'
import { Rating, IRatingProps } from '@/modules/ui/components/rating'

type Props<T extends FieldValues> = UseControllerProps<T> &
  Omit<IRatingProps, 'rating'> &
  FormFieldWrapperProps & {
    value: number
  }

export const RHFStartRating = memo(function RHFStartRating<T extends FieldValues>({ name, control, label, description, descriptionPosition = 'bottom', className, ...props }: Props<T>) {
  return (
    <FormField
      control={control}
      name={name}
      defaultValue={props.defaultValue}
      render={({ field, fieldState }) => {
        return (
          <FormFieldWrapper label={label} description={description} descriptionPosition={descriptionPosition} errorMessage={fieldState.error?.message} alert={props.alert} className="font-inter">
            <FormControl className="mt-3">
              <Rating
                {...field}
                {...props}
                rating={field.value ?? props.value ?? props.defaultValue ?? 0}
                className={cn(className, 'disabled:opacity-100')}
                onRatingChange={(event) => {
                  props.onRatingChange?.(event)
                  field.onChange(event)
                }}
              />
            </FormControl>
          </FormFieldWrapper>
        )
      }}
    />
  )
})
