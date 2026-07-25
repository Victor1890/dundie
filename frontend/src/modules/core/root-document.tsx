import { TanStackDevtools } from "@tanstack/react-devtools";
import { HeadContent, Scripts } from "@tanstack/react-router";
import { TanStackRouterDevtoolsPanel } from "@tanstack/react-router-devtools";
import TanStackQueryDevtools from "@/modules/core/integrations/tanstack-query/devtools";

export function RootDocument({ children }: { children: React.ReactNode }) {
	return (
		<html lang="en-US" className="min-h-full" suppressHydrationWarning>
			<head>
				<HeadContent />
			</head>
			<body className="antialiased bg-background max-w-none min-h-full h-screen flex flex-col" suppressHydrationWarning>
				{children}

				{import.meta.env.DEV && (
					<TanStackDevtools
						config={{
							position: "bottom-right",
						}}
						plugins={[
							{
								name: "Tanstack Router",
								render: <TanStackRouterDevtoolsPanel />,
							},
							TanStackQueryDevtools,
						]}
					/>
				)}
				<Scripts />
			</body>
		</html>
	);
}
