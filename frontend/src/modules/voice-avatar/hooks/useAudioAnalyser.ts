import { useEffect, useRef, useState } from "react";

export interface AudioAnalyserState {
	volume: number;
	frequencyData: Uint8Array;
	isListening: boolean;
}

export function useAudioAnalyser(isActive: boolean): AudioAnalyserState {
	const audioContextRef = useRef<AudioContext | null>(null);
	const analyserRef = useRef<AnalyserNode | null>(null);
	const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
	const streamRef = useRef<MediaStream | null>(null);
	const rafRef = useRef<number>(0);
	const [state, setState] = useState<AudioAnalyserState>({
		volume: 0,
		frequencyData: new Uint8Array(0),
		isListening: false,
	});

	useEffect(() => {
		if (!isActive) {
			setState((prev) => ({ ...prev, volume: 0, isListening: false }));
			return;
		}

		let cancelled = false;

		const start = async () => {
			try {
				const stream = await navigator.mediaDevices.getUserMedia({
					audio: {
						echoCancellation: true,
						noiseSuppression: true,
						autoGainControl: true,
					},
					video: false,
				});

				if (cancelled) {
					stream.getTracks().forEach((t) => {
						t.stop();
					});
					return;
				}

				streamRef.current = stream;

				// @ts-ignore
				const audioContext = new (window.AudioContext || window.webkitAudioContext)();
				audioContextRef.current = audioContext;

				const analyser = audioContext.createAnalyser();
				analyser.fftSize = 256;
				analyser.smoothingTimeConstant = 0.8;
				analyserRef.current = analyser;

				const source = audioContext.createMediaStreamSource(stream);
				sourceRef.current = source;
				source.connect(analyser);

				const frequencyData = new Uint8Array(analyser.frequencyBinCount);

				const updateVolume = () => {
					if (cancelled) return;

					analyser.getByteFrequencyData(frequencyData);

					// Calculate RMS volume (0-1)
					let sum = 0;
					for (let i = 0; i < frequencyData.length; i++) {
						sum += frequencyData[i];
					}
					const average = sum / frequencyData.length;
					const volume = average / 255;

					setState({
						volume,
						frequencyData: new Uint8Array(frequencyData),
						isListening: true,
					});

					rafRef.current = requestAnimationFrame(updateVolume);
				};

				rafRef.current = requestAnimationFrame(updateVolume);
			} catch (err) {
				console.error("[useAudioAnalyser] Failed to start:", err);
				setState((prev) => ({ ...prev, isListening: false }));
			}
		};

		start();

		return () => {
			cancelled = true;
			cancelAnimationFrame(rafRef.current);

			if (sourceRef.current) {
				sourceRef.current.disconnect();
				sourceRef.current = null;
			}

			if (audioContextRef.current) {
				audioContextRef.current.close().catch(console.error);
				audioContextRef.current = null;
			}

			if (streamRef.current) {
				streamRef.current.getTracks().forEach((t) => {
					t.stop();
				});
				streamRef.current = null;
			}

			analyserRef.current = null;
		};
	}, [isActive]);

	return state;
}
