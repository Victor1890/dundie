import { useEffect, useState, useSyncExternalStore } from "react";
import { call } from "../engine";

/** Call status, mute and mic warning. */
export function useCallSnapshot() {
	return useSyncExternalStore(call.subscribe, call.getSnapshot, call.getSnapshot);
}

/** The time now, refreshed four times a second. Read from the clock, so a throttled tab catches up. */
function useNow(): number {
	const [now, setNow] = useState(Date.now);

	useEffect(() => {
		const id = setInterval(() => setNow(Date.now()), 250);
		return () => clearInterval(id);
	}, []);

	return now;
}

/** Whole seconds since `startedAt`, or 0 before there is one. */
export function useSecondsSince(startedAt: number | null): number {
	const now = useNow();

	return startedAt === null ? 0 : Math.max(0, Math.floor((now - startedAt) / 1000));
}

/** Whole seconds until `endsAt`, down to 0. */
export function useSecondsLeft(endsAt: number): number {
	const now = useNow();

	return Math.max(0, Math.ceil((endsAt - now) / 1000));
}
