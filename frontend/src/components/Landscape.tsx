import { useEffect, useRef } from "react";

// An engraved landscape for the workspace cover, independent of market data.
export default function Landscape() {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const element = canvas.current;
    if (!element) return;
    const draw = () => {
      const ctx = element.getContext("2d");
      if (!ctx) return;
      const { width, height } = element.getBoundingClientRect();
      if (!width || !height) return;
      const scale = Math.min(window.devicePixelRatio || 1, 2);
      element.width = width * scale;
      element.height = height * scale;
      ctx.scale(width * scale / 680, height * scale / 240);
      for (let row = 0; row < 67; row++) {
        const depth = row / 66;
        ctx.beginPath();
        for (let x = -45; x <= 730; x += 2) {
          const peak = 340 + 84 * Math.sin(depth * 3.1) + depth * 45;
          const ridge = Math.exp(-Math.pow((x - peak) / 113, 2));
          const shoulder = Math.exp(-Math.pow((x - 555 + depth * 55) / 79, 2));
          const ripple = 12 * Math.sin(x / 38 + depth * 7) + 4 * Math.sin(x / 14 + depth * 4);
          const y = 142 + depth * 128 - ridge * (116 + ripple) - shoulder * 64 + 12 * Math.sin(x / 80 + depth * 4);
          if (x === -45) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = `rgba(185,177,199,${0.22 + 0.38 * Math.sin(depth * Math.PI)})`;
        ctx.lineWidth = 0.95;
        ctx.stroke();
      }
    };
    const observer = new ResizeObserver(draw);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return <canvas className="landscape" ref={canvas} aria-hidden="true" />;
}
