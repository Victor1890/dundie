import { Check, ChevronDown, LoaderCircle } from "lucide-react";
import { Button } from "@/modules/ui/components/button";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/modules/ui/components/command";
import {
  Drawer,
  DrawerContent,
  DrawerTrigger,
} from "@/modules/ui/components/drawer";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/modules/ui/components/popover";
import { useMediaQuery } from "@/modules/ui/hooks/use-media-query";
import { cn } from "@/modules/ui/utils";
import { useEffect, useState } from "react";

export interface ComboboxOption {
  value: string;
  label: string;
  [key: string]: any;
}

export interface ComboboxProps {
  options: Array<ComboboxOption>;
  placeholder?: string;
  defaultValue?: string;
  onChange: (_value: string) => void;
  isDisabled?: boolean;
  isReadOnly?: boolean;
  noOptionsMessage?: string | (() => string);
  className?: string;
  isLoading?: boolean;
  value?: string;
}

export function Combobox({
  options,
  onChange,
  placeholder,
  defaultValue = "",
  ...props
}: ComboboxProps) {
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState((defaultValue || props.value) ?? "");

  useEffect(() => {
    setValue(props.value ?? "");
  }, [props.value]);

  const isDesktop = useMediaQuery("(min-width: 768px)");
  const isDisabledBtn = props.isLoading || props.isDisabled || props.isReadOnly;

  const handleChange = (currentValue: string) => {
    const newValue = currentValue === value ? "" : currentValue;
    setValue(newValue);
    onChange(newValue);
    setOpen(false);
  };

  if (isDesktop) {
    return (
      <Popover
        open={open}
        onOpenChange={(isOpen) => !isDisabledBtn && setOpen(isOpen)}
      >
        <PopoverTrigger asChild disabled={isDisabledBtn}>
          <Button
            variant="outline"
            role="combobox"
            aria-expanded={open}
            className={cn(
              "w-full border text-heading text-base py-2 px-3 justify-between cursor-pointer",
              props.className,
            )}
            aria-readonly={props.isReadOnly}
            disabled={props.isDisabled}
          >
            {value ? (
              <span className="truncate w-4/5 text-left">
                {options.find((item) => item.value === value)?.label}
              </span>
            ) : (
              (placeholder ?? "Selecciona una opción")
            )}
            {props.isLoading ? (
              <LoaderCircle className="size-5 animate-spin" />
            ) : (
              <ChevronDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
            )}
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-[--radix-popover-trigger-width] max-h-[--radix-popover-content-available-height] p-0">
          <List
            options={options}
            placeholder={placeholder}
            value={value}
            onChange={handleChange}
            noOptionsMessage={props.noOptionsMessage}
          />
        </PopoverContent>
      </Popover>
    );
  }

  return (
    <Drawer
      open={open}
      onOpenChange={(isOpen) => !isDisabledBtn && setOpen(isOpen)}
    >
      <DrawerTrigger asChild disabled={isDisabledBtn}>
        <div
          className={cn(
            "flex items-center justify-between border-2 border-dividers rounded-[7px] p-3 cursor-pointer",
            props.className,
          )}
        >
          {value ? (
            <span className="w-4/5 text-left">
              {options.find((item) => item.value === value)?.label}
            </span>
          ) : (
            (placeholder ?? "Selecciona una opción")
          )}
          {props.isLoading && <LoaderCircle className="size-5 animate-spin" />}
        </div>
      </DrawerTrigger>
      <DrawerContent>
        <div className="mt-4 border-t">
          <List
            options={options}
            placeholder={placeholder}
            value={value}
            onChange={handleChange}
          />
        </div>
      </DrawerContent>
    </Drawer>
  );
}

const List = ({
  options,
  placeholder,
  value,
  onChange: handleChange,
  ...props
}: Omit<ComboboxProps, "defaultValue"> & {
  value: string;
  noOptionsMessage?: string | (() => string);
}) => (
  <Command>
    <CommandInput
      className="text-[14.5px]"
      placeholder={placeholder ?? "Selecciona una opción"}
    />
    <CommandList>
      <CommandEmpty>
        {typeof props.noOptionsMessage === "function"
          ? props.noOptionsMessage()
          : (props.noOptionsMessage ?? "No hay resultados")}
      </CommandEmpty>
      <CommandGroup>
        {options.map((item, index) => {
          const isSelected = value === item.value;

          return (
            <CommandItem
              key={`${item.label}-${index}`}
              value={item.label}
              className="text-sm"
              onSelect={() => handleChange(item.value)}
              aria-selected={isSelected}
            >
              <Check
                className={cn(
                  "mr-2 h-4 w-4",
                  isSelected ? "opacity-100 text-linksButtons" : "opacity-0",
                )}
              />
              {item.label}
            </CommandItem>
          );
        })}
      </CommandGroup>
    </CommandList>
  </Command>
);
