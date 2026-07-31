import { forwardRef } from "react";
import { useIMask } from "react-imask";
import { Input } from "@/modules/ui/components/input";

export interface TextMaskProps extends Omit<
  React.ComponentProps<"input">,
  "onChange"
> {
  /**
   * The pattern of the mask
   * @default "0000-0000-0000-0000"
   **/
  pattern?: string;

  /**
   * The callback to be called when the value changes
   **/
  onChange?: (e: string) => void;
}

export const TextMask = forwardRef<HTMLInputElement, TextMaskProps>(
  ({ pattern = "0000-0000-0000-0000", onChange, ...props }, _ref) => {
    const { ref } = useIMask<HTMLInputElement>(
      {
        mask: pattern,
      },
      {
        onAccept: (value) => {
          onChange?.(value);
        },
      },
    );

    return <Input ref={ref} {...props} onChange={() => {}} />;
  },
);
