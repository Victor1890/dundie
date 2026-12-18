// Wire format of the model server: type(1) + length(4 big-endian) + payload.
// Re-implemented here on purpose; keep in sync with backend/app/call/relay.py.
export const START = 1;
export const AUDIO = 2;
export const END = 3;
export const READY = 4;
export const TEXT = 5;
export const BUSY = 6;
export const ERROR = 7;

export const AUDIO_SAMPLES = 1920;
export const AUDIO_BYTES = AUDIO_SAMPLES * 4;
export const MAX_PAYLOAD = 64 * 1024;

export type Frame = { type: number; payload: Buffer };

export function encodeFrame(type: number, payload: Buffer | string = Buffer.alloc(0)): Buffer {
	const body = typeof payload === "string" ? Buffer.from(payload, "utf8") : payload;
	const head = Buffer.alloc(5);
	head.writeUInt8(type, 0);
	head.writeUInt32BE(body.length, 1);
	return Buffer.concat([head, body]);
}

/** Incremental decoder. `push` returns whole frames; `null` means the peer broke the protocol. */
export function createFrameParser() {
	let buf = Buffer.alloc(0);
	return {
		push(chunk: Buffer): Frame[] | null {
			buf = Buffer.concat([buf, chunk]);
			const frames: Frame[] = [];
			while (buf.length >= 5) {
				const len = buf.readUInt32BE(1);
				if (len > MAX_PAYLOAD) return null;
				if (buf.length < 5 + len) break;
				frames.push({ type: buf.readUInt8(0), payload: buf.subarray(5, 5 + len) });
				buf = buf.subarray(5 + len);
			}
			return frames;
		},
	};
}

export function floatsToBuffer(samples: Float32Array): Buffer {
	const out = Buffer.alloc(samples.length * 4);
	samples.forEach((s, i) => {
		out.writeFloatLE(s, i * 4);
	});
	return out;
}

export function rms(payload: Buffer): number {
	const n = Math.floor(payload.length / 4);
	if (n === 0) return 0;
	let sum = 0;
	for (let i = 0; i < n; i++) {
		const v = payload.readFloatLE(i * 4);
		sum += v * v;
	}
	return Math.sqrt(sum / n);
}
