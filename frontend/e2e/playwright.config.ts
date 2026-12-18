import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "@playwright/test";

const here = path.dirname(fileURLToPath(import.meta.url));
const learnerWav = path.resolve(here, "fixtures/learner.wav");

export default defineConfig({
	testDir: here,
	workers: 1,
	fullyParallel: false,
	use: {
		baseURL: "http://localhost:3000",
		channel: "chromium",
		permissions: ["microphone"],
		launchOptions: {
			args: ["--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${learnerWav}%noloop`],
		},
	},
	webServer: {
		command: "pnpm dev",
		cwd: path.resolve(here, ".."),
		url: "http://localhost:3000",
		reuseExistingServer: true,
	},
});
