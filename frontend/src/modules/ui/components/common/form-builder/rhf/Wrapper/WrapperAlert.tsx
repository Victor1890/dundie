import {
  Alert,
  AlertDescription,
  AlertTitle,
} from "@/modules/ui/components/alert";
import { cn } from "@/modules/ui/utils";
import { CircleAlert } from "lucide-react";
import type { ElementType } from "react";
import type { AlertI } from "../../types";

type AlertType = NonNullable<AlertI["type"]>;

const ICON_BY_TYPE: Record<AlertType, ElementType> = {
  error: CircleAlert,
  warning: CircleAlert,
  info: CircleAlert,
  success: CircleAlert,
};

type WrapperAlertProps = AlertI & {
  className?: string;
};

export function WrapperAlert({
  title,
  description,
  type,
  className,
}: WrapperAlertProps) {
  const CurrentIcon = type ? ICON_BY_TYPE[type] : null;

  const hasTitle =
    typeof title === "string" ? title.trim().length > 0 : Boolean(title);
  const hasTextDescription =
    typeof description === "string" ? description.trim().length > 0 : false;
  const hasListDescription =
    Array.isArray(description) && description.length > 0;

  if (!hasTitle && !hasTextDescription && !hasListDescription) return null;

  const ariaLabel = hasTitle && typeof title === "string" ? title : undefined;

  return (
    <div className={cn("my-3", className)}>
      <Alert
        className="gap-3 border-none bg-cloud-base [&>svg]:size-8 [&>svg]:transition-none flex items-start justify-center flex-col p-6"
        aria-label={ariaLabel}
      >
        {(CurrentIcon || hasTitle) && (
          <div className="gap-3 flex items-center">
            {CurrentIcon && (
              <CurrentIcon className="stroke-bright-royal-blue size-8" />
            )}
            {hasTitle && (
              <AlertTitle className="text-ateneo-blue font-semibold text-[20px] leading-[140%] line-clamp-none">
                {title}
              </AlertTitle>
            )}
          </div>
        )}

        {(hasTextDescription || hasListDescription) && (
          <div className="gap-0.5 text-secondary-text">
            {hasTextDescription && (
              <AlertDescription className="text-dark-gray font-normal text-base leading-[150%]">
                {description}
              </AlertDescription>
            )}

            {hasListDescription && (
              <ul
                aria-label="Lista de descripción"
                className="list-disc pl-6 space-y-2 my-0 text-[15px] leading-[150%] font-normal font-inter"
              >
                {description.map((desc, index) => (
                  <li key={`${desc}-${index}`}>{desc}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </Alert>
    </div>
  );
}
