import type { WebSocketRoute } from "@playwright/test";
import { CallScreen } from "../pages/call-screen";
import { expect, test } from "../support/test";

/** The tests run with the mic allowed. This makes the page believe the browser still has to ask. */
function mustAsk() {
	navigator.permissions.query = async () => ({ state: "prompt" }) as PermissionStatus;
}

test("with the mic already allowed, the start screen never says it waits for the mic", async ({ page }) => {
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

test("connecting stays on the start screen until the model answers, and Cancel goes back", async ({ page }) => {
	const servers: WebSocketRoute[] = [];
	await page.routeWebSocket(/\/ws\/transcriptions/, (ws) => {
		servers.push(ws);
		ws.onMessage(() => {}); // A model that is still loading.
	});
	const call = new CallScreen(page);
	await call.open();
	const connecting = page.getByRole("button", { name: "Connecting to Eimy" });
	const connect = () =>
		// Retry the click: the dev server may serve the button before React hydrates.
		expect(async () => {
			await call.startButton.click({ timeout: 1000 });
			await expect(connecting).toBeVisible({ timeout: 2000 });
		}).toPass({ timeout: 20_000 });

	await connect();
	await expect(connecting).toHaveAttribute("aria-disabled", "true");
	await expect(page.getByText("This takes a few seconds.")).toBeVisible();
	await expect(call.endButton).toBeHidden();
	await page.getByRole("button", { name: "Cancel" }).click();
	await expect(call.startButton).toBeFocused();

	servers.length = 0;
	await connect();
	await expect.poll(() => servers.length).toBe(1);
	servers[0].send(JSON.stringify({ type: "session_ready", session_id: "x", latency_ms: 1 }));
	await expect(call.endButton).toBeVisible();
	await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
});

test("Another idea shows the next thing to say", async ({ page }) => {
	await new CallScreen(page).open();
	await expect(page.getByText("Hi Eimy, I’m a little nervous.")).toBeVisible();
	await expect(async () => {
		await page.getByRole("button", { name: "Another idea" }).click({ timeout: 1000 });
		await expect(page.getByText("Hi Eimy, today was a long day.")).toBeVisible({ timeout: 1000 });
	}).toPass({ timeout: 20_000 });
});

for (const answer of ["Cancel", "blocked"] as const) {
	test(`a second call that stops at the mic keeps the last transcript: ${answer}`, async ({ page }) => {
		await page.addInitScript(mustAsk);
		const call = new CallScreen(page);
		await call.open();
		await call.start();
		await expect(call.turn("Eimy")).toContainText("Hello I am Eimy", { timeout: 20_000 });
		await call.endButton.click();
		await expect(page.getByText("The call lasted")).toBeVisible();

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
		await expect(page.getByText("The call lasted")).toBeVisible();
		await expect(call.turn("Eimy")).toContainText("Hello I am Eimy");
		await expect(page.getByText(/^Dundie needs your microphone/)).toBeVisible({ visible: answer === "blocked" });
	});
}
