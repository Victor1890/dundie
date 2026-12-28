import { cn } from "@/shared/utils";

/** Underlined text you can press. For actions beside the main one. */
export function TextButton({ className, ...props }: React.ComponentProps<"button">) {
	return (
		<button
			type="button"
			className={cn(
				"min-h-11 cursor-pointer text-ui text-ink underline decoration-taupe underline-offset-5 hover:decoration-ink focus-visible:outline-2 focus-visible:outline-offset-3 focus-visible:outline-ink",
				className,
			)}
			{...props}
		/>
	);
}
