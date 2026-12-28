import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "@playwright/test";
import type { ProfileName } from "./support/profiles";

const here = path.dirname(fileURLToPath(import.meta.url));
const learnerWav = path.resolve(here, "fixtures/learner-speech.wav");

export default defineConfig<{ profile: ProfileName }>({
	testDir: here,
	globalSetup: path.resolve(here, "global-setup.ts"),
	workers: 1,
	fullyParallel: false,
	timeout: 30_000,
	expect: { timeout: 5_000 },
	reporter: [["list"], ["html", { open: "never" }]],
	use: {
		trace: "on-first-retry",
		video: "retain-on-failure",
		baseURL: "http://localhost:3000",
		channel: "chromium",
		permissions: ["microphone"],
		launchOptions: {
			args: ["--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${learnerWav}%noloop`],
		},
	},
	projects: [
		{
			name: "default",
			testIgnore: "**/*.silence-short.spec.ts",
			use: { profile: "default" },
		},
		{ name: "silence-short", testMatch: "**/*.silence-short.spec.ts", use: { profile: "silence-short" } },
	],
	webServer: {
		command: "pnpm dev",
		cwd: path.resolve(here, ".."),
		url: "http://localhost:3000",
		reuseExistingServer: true,
	},
});
