import { cn } from "@/shared/utils";

export function Notice({ className, role = "status", ...props }: React.ComponentProps<"p">) {
	return (
		<p
			role={role}
			className={cn("m-0 w-full max-w-130 rounded-card border border-sand-deep bg-warm px-5 py-3.5 text-ui", className)}
			{...props}
		/>
	);
}
