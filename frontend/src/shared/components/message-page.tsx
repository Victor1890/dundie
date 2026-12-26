import { Link } from "@tanstack/react-router";
import { Button } from "./common/button";
import { MainLayout } from "./layout/main";

interface MessagePageProps {
	title: string;
	help: string;
	children: React.ReactNode;
}

function MessagePage({ title, help, children }: MessagePageProps) {
	return (
		<MainLayout>
			<div className="flex min-h-full flex-col items-start justify-center gap-6 px-gutter py-8">
				<h1 className="m-0 text-heading leading-[1.05] font-normal tracking-heading">
					{title}
					<span className="block text-stone">{help}</span>
				</h1>
				{children}
			</div>
		</MainLayout>
	);
}

export function NotFoundPage() {
	return (
		<MessagePage title="Page not found." help="Check the address, or go back to Dundie.">
			<Button asChild size="lg">
				<Link to="/session">Go to Dundie</Link>
			</Button>
		</MessagePage>
	);
}

export function ErrorPage() {
	return (
		<MessagePage title="Something went wrong." help="Reload the page to try again.">
			<Button size="lg" onClick={() => window.location.reload()}>
				Reload page
			</Button>
		</MessagePage>
	);
}
