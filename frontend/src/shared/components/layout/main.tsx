import { DefaultLayout } from "./default";

interface Props {
	children: React.ReactNode;
}

export function MainLayout({ children }: Readonly<Props>) {
	return (
		<DefaultLayout>
			<main className="relative min-h-0 flex-1 overflow-x-clip overflow-y-auto">{children}</main>
		</DefaultLayout>
	);
}
