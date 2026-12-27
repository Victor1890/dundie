import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";

import { cn } from "@/shared/utils";

const buttonVariants = cva(
	"inline-flex shrink-0 cursor-pointer items-center justify-center gap-2.5 whitespace-nowrap rounded-full transition hover:-translate-y-px focus-visible:outline-2 focus-visible:outline-offset-3 focus-visible:outline-ink disabled:pointer-events-none disabled:opacity-50 motion-reduce:transition-none [&_svg]:pointer-events-none [&_svg]:shrink-0",
	{
		variants: {
			variant: {
				dark: "border border-ink bg-ink text-white",
				light: "border border-line bg-white text-ink hover:bg-warm",
			},
			size: {
				nav: "h-11 px-[min(1.25rem,4vw)] text-ui",
				md: "h-12 px-6 text-base",
				lg: "h-14 px-[min(2rem,10vw)] text-lead",
			},
		},
		defaultVariants: {
			variant: "dark",
			size: "md",
		},
	},
);

type ButtonProps = React.ComponentProps<"button"> & VariantProps<typeof buttonVariants> & { asChild?: boolean };

function Button({ className, variant = "dark", size = "md", asChild = false, ...props }: ButtonProps) {
	const Comp = asChild ? Slot.Root : "button";

	return (
		<Comp
			data-slot="button"
			data-variant={variant}
			data-size={size}
			className={cn(buttonVariants({ variant, size, className }))}
			{...props}
		/>
	);
}

export { Button, type ButtonProps, buttonVariants };
