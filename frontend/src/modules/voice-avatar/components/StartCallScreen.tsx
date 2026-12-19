import { Phone } from "lucide-react";
import { lazy, Suspense } from "react";
import { Button } from "@/shared/components/button";

const AuroraCanvas = lazy(() => import("./AuroraCanvas").then((m) => ({ default: m.AuroraCanvas })));
const SILENT = { current: 0 };

interface StartCallScreenProps {
	onStartCall: () => void;
	/** Why the last call ended, if it did not end by the user's hand. */
	notice?: string | null;
}

export function StartCallScreen({ onStartCall, notice }: StartCallScreenProps) {
	return (
		<div className="h-full bg-background flex flex-col items-center justify-center gap-8 p-6">
			{notice && (
				<p
					role="status"
					className="max-w-md rounded-md border border-hairline bg-card px-3 py-2 text-center text-xs text-foreground"
				>
					{notice}
				</p>
			)}
			<div className="flex flex-col items-center justify-center gap-10">
				<Suspense>
					<AuroraCanvas volumeRef={SILENT} className="w-44 h-44 md:w-56 md:h-56" label="Dundie avatar" />
				</Suspense>
				<div className="flex flex-col items-center gap-4">
					<h1 className="text-3xl font-normal tracking-tight text-foreground">Start a call</h1>
					<Button onClick={onStartCall} size="lg" className="w-full max-w-xs">
						<Phone className="size-5" />
						Start Call
					</Button>
				</div>
			</div>
		</div>
	);
}
