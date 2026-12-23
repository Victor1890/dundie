import { micLevel } from "./mic-level";

const SAMPLE_RATE = 24000;
const BYTES_PER_SAMPLE = 4;
/** Head start before the first chunk, so a late one does not cut the sound. Adds this much delay. */
const CUSHION_S = 0.15;

export class AudioPlaybackService {
	private context: AudioContext;
	private bufferQueue: Float32Array[] = [];
	private isPlaying = false;
	private nextPlayTime = 0;
	private scheduledNodes: AudioBufferSourceNode[] = [];
	private analyser: AnalyserNode;
	private samples: Float32Array<ArrayBuffer>;

	constructor() {
		this.context = new AudioContext({ sampleRate: SAMPLE_RATE });
		this.analyser = this.context.createAnalyser();
		this.analyser.fftSize = 512;
		this.analyser.connect(this.context.destination);
		this.samples = new Float32Array(this.analyser.fftSize);
	}

	/** Loudness of what plays right now (0..1), for the orb. Read per frame; silence reads 0. */
	get level(): number {
		this.analyser.getFloatTimeDomainData(this.samples);

		return micLevel(this.samples);
	}

	get state(): AudioContextState {
		return this.context.state;
	}

	async resume(): Promise<void> {
		if (this.context.state === "suspended") {
			await this.context.resume();
		}
	}

	enqueueChunk(rawAudio: ArrayBuffer): void {
		if (rawAudio.byteLength < BYTES_PER_SAMPLE) return;

		const float32Data = new Float32Array(rawAudio);
		this.bufferQueue.push(float32Data);

		if (!this.isPlaying) {
			this.isPlaying = true;
			this.scheduleNextChunk();
		}
	}

	private scheduleNextChunk(): void {
		const chunk = this.bufferQueue.shift();
		if (!chunk) {
			this.isPlaying = false;
			return;
		}

		const audioBuffer = this.context.createBuffer(1, chunk.length, SAMPLE_RATE);
		audioBuffer.getChannelData(0).set(chunk);

		const source = this.context.createBufferSource();
		source.buffer = audioBuffer;
		source.connect(this.analyser);

		source.onended = () => {
			const index = this.scheduledNodes.indexOf(source);
			if (index > -1) this.scheduledNodes.splice(index, 1);
		};

		const now = this.context.currentTime;
		const startTime = this.nextPlayTime > now ? this.nextPlayTime : now + CUSHION_S;
		source.start(startTime);
		this.scheduledNodes.push(source);

		this.nextPlayTime = startTime + audioBuffer.duration;

		const remaining = this.bufferQueue.length;
		if (remaining > 0) {
			this.scheduleNextChunk();
		} else {
			this.isPlaying = false;
		}
	}

	stop(): void {
		for (const node of this.scheduledNodes) {
			try {
				node.stop();
				node.disconnect();
			} catch {}
		}
		this.scheduledNodes = [];
		this.bufferQueue = [];
		this.isPlaying = false;
		this.nextPlayTime = 0;
	}

	async destroy(): Promise<void> {
		this.stop();
		if (this.context.state !== "closed") {
			await this.context.close();
		}
	}
}
