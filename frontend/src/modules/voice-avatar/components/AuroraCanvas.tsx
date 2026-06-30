import p5 from "p5";
import { useEffect, useRef } from "react";

interface AuroraCanvasProps {
	volume: number;
	className?: string;
}

const AURORA_R = 199;
const AURORA_G = 207;
const AURORA_B = 161;

export function AuroraCanvas({ volume, className }: AuroraCanvasProps) {
	const containerRef = useRef<HTMLDivElement | null>(null);
	const p5Ref = useRef<p5 | null>(null);
	const volumeRef = useRef(0);
	const targetVolumeRef = useRef(0);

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

				// WEBGL mode: (0,0) is already the canvas center — no translate needed
				const w = p.width;
				const h = p.height;
				const baseRadius = Math.min(w, h) * 0.32;
				const audioScale = 1 + vol * 0.45;

				p.clear();
				p.noStroke();

				// Outer ring
				const outerRingRadius = baseRadius * 1.4 * audioScale;

				p.push();
				p.stroke(AURORA_R, AURORA_G, AURORA_B, 128);
				p.strokeWeight(1.5);
				p.noFill();
				p.ellipse(0, 0, outerRingRadius * 2, outerRingRadius * 2);

				p.stroke(AURORA_R, AURORA_G, AURORA_B, 64);
				p.strokeWeight(1);
				p.ellipse(0, 0, outerRingRadius * 2.3, outerRingRadius * 2.3);

				p.pop();

				// Halo
				const haloRadius = baseRadius * 1.2 * audioScale;

				p.push();
				p.noStroke();
				p.fill(AURORA_R, AURORA_G, AURORA_B, 30);
				p.ellipse(0, 0, haloRadius * 2, haloRadius * 2);
				p.pop();

				// Main orb
				const orbRadius = baseRadius * audioScale;

				p.push();
				p.noStroke();

				for (let i = 5; i >= 1; i--) {
					p.fill(AURORA_R, AURORA_G, AURORA_B, 15 - i * 2);
					p.ellipse(0, 0, (orbRadius + i * 8) * 2, (orbRadius + i * 8) * 2);
				}

				p.fill(AURORA_R, AURORA_G, AURORA_B, 200);
				p.ellipse(0, 0, orbRadius * 2, orbRadius * 2);

				p.fill(AURORA_R + 20, AURORA_G + 20, AURORA_B + 20, 150);
				p.ellipse(0, 0, orbRadius * 1.4, orbRadius * 1.4);

				p.fill(AURORA_R + 40, AURORA_G + 40, AURORA_B + 40, 100);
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

			// Remove orphaned default P2D canvas p5 creates before setup()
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
			<div ref={containerRef} className="relative w-full h-full" />
		</div>
	);
}
