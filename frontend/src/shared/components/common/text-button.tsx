import { cn } from "@/shared/utils";

/** Underlined text you can press. For actions beside the main one. */
export function TextButton({ className, ...props }: React.ComponentProps<"button">) {
	return (
		<button
			type="button"
			className={cn(
				"min-h-11 cursor-pointer text-ui font-medium text-ink underline decoration-1 underline-offset-6 hover:text-umber focus-visible:outline-2 focus-visible:outline-offset-3 focus-visible:outline-ink",
				className,
			)}
			{...props}
		/>
	);
}
