import { MessageSquare, Sparkles } from "lucide-react";
import { useState } from "react";
import { Button, type ButtonProps } from "@/shared/components/button";
import { useCallStore } from "../store/call.store";
import { GrammarLabPanel } from "./GrammarLabPanel";
import { Transcript } from "./Transcript";

type Tab = "transcript" | "insights";

export function CallSidebar() {
	const [tab, setTab] = useState<Tab>("transcript");
	const turns = useCallStore((s) => s.turns);
	const liveText = useCallStore((s) => s.liveText);
	const insights = useCallStore((s) => s.insights);

	const shown = liveText ? [...turns, { id: "live", speaker: "emma" as const, text: liveText }] : turns;
	const tabProps = (id: Tab) =>
		({
			role: "tab",
			disabled: id === "insights",
			"aria-selected": tab === id,
			"aria-controls": `panel-${id}`,
			variant: tab === id ? ("secondary" as const) : ("ghost" as const),
			onClick: () => setTab(id),
			className: "flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold",
		}) satisfies ButtonProps;

	return (
		<div className="w-full lg:w-96 xl:w-105 shrink-0 bg-card flex flex-col h-[50vh] lg:h-full min-h-0">
			<div className="flex items-center justify-between border-b border-hairline p-4 shrink-0 bg-card">
				<div
					role="tablist"
					className="flex items-center gap-1 p-1 bg-card border border-hairline rounded-lg"
					onKeyDown={(e) => {
						if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
							e.preventDefault();
							setTab(tab === "transcript" ? "insights" : "transcript");
						}
					}}
				>
					<Button {...tabProps("transcript")}>
						<MessageSquare className="w-3.5 h-3.5 text-primary" />
						Transcript
					</Button>
					<Button {...tabProps("insights")}>
						<Sparkles className="w-3.5 h-3.5 text-muted-foreground" />
						Grammar Lab
					</Button>
				</div>

				<div className="text-xs text-muted-foreground font-mono flex items-center gap-1.5">
					<span aria-hidden="true" className="w-1.5 h-1.5 rounded-full bg-success animate-pulse" />
					SYNCED
				</div>
			</div>

			<div className="flex-1 overflow-hidden min-h-0 relative">
				{tab === "transcript" ? <Transcript turns={shown} /> : <GrammarLabPanel insights={insights} />}
			</div>
		</div>
	);
}
