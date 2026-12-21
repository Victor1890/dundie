import { useEffect, useRef } from "react";
import { cn } from "@/shared/utils";
import type { Activity } from "../libs/activity";
import { dimTarget, type RGB, ringAlphaTarget, speakingPulse, targetEnergy } from "../libs/orb-motion";

interface HeroWaveCanvasProps {
	/** Read each frame; a ref keeps mic updates from re-rendering the page. */
	volumeRef: { readonly current: number };
	/** Loudness of Eimy's voice as it plays. Without it, speaking falls back to a synthetic pulse. */
	outputLevelRef?: { readonly current: number };
	/** What Eimy is doing: sets how the rings move. The color never changes. */
	activity: Activity;
	/** The learner muted the mic: the orb dims while listening. */
	muted?: boolean;
	className?: string;
	label?: string;
}

const FALLBACK_COLOR: RGB = [160, 156, 146];
const COLOR_VAR = "--primary";
const RING_STEPS = 120;
const MAX_ENERGY = 3.1;
const TAU = Math.PI * 2;
const COMET_TAIL = 14;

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
 * Glowing orb with faint rings around it, always in the primary color. Each activity
 * moves differently: listening follows the mic, thinking sends a comet around the rings,
 * speaking swells the rings with Eimy's voice, connecting sweeps an arc,
 * and muted dims the whole orb.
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

	const activityRef = useRef(activity);
	const mutedRef = useRef(muted);
	const colorRef = useRef<RGB>(FALLBACK_COLOR);

	useEffect(() => {
		activityRef.current = activity;
		mutedRef.current = muted;
	}, [activity, muted]);

	useEffect(() => {
		colorRef.current = resolveColor(COLOR_VAR);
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
		let cometK = 0;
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
			const target = reduced ? 1 : targetEnergy(current, level, t, isMuted);

			energy += (Math.min(MAX_ENERGY, target) - energy) * 0.06;

			if (!reduced) {
				phase += speaking ? 0.034 : current === "connecting" ? 0.008 : 0.016;
			}

			dim += (dimTarget(current, isMuted) - dim) * 0.08;
			ringAlpha += (ringAlphaTarget(current, isMuted) - ringAlpha) * 0.08;
			cometK += ((current === "thinking" ? 1 : 0) - cometK) * 0.08;
			arcK += ((current === "connecting" ? 1 : 0) - arcK) * 0.08;

			if (orbRef.current) {
				orbRef.current.style.transform = `scale(${1 + (energy - 1) * 0.05})`;
				orbRef.current.style.opacity = dim > 0.001 ? String(1 - 0.45 * dim) : "";
			}

			const [mr, mg, mb] = colorRef.current;
			const main = `${mr}, ${mg}, ${mb}`;
			/* Slow breathing swell while nobody speaks, as if Eimy hums softly. */
			const calm = current === "listening" || current === "ready";
			const pulse = calm && !reduced ? 1 + 0.28 * Math.sin(t * 1.8) * Math.sin(t * 0.7) : 1;
			const cx = width / 2;
			const cy = height / 2;
			const listeningBoost = current === "listening" && !isMuted ? 1 + smoothedLevel * 1.5 : 1;

			const rings = [
				{ radius: width * 0.36, amp: 5.5, freq: 3, speed: 1.0, alpha: 0.28 },
				{ radius: width * 0.415, amp: 7.5, freq: 4, speed: -0.75, alpha: 0.16 },
				{ radius: width * 0.465, amp: 4.5, freq: 5, speed: 0.55, alpha: 0.24 * listeningBoost },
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
				context.strokeStyle = `rgba(${main}, ${Math.min(0.5, ring.alpha * (0.8 + energy * 0.25)) * ringAlpha})`;
				context.lineWidth = speaking ? 1.35 : 1;
				context.stroke();
			});

			/* Thinking: a comet circles the middle ring. */
			if (cometK > 0.01 && !reduced) {
				const head = t * 1.7;

				for (let i = 0; i < COMET_TAIL; i++) {
					const angle = head - i * 0.09;
					const r = ringRadius(1, angle);
					const fade = 1 - i / COMET_TAIL;
					const x = cx + Math.cos(angle) * r;
					const y = cy + Math.sin(angle) * r;

					if (i === 0) {
						context.beginPath();
						context.arc(x, y, 8, 0, TAU);
						context.fillStyle = `rgba(${main}, ${0.16 * cometK})`;
						context.fill();
					}

					context.beginPath();
					context.arc(x, y, 1 + 2.2 * fade, 0, TAU);
					context.fillStyle = `rgba(${main}, ${0.85 * fade * fade * cometK})`;
					context.fill();
				}
			}

			/* Connecting: an arc sweeps the middle ring while the rest stays faint. */
			if (arcK > 0.01 && !reduced) {
				const start = t * 3.2;

				context.beginPath();
				context.arc(cx, cy, rings[1].radius, start, start + Math.PI / 2);
				context.strokeStyle = `rgba(${main}, ${0.75 * arcK})`;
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

	const speaking = activity === "speaking";

	return (
		<div
			className={cn("relative flex size-65 select-none items-center justify-center md:size-90", className)}
			style={{ "--orb": `var(${COLOR_VAR})` } as React.CSSProperties}
			role="img"
			aria-label={label}
		>
			<canvas ref={canvasRef} className="pointer-events-none absolute inset-0 size-full" />

			<div ref={orbRef} className="relative size-[62%] will-change-transform">
				<div
					className={cn(
						"pointer-events-none absolute -inset-12 animate-orb-aura rounded-full blur-[34px] motion-reduce:animate-none",
						"bg-[radial-gradient(circle_at_50%_50%,color-mix(in_srgb,var(--orb)_36%,transparent)_0%,color-mix(in_srgb,var(--orb)_16%,transparent)_48%,color-mix(in_srgb,var(--orb)_6%,transparent)_72%,transparent_100%)]",
						speaking && "animation-duration-[1.9s]",
					)}
				/>
				<div
					className={cn(
						"pointer-events-none absolute inset-0 animate-orb-breathe rounded-full motion-reduce:animate-none",
						"bg-[radial-gradient(circle_at_38%_35%,color-mix(in_srgb,var(--orb)_62%,white)_0%,color-mix(in_srgb,var(--orb)_86%,white)_30%,var(--orb)_62%,color-mix(in_srgb,var(--orb)_45%,transparent)_82%,transparent_100%)]",
						speaking ? "blur-[15px] saturate-[1.12] animation-duration-[1.45s]" : "blur-[18px]",
					)}
				/>
				<div className="pointer-events-none absolute inset-12 animate-orb-drift rounded-full motion-reduce:animate-none bg-[radial-gradient(circle_at_42%_38%,color-mix(in_srgb,white_45%,transparent)_0%,color-mix(in_srgb,var(--orb)_45%,white)_45%,transparent_75%)] blur-[12px]" />
			</div>
		</div>
	);
}
