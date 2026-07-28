import { memo, useEffect, useMemo, useRef, useState } from 'react'
import { useFormContext, type FieldValues, type UseControllerProps } from 'react-hook-form'
import { FormFieldWrapper, FormFieldWrapperProps } from '@/modules/ui/components/common/form-field-build/rhf/Wrapper'
import { FormControl, FormField } from '@/modules/ui/components/form'
import { cn } from '@/modules/ui/utils'
import { RadioGroup, RadioGroupItem } from '@/modules/ui/components/radio-group'
import { Label } from '@/modules/ui/components/label'
import { ComboboxOption } from '@/modules/ui/components/combobox'
import { Skeleton } from '@/modules/ui/components/skeleton'

type Props<T extends FieldValues> = UseControllerProps<T> &
  FormFieldWrapperProps & {
    isLoading?: boolean
    dependentOn?: string | string[]
    options: Array<ComboboxOption> | ((dependentValue: string | Record<string, string>, ctx: { signal: AbortSignal }) => MaybePromise<Array<ComboboxOption>>)
    value?: string
    onChange?: (value: string) => void
  }

export const RHFRadioGroup = memo(function RHFRadioGroup<T extends FieldValues>({ name, control, label, description, descriptionPosition = 'bottom', options, dependentOn, isLoading: isLoadingProp, ...props }: Props<T>) {
  const requestCounter = useRef(0)
  const [resolvedOptions, setResolvedOptions] = useState<Array<ComboboxOption>>(Array.isArray(options) ? options : [])
  const [isLoadingLocal, setIsLoadingLocal] = useState<boolean>(false)
  const context = useFormContext()
  const deps = Array.isArray(dependentOn) ? dependentOn : dependentOn ? [dependentOn] : []
  const depValues = deps.map(d => context.watch(d))

  const watchDependentValue = useMemo(
    () => deps.length === 1 && !Array.isArray(dependentOn) ? depValues[0] : Object.fromEntries(deps.map((key, i) => [key, depValues[i]])),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    depValues
  )

  const shouldResolve = useMemo(() => typeof options === 'function' && deps.length > 0, [options, deps.length])

  useEffect(() => {
    if (!shouldResolve) {
      if (Array.isArray(options)) setResolvedOptions(options)
      setIsLoadingLocal(Boolean(isLoadingProp))
      return
    }

    const current = ++requestCounter.current
    const controller = new AbortController()
    setIsLoadingLocal(true)
    ;(async () => {
      try {
        const maybe = (options as (dep: string | Record<string, string>, ctx?: { signal?: AbortSignal }) => MaybePromise<Array<ComboboxOption>>)(watchDependentValue, controller)
        const next = await Promise.resolve(maybe)

        if (!controller.signal.aborted && requestCounter.current === current) {
          setResolvedOptions(next)

          // @ts-ignore
          context.setValue(name, props.value || '')
        }
      } catch (err) {
        if (!(err instanceof DOMException && err.name === 'AbortError')) {
          console.error('Error loading radio group options:', err)
        }
      } finally {
        if (!controller.signal.aborted && requestCounter.current === current) {
          setIsLoadingLocal(false)
        }
      }
    })()

    return () => {
      controller.abort()
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...depValues, options, shouldResolve])

  return (
    <FormField
      control={control}
      name={name}
      defaultValue={props.defaultValue}
      render={({ field, fieldState }) => {
        return (
          <FormFieldWrapper label={label} description={description} descriptionPosition={descriptionPosition} errorMessage={fieldState.error?.message} alert={props.alert} className="font-inter">
            <FormControl className="mt-3">
              <RadioGroup
                value={field.value ?? props.value ?? props.defaultValue ?? ''}
                onValueChange={(item) => {
                  field.onChange(item)
                  props.onChange?.(item)
                }}
                className={cn('w-full')}
              >
                {isLoadingLocal && Array.from({ length: 2 }).map((_, i) => <Skeleton key={`RHFRadioGroup-${i}-${name}`} className="w-full h-4" />)}
                {!isLoadingLocal &&
                  resolvedOptions.map((option) => (
                    <div key={option.value} className={cn('flex items-center justify-start space-x-2 rtl:space-x-reverse cursor-pointer')}>
                      <RadioGroupItem className="size-5" value={option.value} id={`id-${name}-${option.value}`} aria-label={option.label} />
                      <div className="flex flex-col items-start justify-center">
                        <Label className="font-medium text-[18px] leading-[100%] cursor-pointer" htmlFor={`id-${name}-${option.value}`}>
                          {option.label}
                        </Label>
                        {'description' in option && option.description && (
                          <label htmlFor={`id-${name}-${option.value}`} className={cn('text-sm text-secondary-text cursor-pointer')}>
                            {option.description}
                          </label>
                        )}
                      </div>
                    </div>
                  ))}
              </RadioGroup>
            </FormControl>
          </FormFieldWrapper>
        )
      }}
    />
  )
})
