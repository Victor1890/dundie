import p5 from "p5";
import { useEffect, useRef } from "react";

interface AuroraCanvasProps {
	volume: number;
	color?: string;
	className?: string;
	label?: string;
}

function resolveColor(variable: string): [number, number, number] {
	const el = document.createElement("span");
	el.style.color = `var(${variable})`;
	el.style.position = "absolute";
	el.style.visibility = "hidden";
	document.body.appendChild(el);
	const raw = getComputedStyle(el).color;
	document.body.removeChild(el);
	const m = raw.match(/\d+/g);
	return m ? [Number(m[0]), Number(m[1]), Number(m[2])] : [160, 156, 146];
}

export function AuroraCanvas({ volume, color = "--avatar-accent", className, label }: AuroraCanvasProps) {
	const containerRef = useRef<HTMLDivElement | null>(null);
	const p5Ref = useRef<p5 | null>(null);
	const volumeRef = useRef(0);
	const targetVolumeRef = useRef(0);
	const colorRgbRef = useRef<[number, number, number]>(resolveColor(color));

	useEffect(() => {
		colorRgbRef.current = resolveColor(color);
	}, [color]);

	useEffect(() => {
		targetVolumeRef.current = volume;
	}, [volume]);

	useEffect(() => {
		const container = containerRef.current;
		if (!container) return;

		const { width, height } = container.getBoundingClientRect();
		const canvasW = Math.round(width * 1.56);
		const canvasH = Math.round(height * 1.56);

		const sketch = (p: p5) => {
			p.setup = () => {
				p.createCanvas(canvasW, canvasH, p.WEBGL);
			};

			p.windowResized = () => {
				const { width: w, height: h } = container.getBoundingClientRect();
				p.resizeCanvas(Math.round(w * 1.56), Math.round(h * 1.56));
			};

			p.draw = () => {
				volumeRef.current += (targetVolumeRef.current - volumeRef.current) * 0.15;
				const vol = volumeRef.current;

				const w = p.width;
				const h = p.height;
				const baseRadius = Math.min(w, h) * 0.32;
				const audioScale = 1 + vol * 0.45;

				const [r, g, b] = colorRgbRef.current;

				p.clear();
				p.noStroke();

				const outerRingRadius = baseRadius * 1.4 * audioScale;

				p.push();
				p.stroke(r, g, b, 128);
				p.strokeWeight(1.5);
				p.noFill();
				p.ellipse(0, 0, outerRingRadius * 2, outerRingRadius * 2);

				p.stroke(r, g, b, 64);
				p.strokeWeight(1);
				p.ellipse(0, 0, outerRingRadius * 2.3, outerRingRadius * 2.3);
				p.pop();

				const haloRadius = baseRadius * 1.2 * audioScale;

				p.push();
				p.noStroke();
				p.fill(r, g, b, 30);
				p.ellipse(0, 0, haloRadius * 2, haloRadius * 2);
				p.pop();

				const orbRadius = baseRadius * audioScale;

				p.push();
				p.noStroke();

				for (let i = 5; i >= 1; i--) {
					p.fill(r, g, b, 15 - i * 2);
					p.ellipse(0, 0, (orbRadius + i * 8) * 2, (orbRadius + i * 8) * 2);
				}

				p.fill(r, g, b, 200);
				p.ellipse(0, 0, orbRadius * 2, orbRadius * 2);

				p.fill(r + 20, g + 20, b + 20, 150);
				p.ellipse(0, 0, orbRadius * 1.4, orbRadius * 1.4);

				p.fill(r + 40, g + 40, b + 40, 100);
				p.ellipse(0, 0, orbRadius * 0.8, orbRadius * 0.8);

				p.pop();
			};
		};

		p5Ref.current = new p5(sketch, container);

		const positionCanvas = () => {
			const canvases = container.querySelectorAll("canvas");
			if (canvases.length === 0) {
				requestAnimationFrame(positionCanvas);
				return;
			}

			for (let i = 1; i < canvases.length; i++) {
				canvases[i].remove();
			}

			const canvas = canvases[0];
			if (canvas.dataset.positioned) return;
			canvas.dataset.positioned = "true";

			Object.assign(canvas.style, {
				position: "relative",
				left: "-28%",
				top: "-28%",
			});
			container.style.overflow = "visible";
		};
		requestAnimationFrame(positionCanvas);

		return () => {
			p5Ref.current?.remove();
			p5Ref.current = null;
		};
	}, []);

	return (
		<div className={className}>
			<div ref={containerRef} className="relative w-full h-full" role="img" aria-label={label} />
		</div>
	);
}
