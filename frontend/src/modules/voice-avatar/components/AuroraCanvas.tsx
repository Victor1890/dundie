import { useEffect, useRef } from "react";

interface AuroraCanvasProps {
	/** Read each frame; a ref keeps mic updates from re-rendering the page. */
	volumeRef: { readonly current: number };
	/** Eimy is speaking: the core pulses. */
	speaking?: boolean;
	color?: string;
	className?: string;
	label?: string;
}

type RGB = [number, number, number];

const FALLBACK_COLOR: RGB = [160, 156, 146];

function resolveColor(variable: string): RGB {
	if (typeof document === "undefined") return FALLBACK_COLOR;

	const el = document.createElement("span");

	el.style.color = `var(${variable})`;
	el.style.position = "absolute";
	el.style.visibility = "hidden";

	document.body.appendChild(el);

	const raw = getComputedStyle(el).color;

	el.remove();

	const values = raw.match(/\d+/g);

	return values ? [Number(values[0]), Number(values[1]), Number(values[2])] : FALLBACK_COLOR;
}

export function AuroraCanvas({
	volumeRef,
	speaking = false,
	color = "--avatar-accent",
	className,
	label,
}: AuroraCanvasProps) {
	const canvasRef = useRef<HTMLCanvasElement | null>(null);

	const animationFrameRef = useRef<number | null>(null);

	const smoothedRef = useRef(0);

	const speakingRef = useRef(speaking);

	/* Eased 0..1 so the core fades in and out of its pulse. */
	const pulseRef = useRef(0);

	useEffect(() => {
		speakingRef.current = speaking;
	}, [speaking]);

	const colorRef = useRef<RGB>(resolveColor(color));

	useEffect(() => {
		colorRef.current = resolveColor(color);
	}, [color]);

	useEffect(() => {
		const canvas = canvasRef.current;

		if (!canvas) {
			return;
		}

		const context = canvas.getContext("2d", {
			alpha: true,
			desynchronized: true,
		});

		if (!context) {
			return;
		}

		const resizeCanvas = () => {
			const rect = canvas.getBoundingClientRect();

			const dpr = Math.min(window.devicePixelRatio || 1, 2);

			const width = Math.max(1, Math.round(rect.width));
			const height = Math.max(1, Math.round(rect.height));

			canvas.width = Math.round(width * dpr);
			canvas.height = Math.round(height * dpr);

			/*
			 * Work in CSS pixels instead of physical pixels.
			 *
			 * This means:
			 *
			 * canvas CSS size = 256x256
			 * canvas drawing buffer = 512x512 on Retina
			 */
			context.setTransform(dpr, 0, 0, dpr, 0, 0);
		};

		resizeCanvas();

		const resizeObserver = new ResizeObserver(() => {
			resizeCanvas();
		});

		resizeObserver.observe(canvas);

		const draw = () => {
			const rect = canvas.getBoundingClientRect();

			const width = rect.width;
			const height = rect.height;

			/*
			 * Smooth volume.
			 */
			smoothedRef.current += (volumeRef.current - smoothedRef.current) * 0.15;

			const volume = smoothedRef.current;

			const [r, g, b] = colorRef.current;

			/*
			 * IMPORTANT:
			 *
			 * Everything is calculated from the CSS size of
			 * the actual canvas.
			 */
			const baseRadius = Math.min(width, height) * 0.25;

			/*
			 * Outer layers follow the learner's mic.
			 */
			const orbRadius = baseRadius * (1 + volume * 0.25);

			/*
			 * Core follows Eimy: synthetic pulse while she speaks, still otherwise.
			 */
			pulseRef.current += ((speakingRef.current ? 1 : 0) - pulseRef.current) * 0.1;

			const t = performance.now() / 1000;

			const wobble = 0.5 + 0.3 * Math.sin(t * 6) + 0.2 * Math.sin(t * 9.3);

			const coreRadius = baseRadius * (1 + pulseRef.current * wobble * 0.18);

			const centerX = width / 2;
			const centerY = height / 2;

			context.clearRect(0, 0, width, height);

			/*
			 * =========================
			 * OUTER RINGS
			 * =========================
			 */

			const outerRingRadius = orbRadius * 1.4;

			context.beginPath();

			context.arc(centerX, centerY, outerRingRadius, 0, Math.PI * 2);

			context.strokeStyle = `rgba(${r}, ${g}, ${b}, 0.5)`;

			context.lineWidth = 1.5;

			context.stroke();

			context.beginPath();

			context.arc(centerX, centerY, outerRingRadius * 1.15, 0, Math.PI * 2);

			context.strokeStyle = `rgba(${r}, ${g}, ${b}, 0.25)`;

			context.lineWidth = 1;

			context.stroke();

			/*
			 * =========================
			 * HALO
			 * =========================
			 */

			const haloRadius = orbRadius * 1.2;

			context.beginPath();

			context.arc(centerX, centerY, haloRadius, 0, Math.PI * 2);

			context.fillStyle = `rgba(${r}, ${g}, ${b}, 0.12)`;

			context.fill();

			/*
			 * =========================
			 * GLOW
			 * =========================
			 */

			for (let i = 5; i >= 1; i--) {
				const radius = orbRadius + i * 6;

				const alpha = Math.max(0.02, (15 - i * 2) / 100);

				context.beginPath();

				context.arc(centerX, centerY, radius, 0, Math.PI * 2);

				context.fillStyle = `rgba(${r}, ${g}, ${b}, ${alpha})`;

				context.fill();
			}

			/*
			 * =========================
			 * MAIN ORB
			 * =========================
			 */

			context.beginPath();

			context.arc(centerX, centerY, coreRadius, 0, Math.PI * 2);

			context.fillStyle = `rgba(${r}, ${g}, ${b}, 0.78)`;

			context.fill();

			/*
			 * =========================
			 * INNER HIGHLIGHT
			 * =========================
			 */

			context.beginPath();

			context.arc(centerX, centerY, coreRadius * 0.7, 0, Math.PI * 2);

			context.fillStyle = `rgba(${Math.min(r + 20, 255)}, ${Math.min(g + 20, 255)}, ${Math.min(b + 20, 255)}, 0.58)`;

			context.fill();

			/*
			 * Smaller center highlight.
			 */
			context.beginPath();

			context.arc(centerX, centerY, coreRadius * 0.4, 0, Math.PI * 2);

			context.fillStyle = `rgba(${Math.min(r + 40, 255)}, ${Math.min(g + 40, 255)}, ${Math.min(b + 40, 255)}, 0.38)`;

			context.fill();

			animationFrameRef.current = requestAnimationFrame(draw);
		};

		animationFrameRef.current = requestAnimationFrame(draw);

		return () => {
			resizeObserver.disconnect();

			if (animationFrameRef.current !== null) {
				cancelAnimationFrame(animationFrameRef.current);

				animationFrameRef.current = null;
			}
		};
	}, []);

	return (
		<div className={className}>
			<canvas ref={canvasRef} className="block w-full h-full" role="img" aria-label={label} />
		</div>
	);
}
