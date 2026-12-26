import { useEffect, useState, useSyncExternalStore } from "react";
import { call } from "../engine";

/** Call status, mute and mic warning. */
export function useCallSnapshot() {
	return useSyncExternalStore(call.subscribe, call.getSnapshot, call.getSnapshot);
}

/** Whole seconds of call time since `startedAt`. The clock stops while `paused`. */
export function useActiveSeconds(startedAt: number | null, paused: boolean): number {
	const [ms, setMs] = useState(0);

	useEffect(() => setMs(0), [startedAt]);

	useEffect(() => {
		if (!startedAt || paused) return;
		let last = Date.now();
		const add = () => {
			const now = Date.now();
			const delta = now - last;
			last = now;
			setMs((total) => total + delta);
		};
		const id = setInterval(add, 1000);
		return () => {
			clearInterval(id);
			add();
		};
	}, [startedAt, paused]);

	return Math.floor(ms / 1000);
}

/** Whole seconds until `endsAt`, down to 0. Read from the clock, so a throttled tab catches up. */
export function useSecondsLeft(endsAt: number): number {
	const [now, setNow] = useState(Date.now);

	useEffect(() => {
		const id = setInterval(() => setNow(Date.now()), 250);
		return () => clearInterval(id);
	}, []);

	return Math.max(0, Math.ceil((endsAt - now) / 1000));
}
