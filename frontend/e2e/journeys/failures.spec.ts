import { CallScreen } from "../pages/call-screen";
import { resetFake, setScenario } from "../support/scenario";
import { expect, test } from "../support/test";

const START_FAILED = "The call could not start. Try again in a moment.";
const MIC_BLOCKED = /^Dundie needs your microphone\./;
const BUSY = "Eimy is on another call. Try again in a moment.";
const DROPPED = "The call ended unexpectedly.";

test.beforeEach(resetFake);
test.afterEach(resetFake);

test("mic denied: the call does not start and the learner is told to allow it", async ({ browser }) => {
	const context = await browser.newContext({ permissions: [] });
	const call = new CallScreen(await context.newPage());
	await call.open();

	// Retry the click: the dev server may serve the button before React hydrates.
	await expect(async () => {
		await call.startButton.click({ timeout: 1000 });
		await expect(call.page.getByText(MIC_BLOCKED)).toBeVisible({ timeout: 2000 });
	}).toPass({ timeout: 20_000 });
	await expect(call.startButton).toBeVisible();
	await context.close();
});

test("backend busy: the learner is told Eimy is on another call", async ({ page }) => {
	await setScenario({ name: "busy" });
	const call = new CallScreen(page);
	await call.open();

	// Not `call.start()`: that waits for the call screen, which only a live call opens.
	await expect(async () => {
		await call.startButton.click({ timeout: 1000 });
		await expect(call.page.getByText(BUSY)).toBeVisible({ timeout: 2000 });
	}).toPass({ timeout: 20_000 });
	await expect(call.startButton).toBeVisible();
});

test("the call clock keeps running while muted, like the server limit", async ({ page }) => {
	const call = new CallScreen(page);
	await call.open();
	await call.start();
	await expect(call.turn("Eimy")).toContainText("Hello I am Eimy", { timeout: 20_000 });
	const clock = page.getByText(/^\d\d:\d\d$/);

	await page.clock.install();
	await page.clock.pauseAt((await page.evaluate(() => Date.now())) + 1000);
	await page.clock.runFor(3000);
	await expect(clock).not.toHaveText("00:00");

	await call.muteButton.click();
	await expect(page.getByRole("button", { name: "Unmute" })).toBeVisible();
	const atMute = await clock.textContent();
	await page.clock.runFor(5000);
	await expect(clock).not.toHaveText(atMute ?? "");
});

test("model server ERROR mid-call: the call ends with an unexpected-end notice", async ({ page }) => {
	await setScenario({ name: "error" });
	const call = new CallScreen(page);
	await call.open();

	await call.start();

	await expect(call.page.getByText(DROPPED)).toBeVisible({ timeout: 5000 });
	await expect(call.startButton).toBeVisible();
});

test("model server closes the socket mid-call: the call ends with an unexpected-end notice", async ({ page }) => {
	await setScenario({ name: "drop" });
	const call = new CallScreen(page);
	await call.open();

	await call.start();

	await expect(call.page.getByText(DROPPED)).toBeVisible({ timeout: 5000 });
	await expect(call.startButton).toBeVisible();
});

test("model server down at start: the start screen says it could not start, and a retry works", async ({ page }) => {
	await setScenario({ name: "down" });
	const call = new CallScreen(page);
	await call.open();

	// Retry the click: the dev server may serve the button before React hydrates.
	await expect(async () => {
		await call.startButton.click({ timeout: 1000 });
		await expect(page.getByRole("button", { name: "Connecting to Eimy" })).toBeVisible({ timeout: 2000 });
	}).toPass({ timeout: 20_000 });
	await expect(page.getByText(START_FAILED)).toBeVisible({ timeout: 10_000 });
	await expect(call.endButton).toBeHidden();

	await resetFake();
	await call.start();
	await expect(call.turn("Eimy")).toContainText("Hello I am Eimy", { timeout: 20_000 });
});
