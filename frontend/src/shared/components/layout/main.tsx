import { Header } from "@/shared/components/common/header";

export function MainLayout({ children }: { children: React.ReactNode }) {
	return (
		<div className="mx-auto flex h-dvh max-w-300 flex-col border-line bg-cream min-[1200px]:border-x">
			<Header />
			<main className="relative min-h-0 flex-1 overflow-x-clip overflow-y-auto">{children}</main>
		</div>
	);
}
