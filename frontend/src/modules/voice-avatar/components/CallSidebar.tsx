import { useState } from "react";
import { useCallStore } from "../store/call.store";
import { GrammarLabPanel } from "./GrammarLabPanel";
import { SidePanel } from "./SidePanel";
import { Transcript } from "./Transcript";

type Tab = "transcript" | "insights";

const TAB =
	"inline-flex min-h-11 cursor-pointer items-center gap-1.5 rounded-full px-3 text-ui lg:px-5 text-muted transition-colors enabled:hover:text-ink aria-selected:bg-ink aria-selected:text-white enabled:aria-selected:hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink disabled:cursor-default motion-reduce:transition-none";

export function CallSidebar() {
	const [tab, setTab] = useState<Tab>("transcript");
	const turns = useCallStore((s) => s.turns);
	const liveText = useCallStore((s) => s.liveText);
	const insights = useCallStore((s) => s.insights);

	const tabProps = (id: Tab) => ({
		type: "button" as const,
		role: "tab",
		disabled: id === "insights",
		"aria-selected": tab === id,
		"aria-controls": `panel-${id}`,
		onClick: () => setTab(id),
		className: TAB,
	});

	return (
		<SidePanel
			label="Conversation"
			header={
				<div
					role="tablist"
					aria-label="Conversation"
					className="inline-flex flex-wrap rounded-[1.625rem] bg-sand p-1"
					onKeyDown={(e) => {
						if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
							e.preventDefault();
							setTab(tab === "transcript" ? "insights" : "transcript");
						}
					}}
				>
					<button {...tabProps("transcript")}>Transcript</button>
					<button {...tabProps("insights")}>
						Grammar Lab <span className="text-small">(soon)</span>
					</button>
				</div>
			}
		>
			{tab === "transcript" ? (
				<div role="tabpanel" id="panel-transcript" aria-label="Transcript">
					<Transcript turns={turns} liveText={liveText} />
				</div>
			) : (
				<GrammarLabPanel insights={insights} />
			)}
		</SidePanel>
	);
}
