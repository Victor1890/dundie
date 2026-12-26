/** Keeps the screen on, so a phone does not lock and cut the mic mid-call. Returns a function that lets it sleep. */
export function keepAwake(): () => void {
	let lock: WakeLockSentinel | undefined;
	let done = false;

	const request = async () => {
		if (document.visibilityState !== "visible") return;
		try {
			const next = await navigator.wakeLock?.request("screen");
			if (done) await next?.release();
			else lock = next;
		} catch {} // Not supported or refused, such as on low battery. The call works without it.
	};

	// The browser drops the lock whenever the page is hidden.
	document.addEventListener("visibilitychange", request);
	void request();

	return () => {
		done = true;
		document.removeEventListener("visibilitychange", request);
		lock?.release().catch(() => {});
	};
}
