import { DefaultLayout } from "./default";

interface Props {
	children: React.ReactNode;
}

export function MainLayout({ children }: Readonly<Props>) {
	return (
		<DefaultLayout>
			<main className="flex-1 min-h-0 overflow-y-auto relative font-sans bg-background">{children}</main>
		</DefaultLayout>
	);
}
