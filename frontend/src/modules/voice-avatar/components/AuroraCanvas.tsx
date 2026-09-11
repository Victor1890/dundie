import { useEffect, useRef } from "react";

interface AuroraCanvasProps {
  volume: number;
  color?: string;
  className?: string;
  label?: string;
}

type RGB = [number, number, number];

function resolveColor(variable: string): RGB {
  const el = document.createElement("span");

  el.style.color = `var(${variable})`;
  el.style.position = "absolute";
  el.style.visibility = "hidden";

  document.body.appendChild(el);

  const raw = getComputedStyle(el).color;

  el.remove();

  const values = raw.match(/\d+/g);

  return values
    ? [Number(values[0]), Number(values[1]), Number(values[2])]
    : [160, 156, 146];
}

export function AuroraCanvas({
  volume,
  color = "--avatar-accent",
  className,
  label,
}: AuroraCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const animationFrameRef = useRef<number | null>(null);

  const volumeRef = useRef(0);
  const targetVolumeRef = useRef(volume);

  const colorRef = useRef<RGB>(resolveColor(color));

  useEffect(() => {
    targetVolumeRef.current = volume;
  }, [volume]);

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
      volumeRef.current += (targetVolumeRef.current - volumeRef.current) * 0.15;

      const volume = volumeRef.current;

      const [r, g, b] = colorRef.current;

      /*
       * IMPORTANT:
       *
       * Everything is calculated from the CSS size of
       * the actual canvas.
       */
      const baseRadius = Math.min(width, height) * 0.25;

      const audioScale = 1 + volume * 0.25;

      const orbRadius = baseRadius * audioScale;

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

      context.arc(centerX, centerY, orbRadius, 0, Math.PI * 2);

      context.fillStyle = `rgba(${r}, ${g}, ${b}, 0.78)`;

      context.fill();

      /*
       * =========================
       * INNER HIGHLIGHT
       * =========================
       */

      context.beginPath();

      context.arc(centerX, centerY, orbRadius * 0.7, 0, Math.PI * 2);

      context.fillStyle = `rgba(
					${Math.min(r + 20, 255)},
					${Math.min(g + 20, 255)},
					${Math.min(b + 20, 255)},
					0.58
				)`;

      context.fill();

      /*
       * Smaller center highlight.
       */
      context.beginPath();

      context.arc(centerX, centerY, orbRadius * 0.4, 0, Math.PI * 2);

      context.fillStyle = `rgba(
					${Math.min(r + 40, 255)},
					${Math.min(g + 40, 255)},
					${Math.min(b + 40, 255)},
					0.38
				)`;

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
      <canvas
        ref={canvasRef}
        className="block w-full h-full"
        role="img"
        aria-label={label}
      />
    </div>
  );
}
