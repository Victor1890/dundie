import { useEffect, useRef } from "react";
import { Sphere } from "@/shared/components/sphere";
import { cn } from "@/shared/utils";
import type { Activity } from "../libs/activity";
import { dimTarget, type RGB, ringAlphaTarget, speakingPulse, targetEnergy } from "../libs/orb-motion";

interface HeroWaveCanvasProps {
	/** Read each frame; a ref keeps mic updates from re-rendering the page. */
	volumeRef: { readonly current: number };
	/** Loudness of Eimy's voice as it plays. Without it, speaking falls back to a synthetic pulse. */
	outputLevelRef?: { readonly current: number };
	/** What Eimy is doing: sets how the rings move. The colors never change. */
	activity: Activity;
	/** The learner muted the mic: their sphere fades, and the orb dims while listening. */
	muted?: boolean;
	className?: string;
	label?: string;
}

const FALLBACK_COLOR: RGB = [184, 169, 152];
/** Rings are paper lines. Only what moves around them is apricot. */
const RING_VAR = "--color-taupe";
const LIVE_VAR = "--color-accent";
/** Width the ring waves were tuned at. Smaller canvases scale them down. */
const BASE_WIDTH = 360;
const RING_STEPS = 120;
const MAX_ENERGY = 3.1;
const TAU = Math.PI * 2;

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

/**
 * Eimy's apricot sphere with thin rings around it, and the learner's small sage sphere,
 * which grows with the mic. Each activity moves the rings differently: listening follows
 * the mic, speaking swells them with Eimy's voice, and connecting sweeps an arc.
 */
export function HeroWaveCanvas({
	volumeRef,
	outputLevelRef,
	activity,
	muted = false,
	className,
	label,
}: HeroWaveCanvasProps) {
	const canvasRef = useRef<HTMLCanvasElement | null>(null);
	const orbRef = useRef<HTMLDivElement | null>(null);
	const youRef = useRef<HTMLDivElement | null>(null);

	const activityRef = useRef(activity);
	const mutedRef = useRef(muted);
	const ringColorRef = useRef<RGB>(FALLBACK_COLOR);
	const liveColorRef = useRef<RGB>(FALLBACK_COLOR);

	useEffect(() => {
		activityRef.current = activity;
		mutedRef.current = muted;
	}, [activity, muted]);

	useEffect(() => {
		ringColorRef.current = resolveColor(RING_VAR);
		liveColorRef.current = resolveColor(LIVE_VAR);
	}, []);

	useEffect(() => {
		const canvas = canvasRef.current;
		const context = canvas?.getContext("2d");

		if (!canvas || !context) return;

		const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

		let width = 0;
		let height = 0;
		let phase = 0;
		let energy = 1;
		let smoothedLevel = 0;
		let voice = 0;
		let frame: number | null = null;

		/* Eased 0..1 amounts, so every state fades in and out. */
		let dim = 0;
		let ringAlpha = 1;
		let arcK = 0;

		const resizeCanvas = () => {
			const rect = canvas.getBoundingClientRect();
			const dpr = Math.min(window.devicePixelRatio || 1, 2);

			width = Math.max(1, rect.width);
			height = Math.max(1, rect.height);

			canvas.width = Math.round(width * dpr);
			canvas.height = Math.round(height * dpr);

			/* Draw in CSS pixels; the buffer is dpr times larger. */
			context.setTransform(dpr, 0, 0, dpr, 0, 0);
		};

		resizeCanvas();

		const resizeObserver = new ResizeObserver(resizeCanvas);

		resizeObserver.observe(canvas);

		const draw = () => {
			const current = activityRef.current;
			const isMuted = mutedRef.current;
			const speaking = current === "speaking";
			const reduced = reducedMotion.matches;
			const t = performance.now() / 1000;

			smoothedLevel += (volumeRef.current - smoothedLevel) * 0.15;

			/* Eimy's real voice when available, else a synthetic pulse. Fast attack so words read. */
			const heard = outputLevelRef ? outputLevelRef.current : speakingPulse(t);

			voice += ((speaking ? Math.min(1, heard * 1.6) : 0) - voice) * 0.18;

			const level = speaking ? voice : smoothedLevel;
			const target = reduced ? 1 : targetEnergy(current, level, isMuted);

			energy += (Math.min(MAX_ENERGY, target) - energy) * 0.06;

			if (!reduced) {
				phase += speaking ? 0.034 : current === "connecting" ? 0.008 : 0.016;
			}

			dim += (dimTarget(current, isMuted) - dim) * 0.08;
			ringAlpha += (ringAlphaTarget(current, isMuted) - ringAlpha) * 0.08;
			arcK += ((current === "connecting" ? 1 : 0) - arcK) * 0.08;

			if (orbRef.current) {
				orbRef.current.style.transform = `scale(${1 + (energy - 1) * 0.05})`;
				orbRef.current.style.opacity = dim > 0.001 ? String(1 - 0.45 * dim) : "";
			}

			if (youRef.current && !reduced) {
				youRef.current.style.transform = `scale(${1 + Math.min(1, smoothedLevel) * 0.35})`;
			}

			const ringColor = ringColorRef.current.join(", ");
			const liveColor = liveColorRef.current.join(", ");
			/* Slow breathing swell while nobody speaks, as if Eimy hums softly. */
			const calm = current === "listening" || current === "ready";
			const pulse = calm && !reduced ? 1 + 0.28 * Math.sin(t * 1.8) * Math.sin(t * 0.7) : 1;
			const cx = width / 2;
			const cy = height / 2;
			const listeningBoost = current === "listening" && !isMuted ? 1 + smoothedLevel * 1.5 : 1;

			const k = width / BASE_WIDTH;

			const rings = [
				{ radius: width * 0.36, amp: 5.5 * k, freq: 3, speed: 1.0, alpha: 0.6 },
				{ radius: width * 0.415, amp: 7.5 * k, freq: 4, speed: -0.75, alpha: 0.4 },
				{ radius: width * 0.465, amp: 4.5 * k, freq: 5, speed: 0.55, alpha: 0.5 * listeningBoost },
			];

			const ringRadius = (index: number, angle: number) => {
				const ring = rings[index];

				return (
					ring.radius +
					Math.sin(angle * ring.freq + phase * ring.speed + index) * ring.amp * energy * pulse +
					Math.cos(angle * (ring.freq + 2) - phase * 0.9) * ring.amp * 0.45 * energy
				);
			};

			context.clearRect(0, 0, width, height);

			rings.forEach((ring, index) => {
				context.beginPath();

				for (let i = 0; i <= RING_STEPS; i++) {
					const angle = (i / RING_STEPS) * TAU;
					const r = ringRadius(index, angle);
					const x = cx + Math.cos(angle) * r;
					const y = cy + Math.sin(angle) * r;

					if (i === 0) context.moveTo(x, y);
					else context.lineTo(x, y);
				}

				context.closePath();
				context.strokeStyle = `rgba(${ringColor}, ${Math.min(0.9, ring.alpha * (0.8 + energy * 0.25)) * ringAlpha})`;
				context.lineWidth = speaking ? 1.35 : 1;
				context.stroke();
			});

			/* Connecting: an arc sweeps the middle ring while the rest stays faint. */
			if (arcK > 0.01 && !reduced) {
				const start = t * 3.2;

				context.beginPath();
				context.arc(cx, cy, rings[1].radius, start, start + Math.PI / 2);
				context.strokeStyle = `rgba(${liveColor}, ${0.75 * arcK})`;
				context.lineWidth = 2;
				context.lineCap = "round";
				context.stroke();
				context.lineCap = "butt";
			}

			/* Browsers pause rAF in a hidden tab, so no extra visibility check. */
			frame = requestAnimationFrame(draw);
		};

		frame = requestAnimationFrame(draw);

		return () => {
			resizeObserver.disconnect();

			if (frame !== null) cancelAnimationFrame(frame);
		};
	}, [volumeRef, outputLevelRef]);

	return (
		<div
			className={cn(
				"relative flex size-[clamp(6rem,21vh,11rem)] items-center justify-center select-none split:size-[clamp(4rem,50vh-6.5rem,22.5rem)]",
				className,
			)}
			role="img"
			aria-label={label}
		>
			<canvas ref={canvasRef} className="pointer-events-none absolute inset-0 size-full" />

			<div ref={orbRef} className="relative size-[62%] will-change-transform">
				<Sphere variant="apricot" pulse className="size-full" />
			</div>

			<div ref={youRef} className="absolute right-[13%] bottom-[13%] size-[20%] will-change-transform">
				<Sphere
					variant="sage"
					className={cn("size-full transition-opacity motion-reduce:transition-none", muted && "opacity-40")}
				/>
			</div>
		</div>
	);
}
