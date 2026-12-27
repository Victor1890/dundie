import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AudioPlaybackService } from "./audio-playback";

interface FakeSource {
	buffer: { duration: number } | null;
	start: ReturnType<typeof vi.fn>;
	stop: ReturnType<typeof vi.fn>;
	connect: ReturnType<typeof vi.fn>;
	disconnect: ReturnType<typeof vi.fn>;
	onended: (() => void) | null;
}

let sources: FakeSource[];
let closed: boolean;

class FakeAudioContext {
	state: AudioContextState = "running";
	currentTime = 0;
	destination = {};
	createBuffer(_ch: number, length: number, rate: number) {
		return { duration: length / rate, getChannelData: () => new Float32Array(length) };
	}
	createAnalyser() {
		return {
			fftSize: 0,
			connect: vi.fn(),
			getFloatTimeDomainData: (out: Float32Array) => out.fill(0.1),
		};
	}
	createBufferSource() {
		const source: FakeSource = {
			buffer: null,
			start: vi.fn(),
			stop: vi.fn(),
			connect: vi.fn(),
			disconnect: vi.fn(),
			onended: null,
		};
		sources.push(source);
		return source;
	}
	async close() {
		closed = true;
		this.state = "closed";
	}
}

const chunk = (samples: number) => new Float32Array(samples).buffer;

beforeEach(() => {
	sources = [];
	closed = false;
	vi.stubGlobal("AudioContext", FakeAudioContext);
});
afterEach(() => vi.unstubAllGlobals());

describe("AudioPlaybackService", () => {
	it("schedules chunks back to back without gaps", () => {
		const player = new AudioPlaybackService();
		player.enqueueChunk(chunk(24000)); // 1 s
		player.enqueueChunk(chunk(12000)); // 0.5 s
		expect(sources.map((s) => s.start.mock.calls[0][0])).toEqual([0.15, 1.15]);
	});

	it("covers a late chunk with the cushion, and rebuilds the cushion after a gap", () => {
		const player = new AudioPlaybackService();
		const context = (player as unknown as { context: FakeAudioContext }).context;
		const starts = () => sources.map((s) => s.start.mock.calls[0][0]);
		player.enqueueChunk(chunk(2400)); // plays 0.15 to 0.25
		context.currentTime = 0.2; // 100 ms late, still covered
		player.enqueueChunk(chunk(2400));
		expect(starts()).toEqual([0.15, 0.25]);
		context.currentTime = 1; // ran dry
		player.enqueueChunk(chunk(2400));
		expect(starts()[2]).toBeCloseTo(1.15, 5);
	});

	it("reads the loudness of what plays through the analyser", () => {
		expect(new AudioPlaybackService().level).toBeCloseTo(0.4, 5);
	});

	it("ignores chunks smaller than one sample", () => {
		new AudioPlaybackService().enqueueChunk(new ArrayBuffer(2));
		expect(sources).toHaveLength(0);
	});

	it("drops chunks while the context is paused, so Eimy is not late afterwards", () => {
		const player = new AudioPlaybackService();
		const context = (player as unknown as { context: FakeAudioContext }).context;
		context.state = "suspended";
		player.enqueueChunk(chunk(24000));
		expect(sources).toHaveLength(0);
		context.state = "running";
		player.enqueueChunk(chunk(24000));
		expect(sources[0].start.mock.calls[0][0]).toBe(0.15);
	});

	it("stop halts scheduled sources and restarts the timeline", () => {
		const player = new AudioPlaybackService();
		player.enqueueChunk(chunk(24000));
		player.stop();
		expect(sources[0].stop).toHaveBeenCalled();
		player.enqueueChunk(chunk(24000));
		expect(sources[1].start.mock.calls[0][0]).toBe(0.15);
	});

	it("destroy stops playback and closes the context once", async () => {
		const player = new AudioPlaybackService();
		player.enqueueChunk(chunk(24000));
		await player.destroy();
		await player.destroy();
		expect(closed).toBe(true);
		expect(sources[0].stop).toHaveBeenCalled();
	});
});
