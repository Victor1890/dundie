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

	await call.start();

	await expect(call.page.getByText(BUSY)).toBeVisible({ timeout: 10_000 });
	await expect(call.startButton).toBeVisible();
});

test("mute pauses the call clock and unmute resumes it", async ({ page }) => {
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
	await expect(clock).toHaveAttribute("title", "Paused while muted");
	await page.waitForTimeout(250); // let React flush the effect that stops the interval
	await page.clock.runFor(1000);
	const frozen = await clock.textContent();
	await page.clock.runFor(5000);
	await expect(clock).toHaveText(frozen ?? "");

	await page.getByRole("button", { name: "Unmute" }).click();
	await page.clock.runFor(3000);
	await expect(clock).not.toHaveText(frozen ?? "");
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

test("model server down at start: the call does not start and the learner is told to try again", async ({ page }) => {
	await setScenario({ name: "down" });
	const call = new CallScreen(page);
	await call.open();

	await call.start();

	await expect(call.page.getByText(START_FAILED)).toBeVisible({ timeout: 10_000 });
	await expect(call.startButton).toBeVisible();
});
