import { Header } from "@/modules/ui/components/common/header";

interface DefaultLayoutProps {
	children: React.ReactNode;
}

export function DefaultLayout({ children }: Readonly<DefaultLayoutProps>) {
	return (
		<>
			<Header />
			{children}
		</>
	);
}
