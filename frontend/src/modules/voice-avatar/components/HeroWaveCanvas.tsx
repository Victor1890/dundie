import { useEffect, useRef } from "react";
import { cn } from "@/shared/utils";
import type { Activity } from "../libs/activity";

interface HeroWaveCanvasProps {
	/** Read each frame; a ref keeps mic updates from re-rendering the page. */
	volumeRef: { readonly current: number };
	/** What Eimy is doing: sets the orb color and how the rings move. */
	activity: Activity;
	className?: string;
	label?: string;
}

type RGB = [number, number, number];

const FALLBACK_COLOR: RGB = [160, 156, 146];
const COLOR_VAR = "--primary";
/* Sage accent for the outer ring, like the reference page. */
const ACCENT_VAR = "--timeline-grep";
const RING_STEPS = 96;
const MAX_ENERGY = 3.1;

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

/** Energy the rings ease toward. 1 is the calm resting wobble. */
function targetEnergy(activity: Activity, level: number, t: number): number {
	switch (activity) {
		case "speaking": {
			/* No word events, so a synthetic pulse stands in for Eimy's voice. */
			const pulse = 0.5 + 0.3 * Math.sin(t * 6) + 0.2 * Math.sin(t * 9.3);

			return 2.2 + pulse * 0.6;
		}
		case "listening":
			return 1 + level * 1.4;
		case "thinking":
			return 1.3 + 0.2 * Math.sin(t * 2);
		case "connecting":
			return 0.6;
		default:
			return 1;
	}
}

/**
 * Glowing orb with faint wobbling rings around it. The rings follow the
 * learner's mic while listening and pulse on their own while Eimy speaks.
 */
export function HeroWaveCanvas({ volumeRef, activity, className, label }: HeroWaveCanvasProps) {
	const canvasRef = useRef<HTMLCanvasElement | null>(null);
	const orbRef = useRef<HTMLDivElement | null>(null);

	const activityRef = useRef(activity);
	const mainColorRef = useRef<RGB>(FALLBACK_COLOR);
	const accentColorRef = useRef<RGB>(FALLBACK_COLOR);

	useEffect(() => {
		activityRef.current = activity;
	}, [activity]);

	useEffect(() => {
		mainColorRef.current = resolveColor(COLOR_VAR);
		accentColorRef.current = resolveColor(ACCENT_VAR);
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
		let frame: number | null = null;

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
			const speaking = current === "speaking";
			const t = performance.now() / 1000;

			smoothedLevel += (volumeRef.current - smoothedLevel) * 0.15;

			energy += (Math.min(MAX_ENERGY, targetEnergy(current, smoothedLevel, t)) - energy) * 0.06;

			if (!reducedMotion.matches) {
				phase += speaking ? 0.042 : current === "connecting" ? 0.008 : 0.016;
			}

			if (orbRef.current) {
				orbRef.current.style.transform = `scale(${1 + (energy - 1) * 0.05})`;
			}

			const [mr, mg, mb] = mainColorRef.current;
			const [ar, ag, ab] = accentColorRef.current;
			const main = `${mr}, ${mg}, ${mb}`;
			/* Slow breathing swell while nobody speaks, as if Eimy hums softly. */
			const calm = current === "listening" || current === "ready";
			const pulse = calm ? 1 + 0.28 * Math.sin(t * 1.8) * Math.sin(t * 0.7) : 1;
			const cx = width / 2;
			const cy = height / 2;
			const listeningBoost = current === "listening" ? 1 + smoothedLevel * 1.5 : 1;

			const rings = [
				{ radius: width * 0.34, amp: 3.5, freq: 3, speed: 1.0, alpha: 0.24, color: main },
				{ radius: width * 0.4, amp: 4.5, freq: 4, speed: -0.75, alpha: 0.16, color: main },
				{
					radius: width * 0.46,
					amp: 3.0,
					freq: 5,
					speed: 0.55,
					alpha: 0.2 * listeningBoost,
					color: `${ar}, ${ag}, ${ab}`,
				},
			];

			context.clearRect(0, 0, width, height);

			rings.forEach((ring, index) => {
				context.beginPath();

				for (let i = 0; i <= RING_STEPS; i++) {
					const angle = (i / RING_STEPS) * Math.PI * 2;
					const wobble =
						Math.sin(angle * ring.freq + phase * ring.speed + index) * ring.amp * energy * pulse +
						Math.cos(angle * (ring.freq + 2) - phase * 0.9) * ring.amp * 0.45 * energy;
					const r = ring.radius + wobble;
					const x = cx + Math.cos(angle) * r;
					const y = cy + Math.sin(angle) * r;

					if (i === 0) context.moveTo(x, y);
					else context.lineTo(x, y);
				}

				context.closePath();
				context.strokeStyle = `rgba(${ring.color}, ${Math.min(0.45, ring.alpha * (0.8 + energy * 0.25))})`;
				context.lineWidth = speaking ? 1.35 : 1;
				context.stroke();
			});

			/* Browsers pause rAF in a hidden tab, so no extra visibility check. */
			frame = requestAnimationFrame(draw);
		};

		frame = requestAnimationFrame(draw);

		return () => {
			resizeObserver.disconnect();

			if (frame !== null) cancelAnimationFrame(frame);
		};
	}, [volumeRef]);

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
