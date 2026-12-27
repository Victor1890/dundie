import { useCallSnapshot } from "../hooks/useCall";
import { SOUND_PAUSED, statusAnnouncement } from "../libs/activity";
import { START_FAILED } from "../libs/call-errors";
import { useCallStore } from "../store/call.store";

/**
 * Tells screen readers what changed in a call. Always on the page: a live region that is added together
 * with its text is often not read. A call limit has its own alert, in `CallLimitNotice`.
 */
export function CallAnnouncer() {
	const { status, muted, micWarning, audioPaused } = useCallSnapshot();
	const failed = useCallStore((s) => s.ended === START_FAILED);
	const overload = useCallStore((s) => s.overload);
	const warning = useCallStore((s) => s.warning);

	return (
		<>
			<p role="status" className="sr-only">
				{failed
					? START_FAILED
					: status === "live" && audioPaused
						? `${SOUND_PAUSED.status}. ${SOUND_PAUSED.hint}`
						: statusAnnouncement(status, muted)}
			</p>
			<p role="status" className="sr-only">
				{warning ? null : (micWarning ?? overload)}
			</p>
		</>
	);
}
