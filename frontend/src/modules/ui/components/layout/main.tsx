import { DefaultLayout } from "./default";

interface Props {
	children: React.ReactNode;
}

export function MainLayout({ children }: Readonly<Props>) {
	return (
		<DefaultLayout>
			<main className="font-inter h-full overflow-y-auto min-h-0 relative bg-background">
				{children}
			</main>
		</DefaultLayout>
	);
}
