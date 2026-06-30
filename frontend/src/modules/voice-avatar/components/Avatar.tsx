import { useEffect, useRef, useState } from "react";
import { cn } from "@/modules/ui/utils";

export type AvatarMode = "idle" | "speaking" | "listening";

interface VoiceAvatarProps {
	readonly mode: AvatarMode;
}

function resolveAvatarColor(): [number, number, number] {
	const el = document.createElement("span");
	el.classList.add("bg-avatar-color/10");
	// el.style.color = "var(--color-avatar-color)";
	el.style.position = "absolute";
	el.style.visibility = "hidden";
	document.body.appendChild(el);
	const raw = getComputedStyle(el).color;
	document.body.removeChild(el);
	const m = raw.match(/\d+/g);
	return m ? [Number(m[0]), Number(m[1]), Number(m[2])] : [52, 199, 89];
}

export function VoiceAvatar({ mode }: VoiceAvatarProps) {
	const containerRef = useRef<HTMLDivElement | null>(null);
	const canvasRef = useRef<HTMLCanvasElement | null>(null);
	const rafRef = useRef<number>(0);
	const scaleRef = useRef(1);
	const colorRgbRef = useRef<[number, number, number]>([52, 199, 89]);
	const [fallback, setFallback] = useState(false);
	const [dims, setDims] = useState({ width: 0, height: 0 });

	// Resolve avatar color and keep in sync with theme changes
	useEffect(() => {
		const read = () => {
			colorRgbRef.current = resolveAvatarColor();
		};
		read();
		const observer = new MutationObserver(read);
		observer.observe(document.documentElement, {
			attributes: true,
			attributeFilter: ["class"],
		});
		return () => observer.disconnect();
	}, []);

	// Mount canvas — positioned 156% of container (28% bleed on each side for outer effects)
	useEffect(() => {
		const container = containerRef.current;
		if (!container || fallback) return;

		const canvas = document.createElement("canvas");
		const ctx = canvas.getContext("2d");

		if (!ctx) {
			console.error("VoiceAvatar canvas init failed: 2D context unavailable");
			setFallback(true);
			return;
		}

		Object.assign(canvas.style, {
			position: "absolute",
			inset: "-28%",
			width: "156%",
			height: "156%",
		});

		container.appendChild(canvas);
		canvasRef.current = canvas;

		return () => {
			cancelAnimationFrame(rafRef.current);
			canvas.remove();
			canvasRef.current = null;
		};
	}, [fallback]);

	// Track container size via ResizeObserver
	useEffect(() => {
		const container = containerRef.current;
		if (!container) return;

		const observer = new ResizeObserver(() => {
			const { width, height } = container.getBoundingClientRect();
			setDims({ width, height });
		});

		observer.observe(container);
		return () => observer.disconnect();
	}, []);

	// Sync canvas buffer to container size (canvas is 156% of container)
	useEffect(() => {
		const canvas = canvasRef.current;
		if (!canvas || dims.width === 0) return;
		const dpr = window.devicePixelRatio || 1;
		canvas.width = Math.round(dims.width * 1.56 * dpr);
		canvas.height = Math.round(dims.height * 1.56 * dpr);
	}, [dims]);

	// requestAnimationFrame draw loop — restarts on mode or size change
	useEffect(() => {
		if (fallback) return;
		const canvas = canvasRef.current;
		if (!canvas || dims.width === 0) return;
		const ctx = canvas.getContext("2d");
		if (!ctx) return;

		const dpr = window.devicePixelRatio || 1;
		let startTime: number | null = null;

		const draw = (timestamp: number) => {
			if (!startTime) startTime = timestamp;
			const elapsed = timestamp - startTime;

			const { width, height } = canvas;
			const cx = width / 2;
			const cy = height / 2;
			// baseRadius: orb = half the container logical size, in device pixels
			// canvas buffer = 1.56 * container * dpr → fraction = 0.5 / 1.56 ≈ 0.32
			const baseRadius = Math.min(width, height) * 0.32;

			// const [r, g, b] = colorRgbRef.current;
			const rgba = () => `rgb(78.04% 81.18% 63.14%)`;
			// const rgba = (a: number) => `rgba({r},${g},${b},${a})`;

			ctx.clearRect(0, 0, width, height);
			ctx.save();

			if (mode === "speaking") {
				// speaking -> halo moves only
				const haloPulse = 1 + Math.sin((elapsed / 260) * Math.PI * 2) * 0.08;

				// Outer ring static
				ctx.beginPath();
				ctx.arc(cx, cy, baseRadius * 1.4, 0, Math.PI * 2);
				ctx.strokeStyle = rgba();
				ctx.lineWidth = dpr;
				ctx.stroke();

				// Halo animated
				ctx.beginPath();
				ctx.arc(cx, cy, baseRadius * 1.2 * haloPulse, 0, Math.PI * 2);
				ctx.fillStyle = rgba();
				ctx.fill();

				// Main orb static
				const grd = ctx.createRadialGradient(cx, cy, 0, cx, cy, baseRadius);
				grd.addColorStop(0, rgba());
				grd.addColorStop(1, rgba());
				ctx.beginPath();
				ctx.arc(cx, cy, baseRadius, 0, Math.PI * 2);
				ctx.fillStyle = grd;
				ctx.shadowColor = rgba();
				ctx.shadowBlur = 20 * dpr;
				ctx.fill();
			} else if (mode === "listening") {
				// listening -> outer ring moves only
				const ringPulse = 1 + Math.sin((elapsed / 2000) * Math.PI * 2) * 0.06;

				// Outer ring animated
				ctx.beginPath();
				ctx.arc(cx, cy, baseRadius * 1.3 * ringPulse, 0, Math.PI * 2);
				ctx.strokeStyle = rgba();
				ctx.lineWidth = dpr;
				ctx.stroke();

				// Halo static
				ctx.beginPath();
				ctx.arc(cx, cy, baseRadius * 1.2, 0, Math.PI * 2);
				ctx.fillStyle = rgba();
				ctx.fill();

				// Main orb static
				const grd = ctx.createRadialGradient(cx, cy, 0, cx, cy, baseRadius);
				grd.addColorStop(0, rgba());
				grd.addColorStop(1, rgba());
				ctx.beginPath();
				ctx.arc(cx, cy, baseRadius, 0, Math.PI * 2);
				ctx.fillStyle = grd;
				ctx.shadowColor = rgba();
				ctx.shadowBlur = 15 * dpr;
				ctx.fill();
			} else {
				// Idle — static orb
				scaleRef.current = 1;

				// Outer ring
				ctx.beginPath();
				ctx.arc(cx, cy, baseRadius * 1.3, 0, Math.PI * 2);
				ctx.strokeStyle = rgba();
				ctx.lineWidth = dpr;
				ctx.stroke();

				const grd = ctx.createRadialGradient(cx, cy, 0, cx, cy, baseRadius);
				grd.addColorStop(0, rgba());
				grd.addColorStop(1, rgba());
				ctx.beginPath();
				ctx.arc(cx, cy, baseRadius, 0, Math.PI * 2);
				ctx.fillStyle = grd;
				ctx.shadowColor = rgba();
				ctx.shadowBlur = 10 * dpr;
				ctx.fill();
			}

			ctx.restore();
			rafRef.current = requestAnimationFrame(draw);
		};

		rafRef.current = requestAnimationFrame(draw);

		return () => {
			cancelAnimationFrame(rafRef.current);
			startTime = null;
			scaleRef.current = 1;
		};
	}, [mode, fallback, dims]);

	// CSS fallback — renders when canvas 2D context is unavailable
	if (fallback) {
		const isPlaying = mode === "speaking";
		return (
			<div className="flex flex-col items-center">
				<div className="relative">
					<div
						className={cn(
							"absolute inset-0 rounded-full border border-avatar-color/20 transition-transform duration-500",
							isPlaying ? "animate-pulse scale-[1.4]" : "scale-[1.3]",
						)}
					/>
					<div
						className={cn("absolute inset-0 rounded-full bg-avatar-color/10 transition-all duration-200")}
						style={{ transform: `scale(${isPlaying ? 1.2 : 1})` }}
					/>
					<div
						className={cn(
							"relative w-32 h-32 md:w-44 md:h-44 rounded-full",
							"bg-linear-to-br from-avatar-color to-avatar-color/80",
							"shadow-lg shadow-avatar-color/20",
						)}
					/>
				</div>
			</div>
		);
	}

	return (
		<div className="flex flex-col items-center">
			<div ref={containerRef} className="relative w-32 h-32 md:w-44 md:h-44 rounded-full" />
		</div>
	);
}
