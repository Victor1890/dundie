import { CallScreen } from "../pages/call-screen";
import { expect, test } from "../support/test";

/** The tests run with the mic allowed. This makes the page believe the browser still has to ask. */
function mustAsk() {
	navigator.permissions.query = async () => ({ state: "prompt" }) as PermissionStatus;
}

test("with the mic already allowed, the call screen opens without a waiting screen before it", async ({ page }) => {
	const call = new CallScreen(page);
	await call.open();
	await page.evaluate(() => {
		const open = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
		navigator.mediaDevices.getUserMedia = async (constraints) => {
			await new Promise((resolve) => setTimeout(resolve, 500)); // A real mic takes a moment.
			return open(constraints);
		};
		new MutationObserver(() => {
			if (document.body.textContent?.includes("Waiting for microphone")) document.title = "flashed";
		}).observe(document.body, { subtree: true, childList: true, characterData: true });
	});

	await call.start();
	await expect(call.turn("Eimy")).toContainText("Hello I am Eimy", { timeout: 20_000 });
	await expect(page).not.toHaveTitle("flashed");
});

test("waiting for the mic stays on the start screen, and Cancel goes back", async ({ page }) => {
	await page.addInitScript(mustAsk);
	// A permission prompt that nobody answers.
	await page.addInitScript(() => {
		navigator.mediaDevices.getUserMedia = () => new Promise(() => {});
	});
	const call = new CallScreen(page);
	await call.open();

	const waiting = page.getByRole("button", { name: "Waiting for microphone" });
	// Retry the click: the dev server may serve the button before React hydrates.
	await expect(async () => {
		await call.startButton.click({ timeout: 1000 });
		await expect(waiting).toBeVisible({ timeout: 2000 });
	}).toPass({ timeout: 20_000 });
	await expect(waiting).toHaveAttribute("aria-disabled", "true");
	await expect(call.endButton).toBeHidden();

	await page.getByRole("button", { name: "Cancel" }).click();
	await expect(call.startButton).toBeFocused();
	await expect(page.getByRole("button", { name: "Cancel" })).toBeHidden();
});

test("the example conversations switch and play turn by turn", async ({ page }) => {
	await new CallScreen(page).open();
	const play = page.getByRole("button", { name: "Play example" });

	await expect(async () => {
		await page.getByRole("tab", { name: "Interrupt her" }).click({ timeout: 1000 });
		await expect(page.getByText("You let it sim")).toBeVisible({ timeout: 1000 });
	}).toPass({ timeout: 20_000 });

	await play.click();
	const answer = page.getByText("To cook slowly, just below boiling.");
	await expect(answer).toHaveCSS("opacity", "0");
	await expect(page.getByRole("button", { name: "Stop" })).toBeVisible();
	await expect(answer).toHaveCSS("opacity", "1", { timeout: 7000 });
	await expect(play).toBeVisible({ timeout: 5000 });
});

for (const answer of ["Cancel", "blocked"] as const) {
	test(`a second call that stops at the mic keeps the last transcript: ${answer}`, async ({ page }) => {
		await page.addInitScript(mustAsk);
		const call = new CallScreen(page);
		await call.open();
		await call.start();
		await expect(call.turn("Eimy")).toContainText("Hello I am Eimy", { timeout: 20_000 });
		await call.endButton.click();
		await expect(page.getByText("You talked for")).toBeVisible();

		await page.evaluate(() => {
			navigator.mediaDevices.getUserMedia = () =>
				new Promise((_, reject) => {
					window.addEventListener("block-mic", () => reject(new DOMException("", "NotAllowedError")));
				});
		});
		await call.startButton.click();
		const heading = page.getByRole("heading", { level: 1 });
		await expect(heading).toBeFocused();
		await expect(heading).toHaveAccessibleName(/choose Allow/);

		if (answer === "Cancel") await page.getByRole("button", { name: "Cancel" }).click();
		else await page.evaluate(() => window.dispatchEvent(new Event("block-mic")));
		await expect(page.getByText("You talked for")).toBeVisible();
		await expect(call.turn("Eimy")).toContainText("Hello I am Eimy");
		await expect(page.getByText(/^Dundie needs your microphone/)).toBeVisible({ visible: answer === "blocked" });
	});
}
