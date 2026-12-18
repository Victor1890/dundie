import { useEffect, useState, useSyncExternalStore } from "react";
import { call } from "../engine";

/** Call status, mute and mic warning. */
export function useCallSnapshot() {
	return useSyncExternalStore(call.subscribe, call.getSnapshot, call.getSnapshot);
}

/** Whole seconds since `startedAt`. Only the component that shows it re-renders each second. */
export function useElapsedSeconds(startedAt: number | null): number {
	const [now, setNow] = useState(() => Date.now());
	useEffect(() => {
		if (startedAt === null) return;
		setNow(Date.now());
		const id = setInterval(() => setNow(Date.now()), 1000);
		return () => clearInterval(id);
	}, [startedAt]);
	return startedAt === null ? 0 : Math.max(0, Math.floor((now - startedAt) / 1000));
}
