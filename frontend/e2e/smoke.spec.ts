import { expect, test } from "@playwright/test";

test("/session shows the Start Call button", async ({ page }) => {
	await page.goto("/session");
	await expect(page.getByRole("button", { name: "Start Call" })).toBeVisible();
});
