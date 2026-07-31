import { EyeIcon, EyeOffIcon } from "lucide-react";
import { useState } from "react";
import { Input } from "@/modules/ui/components/input";
import { cn } from "@/modules/ui/utils";

export function PasswordInput({
	className,
	...props
}: React.ComponentProps<"input">) {
	const [show, setShow] = useState(false);
	return (
		<div className="relative">
			<Input
				type={show ? "text" : "password"}
				className={cn("hide-password-toggle pr-10", className)}
				{...props}
			/>
			<button
				type="button"
				onClick={() => setShow((prev) => !prev)}
				className="absolute right-0 top-0 flex h-full items-center px-3 text-muted-foreground hover:text-foreground"
				tabIndex={-1}
			>
				{show ? (
					<EyeIcon className="size-4" />
				) : (
					<EyeOffIcon className="size-4" />
				)}
			</button>
			<style>{`
				.hide-password-toggle::-ms-reveal,
				.hide-password-toggle::-ms-clear {
					visibility: hidden;
					pointer-events: none;
					display: none;
				}
			`}</style>
		</div>
	);
}
