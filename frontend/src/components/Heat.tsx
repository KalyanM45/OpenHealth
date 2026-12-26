import { useEffect, useRef } from "react";

/** One pixel per part of the picture. The browser smooths it when it is stretched over the picture. */
export function Heat({ rows }: { rows: number[][] }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const ctx = canvas.current?.getContext("2d");
    if (!ctx) return;
    const pixels = ctx.createImageData(rows[0].length, rows.length);
    rows.flat().forEach((v, i) => pixels.data.set([255, 96, 20, 150 * v], i * 4));
    ctx.putImageData(pixels, 0, 0);
  }, [rows]);
  return <canvas ref={canvas} className="heat" width={rows[0].length} height={rows.length} aria-hidden="true" />;
}
