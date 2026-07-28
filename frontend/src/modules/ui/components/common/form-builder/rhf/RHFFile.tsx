import type { IFilepondDropzoneProps } from '@/modules/ui/components/file/interface'
import { UploadFile } from '@/modules/ui/components/file'
import { FormControl, FormField } from '@/modules/ui/components/form'
import { memo } from 'react'
import type { FieldValues, UseControllerProps } from 'react-hook-form'
import { useFormContext } from 'react-hook-form'
import { AlertI } from '../types'
import { FormFieldWrapper, FormFieldWrapperProps } from './Wrapper'

type Props<T extends FieldValues> = UseControllerProps<T> &
  IFilepondDropzoneProps &
  FormFieldWrapperProps & {
    accept?: Array<string>
    maxSize?: number
    alert?: AlertI
  }

export const RHFFile = memo(function RHFFile<T extends FieldValues>({ handleChange, handleOnClear, value, ...props }: Props<T>) {
  const { setError, clearErrors } = useFormContext()

  return (
    <FormField
      control={props.control}
      name={props.name}
      defaultValue={props.defaultValue}
      render={({ field, fieldState }) => {
        return (
          <FormFieldWrapper errorMessage={fieldState.error?.message} inputType="file" className="font-inter" {...props}>
            <FormControl className="mt-3">
              <UploadFile
                {...props}
                value={value || field.value || props.defaultValue || ''}
                handleChange={(files) => {
                  handleChange?.(files)
                  field.onChange(files)
                }}
                handleOnClear={handleOnClear}
                onValidationError={(message) => {
                  if (!message) {
                    clearErrors(props.name)
                    return
                  }
                  setError(props.name, { type: 'validate', message })
                }}
              />
            </FormControl>
          </FormFieldWrapper>
        )
      }}
    />
  )
})
