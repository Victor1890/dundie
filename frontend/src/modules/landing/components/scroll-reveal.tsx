import { type ReactNode, useEffect, useRef, useState } from "react";
import { cn } from "@/modules/ui/utils";

interface ScrollRevealProps {
	children: ReactNode;
	className?: string;
	delay?: number;
}

export function ScrollReveal({ children, className, delay = 0 }: ScrollRevealProps) {
	const ref = useRef<HTMLDivElement>(null);
	const [visible, setVisible] = useState(false);

	useEffect(() => {
		const el = ref.current;
		if (!el) return;

		const observer = new IntersectionObserver(
			([entry]) => {
				if (entry.isIntersecting) {
					setVisible(true);
					observer.disconnect();
				}
			},
			{ threshold: 0.15 },
		);

		observer.observe(el);
		return () => observer.disconnect();
	}, []);

	return (
		<div
			ref={ref}
			className={cn(
				"transition-all duration-700 ease-out",
				visible ? "opacity-100 translate-y-0" : "opacity-0 translate-y-6",
				className,
			)}
			style={{ transitionDelay: `${delay}ms` }}
		>
			{children}
		</div>
	);
}
