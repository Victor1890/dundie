import { backend } from "./support/control";
import { BACKEND_URL } from "./support/profiles";
import { expect, test } from "./support/test";

test("backend answers /health under the default profile", async () => {
	expect((await fetch(`${BACKEND_URL}/health`)).ok).toBe(true);
	expect(await backend.status()).toMatchObject({ running: true, time_limit: 900, silence_limit: 180 });
});

test("same profile twice does not restart; a new profile does", async () => {
	const first = await backend.use("default");
	const again = await backend.use("default");
	expect(again).toMatchObject({ pid: first.running && first.pid, restarted: false });
	const short = await backend.use("time-short");
	expect(short).toMatchObject({ restarted: true, time_limit: 8 });
	await backend.use("default");
});

test("kill leaves the backend down, use brings it back", async () => {
	expect(await backend.kill()).toEqual({ running: false });
	await expect(fetch(`${BACKEND_URL}/health`)).rejects.toThrow();
	await backend.use("default");
	expect((await fetch(`${BACKEND_URL}/health`)).ok).toBe(true);
});
