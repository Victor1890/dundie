import { Timer } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useSecondsLeft } from "../hooks/useCall";
import { type CallLimitReason, warningText } from "../libs/call-limits";
import { Notice } from "./Notice";

/** Screen readers hear the warning at the start and once more this close to the end, not every second. */
const LAST_CALL_S = 10;

interface CallLimitNoticeProps {
	reason: CallLimitReason;
	endsAt: number;
	muted: boolean;
}

/** The call is about to end. Counts down. */
export function CallLimitNotice({ reason, endsAt, muted }: CallLimitNoticeProps) {
	const seconds = useSecondsLeft(endsAt);
	const [atStart] = useState(seconds);
	const announced = seconds > LAST_CALL_S ? atStart : Math.min(atStart, LAST_CALL_S);

	// With large text on a small screen the notice scrolls with the page. Show it once when it arrives.
	const noticeRef = useRef<HTMLParagraphElement>(null);
	useEffect(() => {
		noticeRef.current?.scrollIntoView({ block: "nearest" });
	}, []);

	return (
		<>
			<Notice
				ref={noticeRef}
				role="timer"
				className="flex items-start gap-3 border-accent-soft bg-accent-wash shadow-card tabular-nums"
			>
				<Timer aria-hidden="true" className="mt-0.5 size-4.5 shrink-0 text-accent-deep" />
				<span>{warningText(reason, seconds, muted)}</span>
			</Notice>
			<p role="alert" className="sr-only">
				Warning: {warningText(reason, announced, muted)}
			</p>
		</>
	);
}
