import { CallScreen } from "../pages/call-screen";
import { backend } from "../support/control";
import { resetFake } from "../support/scenario";
import { expect, test } from "../support/test";

const START_FAILED = "The call could not start. Try again in a moment.";

test.beforeEach(resetFake);
test.afterEach(async () => {
	await resetFake();
	// Respawn the backend so later tests find it on :4000 (use() starts it when down).
	await backend.use("default");
});

test("backend killed mid-call: the call reconnects, keeps the transcript and starts a new conversation", async ({
	page,
}) => {
	const call = new CallScreen(page);
	await call.open();
	await call.start();
	await expect(call.turn("Eimy")).toContainText("Hello I am Eimy", { timeout: 20_000 });
	const reconnecting = page.getByRole("region", { name: "Call" }).getByText("Reconnecting to Eimy…", { exact: true });

	await backend.kill();
	await expect(reconnecting).toBeVisible();
	await expect(call.turn("Eimy")).toHaveCount(1);

	await backend.use("default");
	await expect(reconnecting).toBeHidden({ timeout: 10_000 });
	await expect(call.endButton).toBeVisible();
	await expect(call.turn("Eimy")).toHaveCount(2, { timeout: 10_000 });
});

test("backend killed mid-call: the learner can hang up while it reconnects", async ({ page }) => {
	const call = new CallScreen(page);
	await call.open();
	await call.start();

	await backend.kill();
	await expect(page.getByText("You will start a new conversation.", { exact: true })).toBeVisible();
	await call.endButton.click();
	await expect(call.startButton).toBeVisible();
	let sockets = 0;
	page.on("websocket", () => sockets++);
	await page.waitForTimeout(3000); // a retry would open a new socket in this window
	expect(sockets).toBe(0);
});

test("backend down at start: the start screen says it could not start", async ({ page }) => {
	await backend.kill();
	const call = new CallScreen(page);
	await call.open();

	// Retry the click: the dev server may serve the button before React hydrates.
	await expect(async () => {
		await call.startButton.click({ timeout: 1000 });
		await expect(page.getByText(START_FAILED)).toBeVisible({ timeout: 2000 });
	}).toPass({ timeout: 20_000 });
	await expect(call.endButton).toBeHidden();
	await expect(call.startButton).toBeVisible();
});
