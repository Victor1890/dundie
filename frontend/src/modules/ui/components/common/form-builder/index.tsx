import { FieldRenderer } from "./render";
import type { IFormInputPropsI } from "./types";
import type { FieldValues } from "react-hook-form";
import { cn } from "@/modules/ui/utils";

export function FormFieldBuild<T extends FieldValues = FieldValues>({
  control,
  fields,
  className,
}: IFormInputPropsI<T> & { className?: string }) {
  return (
    <div className={cn(className, "flex flex-col space-x-4 w-full")}>
      <div className={"grid grid-cols-12 gap-4"}>
        {fields.map((field) => {
          const xs: number = field.xs || 12;
          const name = String(field.name as keyof T);

          return (
            <div
              data-sys-name={name}
              key={`field-${name}`}
              className={cn(
                xs === 1 && "col-span-12 md:col-span-1",
                xs === 2 && "col-span-12 md:col-span-2",
                xs === 3 && "col-span-12 md:col-span-3",
                xs === 4 && "col-span-12 md:col-span-4",
                xs === 5 && "col-span-12 md:col-span-5",
                xs === 6 && "col-span-12 md:col-span-6",
                xs === 7 && "col-span-12 md:col-span-7",
                xs === 8 && "col-span-12 md:col-span-8",
                xs === 9 && "col-span-12 md:col-span-9",
                xs === 10 && "col-span-12 md:col-span-10",
                xs === 11 && "col-span-12 md:col-span-11",
                xs === 12 && "col-span-12 md:col-span-12",
                field.hidden && "hidden",
                field.type === "file" &&
                  "has-[img]:mb-16 has-[div[aria-busy='true']]:mb-16",
                field.className,
              )}
            >
              <FieldRenderer<T> field={field} control={control} />
            </div>
          );
        })}
      </div>
    </div>
  );
}
