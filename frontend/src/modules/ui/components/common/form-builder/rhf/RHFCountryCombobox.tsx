import { Button } from '@/modules/ui/components/button'
import type { ComboboxOption } from '@/modules/ui/components/combobox'
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from '@/modules/ui/components/command'
import { CountryFlagIcon } from '@/modules/ui/components/country-flag'
import { Drawer, DrawerContent, DrawerTitle, DrawerTrigger } from '@/modules/ui/components/drawer'
import { FormControl, FormLabel } from '@/modules/ui/components/form'
import { Popover, PopoverContent, PopoverTrigger } from '@/modules/ui/components/popover'
import { useMediaQuery } from '@/modules/ui/hooks/use-media-query'
import { cn } from '@/modules/ui/utils'
import { normalizeString } from '@/modules/utils'
import { COUNTRIES } from '@/modules/utils/constants/countries'
import { Check, ChevronDown, LoaderCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import { memo, useCallback, useMemo, useState } from 'react'
import type { FieldValues, UseControllerProps } from 'react-hook-form'
import { useController } from 'react-hook-form'
import { FormFieldWrapper, FormFieldWrapperProps } from './Wrapper'

type Props<T extends FieldValues> = UseControllerProps<T> &
  FormFieldWrapperProps & {
    isLoading?: boolean
    options: Array<ComboboxOption>
    placeholder?: string
    noOptionsMessage?: string | (() => string)
    endContent?: ReactNode
    isReadOnly?: boolean
    isDisabled?: boolean
    onChange?: (value: string) => void
    className?: string
    dependentOn?: string
  }

export const RHFCountryCombobox = memo(function RHFCountryCombobox<T extends FieldValues>({ name, control, label, description, noOptionsMessage = 'No hay opciones', endContent, isReadOnly, className, options = COUNTRIES, onChange: onChangeCallback, ...props }: Props<T>) {
  if (!options.length) options = COUNTRIES

  const [open, setOpen] = useState(false)
  const { field, fieldState } = useController<T>({ name, control })
  const isDesktop = useMediaQuery('(min-width: 768px)')

  const value = useMemo(() => {
    return options.find((opt) => opt.value === field.value || opt.label === field.value)
  }, [field.value, options])

  const handleChange = useCallback(
    (selectedValue: string) => {
      const selectedOption = options.find((opt) => opt.value === selectedValue)
      if (selectedOption) {
        field.onChange(selectedOption.value)
        onChangeCallback?.(selectedOption.value)
      }
      setOpen(false)
    },
    [onChangeCallback, options, field],
  )

  if (!isDesktop) {
    return (
      <FormFieldWrapper label={typeof label === 'string' ? <FormLabel className={cn('text-base leading-7 md:leading-[18.75px] font-semibold text-heading', fieldState.error?.message && 'text-destructive')}>{label}</FormLabel> : label} description={description} errorMessage={fieldState.error?.message} {...props}>
        <Drawer open={open} onOpenChange={(isOpen) => (!isReadOnly || !props.isDisabled) && setOpen(isOpen)}>
          <DrawerTrigger asChild disabled={isReadOnly || props.isDisabled} className={cn('w-full', (isReadOnly || props.isDisabled) && 'pointer-events-none')}>
            <button type="button" className={cn('w-full flex items-center justify-between border-2 border-dividers rounded-[7px] p-3 max-h-10', fieldState.error?.message && 'border-destructive', className)}>
              <div className="w-full flex items-center justify-start">
                {value ? (
                  <div className="flex items-center grow w-full gap-4 overflow-hidden">
                    {value.value && (
                      <div className="inline-flex items-center justify-center w-5 h-5 shrink-0 overflow-hidden rounded-full">
                        <CountryFlagIcon countryCode={value.value.toLowerCase()} height={20} />
                      </div>
                    )}
                    <span className="overflow-hidden text-ellipsis whitespace-nowrap">{value.label}</span>
                  </div>
                ) : (
                  <span className="text-sm text-muted-foreground">{props.placeholder ?? 'Selecciona una opción'}</span>
                )}
              </div>
              {props.isLoading && <LoaderCircle className="size-5 animate-spin" />}
            </button>
          </DrawerTrigger>
          <DrawerContent>
            <DrawerTitle />
            <div className="mt-4 border-t">
              <List options={options} placeholder={props.placeholder} value={field.value} noOptionsMessage={noOptionsMessage} onChange={handleChange} />
            </div>
          </DrawerContent>
        </Drawer>
      </FormFieldWrapper>
    )
  }

  return (
    <FormFieldWrapper label={typeof label === 'string' ? <FormLabel className={cn('text-base leading-7 md:leading-[18.75px] font-semibold text-heading')}>{label}</FormLabel> : label} description={description} errorMessage={fieldState.error?.message} {...props}>
      <FormControl className="mt-3">
        <Popover open={open} onOpenChange={setOpen}>
          <PopoverTrigger asChild>
            <Button variant="outline" role="combobox" aria-expanded={open} aria-readonly={isReadOnly} disabled={props.isLoading || isReadOnly || props.isDisabled} className={cn('w-full border text-heading text-base py-2 px-3 justify-between cursor-pointer', fieldState.error?.message && 'border-destructive border-2', isReadOnly && 'bg-disabledButtons/5 pointer-events-none cursor-not-allowed', className)}>
              {value ? (
                <div className="flex items-center grow w-full gap-4 overflow-hidden">
                  {value.value && (
                    <div className="inline-flex items-center justify-center w-5 h-5 shrink-0 overflow-hidden rounded-full">
                      <CountryFlagIcon countryCode={value.value.toLowerCase()} height={20} />
                    </div>
                  )}
                  <span className="overflow-hidden text-ellipsis whitespace-nowrap text-left">{value.label}</span>
                </div>
              ) : (
                <span className="text-muted-foreground">{props.placeholder ?? 'Selecciona una opción'}</span>
              )}
              {props.isLoading ? <LoaderCircle className="ml-2 size-4 shrink-0 animate-spin" /> : <ChevronDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />}
            </Button>
          </PopoverTrigger>
          <PopoverContent className="w-[--radix-popover-trigger-width] max-h-[--radix-popover-content-available-height] p-0">
            <List options={options} placeholder={props.placeholder} value={field.value} noOptionsMessage={noOptionsMessage} onChange={handleChange} />
          </PopoverContent>
        </Popover>
      </FormControl>
    </FormFieldWrapper>
  )
})

const List = memo(function List({ placeholder, noOptionsMessage, options, value, onChange }: { options: Array<ComboboxOption>; placeholder?: string; noOptionsMessage?: string | (() => string); value: string; onChange: (value: string) => void }) {
  return (
    <Command>
      <CommandInput className="text-[14.5px]" placeholder={placeholder?.toString() ?? 'Selecciona una opción'} />
      <CommandList>
        <CommandEmpty>{typeof noOptionsMessage === 'function' ? noOptionsMessage() : noOptionsMessage}</CommandEmpty>
        <CommandGroup>
          {options.map((item, idx) => {
            const isSelected = value === item.value
            return (
              <CommandItem key={`${item.value}-${idx}`} value={item.value} keywords={[item.label, normalizeString(item.label), item.value]} className={cn('text-sm', isSelected && 'bg-accent text-accent-foreground')} onSelect={() => onChange(item.value)} aria-selected={isSelected || false}>
                <Check className={cn('mr-2 h-4 w-4', isSelected ? 'opacity-100 text-linksButtons' : 'opacity-0')} />
                <div className="flex items-center grow w-full gap-2 overflow-hidden">
                  {item.value && (
                    <div className="inline-flex items-center justify-center w-5 h-5 shrink-0 overflow-hidden rounded-full">
                      <CountryFlagIcon countryCode={item.value.toLowerCase()} height={20} />
                    </div>
                  )}
                  <span className="overflow-hidden text-ellipsis whitespace-nowrap">{item.label}</span>
                </div>
              </CommandItem>
            )
          })}
        </CommandGroup>
      </CommandList>
    </Command>
  )
})
