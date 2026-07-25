import { cn } from "@/modules/ui/utils";

interface AuthCardProps {
	title: string;
	description: string;
	children: React.ReactNode;
	footer: React.ReactNode;
	className?: string;
}

export function AuthCard({ title, description, children, footer, className }: AuthCardProps) {
	return (
		<div className="flex min-h-screen items-center justify-center bg-background p-4">
			<div className={cn("w-full max-w-sm bg-card border border-hairline rounded-lg p-8 space-y-6", className)}>
				<div className="text-center space-y-2">
					<h1 className="text-4xl font-normal tracking-tight text-foreground">{title}</h1>
					<p className="text-body">{description}</p>
				</div>

				{children}

				{footer}
			</div>
		</div>
	);
}
