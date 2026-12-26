import { CallScreen } from "../pages/call-screen";
import { resetFake } from "../support/scenario";
import { expect, test } from "../support/test";

test.beforeEach(resetFake);
test.afterEach(resetFake);

test("silence limit: muting past the limit warns the learner, then ends the call", async ({ page }) => {
	const call = new CallScreen(page);
	await call.open();
	await call.start();

	await call.muteButton.click();

	await expect(
		page.getByText(/^You are muted\. The call will end in \d+ seconds? unless you unmute and speak\.$/),
	).toBeVisible({
		timeout: 10_000,
	});
	await expect(
		page.getByText("The call ended because we did not hear you for a while. You can start a new call."),
	).toBeVisible({ timeout: 15_000 });
	await expect(call.startButton).toBeVisible();
});
