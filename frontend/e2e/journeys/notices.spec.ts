import type { WebSocketRoute } from "@playwright/test";
import { CallScreen } from "../pages/call-screen";
import { expect, test } from "../support/test";

test("a notice floats over the call: nothing moves when it comes and goes", async ({ page }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	let server: WebSocketRoute | undefined;
	await page.routeWebSocket(/\/ws\/transcriptions/, (ws) => {
		server = ws;
		ws.onMessage(() => {}); // Take the mic audio and answer nothing.
	});
	const send = (message: object) => server?.send(JSON.stringify(message));

	const call = new CallScreen(page);
	await call.open();
	// Retry the click: the dev server may serve the button before React hydrates.
	await expect(async () => {
		await call.startButton.click({ timeout: 1000 });
		await expect.poll(() => server, { timeout: 2000 }).toBeDefined();
	}).toPass({ timeout: 20_000 });
	send({ type: "session_ready", session_id: "x", latency_ms: 1 });
	await expect(page.getByText("Say hello to start.")).toBeVisible();

	const spheres = page.getByRole("img", { name: "Eimy and you" });
	const place = async () => [await call.muteButton.boundingBox(), await spheres.boundingBox()];
	const notice = page.getByRole("timer");
	const before = await place();

	send({ type: "call_warning", reason: "silence", seconds_left: 30 });
	await expect(notice).toBeVisible();
	expect(await place()).toEqual(before);

	send({ type: "call_warning_cleared" });
	await expect(notice).toBeHidden();
	expect(await place()).toEqual(before);
});
