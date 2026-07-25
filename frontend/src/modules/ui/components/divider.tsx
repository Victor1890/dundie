import { cn } from "@/modules/ui/utils";

interface DividerProps extends React.ComponentProps<"hr"> {
	orientation?: "horizontal" | "vertical";
}

export function Divider({
	className,
	orientation = "horizontal",
	...props
}: DividerProps) {
	return (
		<hr
			{...props}
			aria-label="Divider"
			className={cn(
				"shrink-0 border-none bg-hairline",
				orientation === "horizontal" ? "w-full h-px" : "h-full w-px",
				className,
			)}
		/>
	);
}
