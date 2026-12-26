import { expect, type Locator, type Page } from "@playwright/test";

type AudioSpy = { count: number; seconds: number };

/** Counts every AudioBufferSourceNode.start and sums the buffer seconds they play. */
function installAudioSpy() {
	const spy = { count: 0, seconds: 0 };
	(window as unknown as { __audioSpy: AudioSpy }).__audioSpy = spy;
	const start = AudioBufferSourceNode.prototype.start;
	AudioBufferSourceNode.prototype.start = function (this: AudioBufferSourceNode, ...args) {
		spy.count++;
		spy.seconds += this.buffer?.duration ?? 0;
		return start.apply(this, args);
	};
}

export class CallScreen {
	readonly startButton: Locator;
	readonly muteButton: Locator;
	readonly endButton: Locator;
	readonly speakingText: Locator;

	constructor(readonly page: Page) {
		this.startButton = page.getByRole("button", { name: "Start Call" });
		this.muteButton = page.getByRole("button", { name: "Mute" });
		this.endButton = page.getByRole("button", { name: "End call" });
		this.speakingText = page.getByText("Eimy is speaking", { exact: true });
	}

	/** Install the audio spy, then open the call page. */
	async open() {
		await this.page.addInitScript(installAudioSpy);
		await this.page.goto("/session");
	}

	/** Click Start Call. Retries until the call screen shows: the dev server may click before React hydrates. */
	async start() {
		await expect(async () => {
			await this.startButton.click({ timeout: 1000 });
			await expect(this.endButton).toBeVisible({ timeout: 2000 });
		}).toPass({ timeout: 20_000 });
	}

	/** Transcript turn spoken by `speaker`, e.g. "Eimy". */
	turn(speaker: "You" | "Eimy"): Locator {
		return this.page.getByRole("listitem").filter({ hasText: speaker });
	}

	audio(): Promise<AudioSpy> {
		return this.page.evaluate(() => (window as unknown as { __audioSpy: AudioSpy }).__audioSpy);
	}
}
