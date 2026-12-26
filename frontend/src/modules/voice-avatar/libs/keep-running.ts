/** A short stop fixes itself. Only a longer one is worth telling the learner about. */
const GRACE_MS = 500;

/**
 * Restarts an audio context that the system paused: a phone call, Siri, another app. Some phones only allow
 * it after a tap, so it also tries on the next tap or key press. Returns a function that stops watching.
 */
export function keepRunning(context: AudioContext, onPaused: (paused: boolean) => void): () => void {
	let timer: ReturnType<typeof setTimeout> | undefined;
	let paused = false;

	const report = (next: boolean) => {
		if (next === paused) return;
		paused = next;
		onPaused(next);
	};
	const check = () => {
		if (context.state === "running") {
			clearTimeout(timer);
			timer = undefined;
			report(false);
		} else if (context.state !== "closed") {
			context.resume().catch(() => {}); // Not allowed yet: the next tap tries again.
			timer ??= setTimeout(() => report(true), GRACE_MS);
		}
	};

	const watching = new AbortController();
	const { signal } = watching;
	context.addEventListener("statechange", check, { signal });
	for (const type of ["visibilitychange", "pointerup", "keydown"]) {
		document.addEventListener(type, check, { signal, capture: true });
	}
	check();

	return () => {
		watching.abort();
		clearTimeout(timer);
	};
}
