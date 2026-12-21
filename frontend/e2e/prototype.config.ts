// PROTOTYPE, throwaway: reuse the installed chromium-1260 build.
import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

export default defineConfig({
	...base,
	use: {
		...base.use,
		channel: undefined,
		launchOptions: {
			...base.use?.launchOptions,
			executablePath: `${process.env.HOME}/Library/Caches/ms-playwright/chromium-1260/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing`,
		},
	},
});
