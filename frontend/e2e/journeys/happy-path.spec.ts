import { CallScreen } from "../pages/call-screen";
import { expect, test } from "../support/test";

const CONTROL = "http://127.0.0.1:4101";
const MIN_SOURCES = 5;
const SECONDS_PER_SOURCE = 0.08; // one 1920-sample frame at 24 kHz

test.beforeEach(() => fetch(`${CONTROL}/reset`, { method: "POST" }));

test("learner starts a call, speaks, and hears and reads Eimy's reply", async ({ page }) => {
	const call = new CallScreen(page);
	await call.open();

	await call.start();
	await expect(call.muteButton).toBeVisible();

	await expect(call.turn("Eimy")).toContainText("Hello I am Eimy", { timeout: 20_000 });
	await expect(call.speakingText).toBeVisible();

	await expect.poll(async () => (await call.audio()).count, { timeout: 10_000 }).toBeGreaterThanOrEqual(MIN_SOURCES);
	expect((await call.audio()).seconds).toBeGreaterThanOrEqual(MIN_SOURCES * SECONDS_PER_SOURCE);

	const stats = (await (await fetch(`${CONTROL}/stats`)).json()) as { audioFrames: number; maxRms: number };
	expect(stats.audioFrames).toBeGreaterThan(0);
	expect(stats.maxRms).toBeGreaterThan(0.02);

	await call.endButton.click();
	await expect(call.startButton).toBeVisible();
});
