import { Header } from "@/shared/components/common/header";

interface DefaultLayoutProps {
	children: React.ReactNode;
}

export function DefaultLayout({ children }: Readonly<DefaultLayoutProps>) {
	return (
		<div className="mx-auto flex h-dvh max-w-300 flex-col border-line bg-cream min-[1200px]:border-x">
			<Header />
			{children}
		</div>
	);
}
