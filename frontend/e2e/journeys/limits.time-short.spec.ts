import { CallScreen } from "../pages/call-screen";
import { resetFake } from "../support/scenario";
import { expect, test } from "../support/test";

test.beforeEach(resetFake);
test.afterEach(resetFake);

test("time limit: the learner is warned, then the call ends with the time-limit notice", async ({ page }) => {
	const call = new CallScreen(page);
	await call.open();

	await call.start();

	// warn_s is fixed at 60 s, so with an 8 s limit the warning shows at call start.
	await expect(page.getByText(/^The call will end in \d+ seconds because it reached its time limit\.$/)).toBeVisible({
		timeout: 5000,
	});
	await expect(
		page.getByText("The call ended because the call reached its time limit. You can start a new call."),
	).toBeVisible({ timeout: 15_000 });
	await expect(call.startButton).toBeVisible();
});
