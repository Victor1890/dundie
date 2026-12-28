import { cn } from "@/shared/utils";

const VARIANT = { apricot: "sphere-apricot", sage: "sphere-sage" } as const;

interface SphereProps {
	/** Apricot is Eimy, sage is the learner. */
	variant: keyof typeof VARIANT;
	className?: string;
}

/** Decorative: give the parent a text label when the sphere carries meaning. */
export function Sphere({ variant, className }: SphereProps) {
	return (
		<div aria-hidden="true" className={cn("relative rounded-full", VARIANT[variant], className)}>
			<span className="absolute inset-0 overflow-hidden rounded-full">
				<svg aria-hidden="true" className="size-full opacity-40 mix-blend-multiply">
					<rect width="100%" height="100%" filter="url(#grain)" />
				</svg>
			</span>
		</div>
	);
}
