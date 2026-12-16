import { Header } from "@/shared/components/common/header";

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
