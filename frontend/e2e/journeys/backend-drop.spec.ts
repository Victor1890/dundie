import { CallScreen } from "../pages/call-screen";
import { backend } from "../support/control";
import { resetFake } from "../support/scenario";
import { expect, test } from "../support/test";

const START_FAILED = "The call could not start. Try again in a moment.";
const DROPPED = "The call ended unexpectedly.";

test.beforeEach(resetFake);
test.afterEach(async () => {
	await resetFake();
	// Respawn the backend so later tests find it on :4000 (use() starts it when down).
	await backend.use("default");
});

test("backend killed mid-call: the call ends with an unexpected-end notice and never reconnects", async ({ page }) => {
	let sockets = 0;
	page.on("websocket", () => sockets++);
	const call = new CallScreen(page);
	await call.open();
	await call.start();
	await expect(call.turn("Eimy")).toContainText("Hello I am Eimy", { timeout: 20_000 });
	const opened = sockets;

	await backend.kill();

	await expect(page.getByText(DROPPED)).toBeVisible({ timeout: 5000 });
	await expect(call.startButton).toBeVisible();
	await page.waitForTimeout(3000); // a reconnect would open a new socket in this window
	expect(sockets).toBe(opened);
});

test("backend down at start: the call screen stays and says it could not start", async ({ page }) => {
	await backend.kill();
	const call = new CallScreen(page);
	await call.open();

	// Retry the click: the dev server may serve the button before React hydrates.
	await expect(async () => {
		await call.startButton.click({ timeout: 1000 });
		await expect(page.getByText(START_FAILED).last()).toBeVisible({ timeout: 2000 });
	}).toPass({ timeout: 20_000 });
	await expect(call.endButton).toBeVisible();
	await expect(call.muteButton).toBeHidden();
	await call.endButton.click();
	await expect(call.startButton).toBeVisible();
});
