import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from "react";
import { api } from "../api/client";
import type { AnalysisJob, FindingTrack, FrameBox } from "../api/types";
import { at, pct } from "../utils/format";

const FPS = 12;
const MARK = "#ff5a3c";

function useFrames(jobId: string, count: number) {
  const images = useRef<(HTMLImageElement | undefined)[]>([]);
  const [loaded, setLoaded] = useState(0);
  useEffect(() => {
    let live = true;
    images.current = [];
    setLoaded(0);
    for (let i = 0; i < count; i++) {
      const image = new Image();
      image.onload = () => {
        if (!live) return;
        images.current[i] = image;
        setLoaded((n) => n + 1);
      };
      image.src = api.frameUrl(jobId, i);
    }
    return () => {
      live = false;
    };
  }, [jobId, count]);
  return { images, loaded };
}

/** Every frame laid in a tilted pile and lit from behind, so the scan reads as one see-through solid. */
function drawPile(ctx: CanvasRenderingContext2D, w: number, h: number, images: (HTMLImageElement | undefined)[], count: number, aspect: number, tracks: FindingTrack[], frame: number) {
  ctx.globalCompositeOperation = "source-over";
  ctx.fillStyle = "#05090c";
  ctx.fillRect(0, 0, w, h);
  const width = Math.min(w * 0.72, 340);
  const depth = (width / aspect) * 0.34;
  const lean = width * 0.1;
  const usable = h - depth - 40;
  const left = (w - width - lean) / 2;
  const yOf = (i: number) => 20 + usable * (1 - (count === 1 ? 0.5 : i / (count - 1))); // first slice at the bottom
  const place = (i: number) => ctx.transform(width, 0, -lean, depth, left + lean, yOf(i));

  ctx.globalCompositeOperation = "screen";
  for (let i = 0; i < count; i++) {
    const image = images[i];
    if (!image || i === frame) continue;
    ctx.save();
    place(i);
    ctx.globalAlpha = Math.min(0.5, 5 / count);
    ctx.drawImage(image, 0, 0, 1, 1);
    ctx.restore();
  }
  ctx.globalCompositeOperation = "source-over";

  const boxAt = (i: number, [x1, y1, x2, y2]: FrameBox["box"], strong: boolean) => {
    ctx.save();
    place(i);
    ctx.beginPath();
    ctx.rect(x1, y1, x2 - x1, y2 - y1);
    ctx.restore();
    ctx.strokeStyle = MARK;
    ctx.globalAlpha = strong ? 1 : 0.55;
    ctx.lineWidth = strong ? 2.5 : 1;
    ctx.stroke();
    ctx.globalAlpha = 1;
  };
  const boxes = tracks.flatMap((t) => t.boxes);
  boxes.filter((b) => b.frame < frame).forEach((b) => boxAt(b.frame, b.box, false));

  ctx.save();
  place(frame);
  ctx.globalAlpha = 0.92;
  const image = images[frame];
  if (image) ctx.drawImage(image, 0, 0, 1, 1);
  ctx.beginPath();
  ctx.rect(0, 0, 1, 1);
  ctx.restore();
  ctx.strokeStyle = "#dbe6ec";
  ctx.lineWidth = 1.25;
  ctx.stroke();

  boxes.filter((b) => b.frame === frame).forEach((b) => boxAt(b.frame, b.box, true));
  boxes.filter((b) => b.frame > frame).forEach((b) => boxAt(b.frame, b.box, false));
}

interface Props {
  job: AnalysisJob;
  frame: number;
  onFrame: (frame: number) => void;
}

export function ScanViewer({ job, frame, onFrame }: Props) {
  const { tracks, frames } = job.result!.prediction;
  const { count, width, height } = frames!;
  const { images, loaded } = useFrames(job.id, count);
  const [playing, setPlaying] = useState(false);
  const pile = useRef<HTMLCanvasElement>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  const shown = useMemo(() => tracks.flatMap((t) => t.boxes.filter((b) => b.frame === frame).map((b) => ({ ...b, id: t.id }))), [tracks, frame]);

  useEffect(() => {
    const observer = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }));
    observer.observe(pile.current!);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const el = pile.current!;
    const ctx = el.getContext("2d");
    if (!ctx || !size.w) return;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    el.width = size.w * ratio;
    el.height = size.h * ratio;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    drawPile(ctx, size.w, size.h, images.current, count, width / height, tracks, frame);
  }, [size, frame, loaded, images, count, width, height, tracks]);

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => onFrame((frame + 1) % count), 1000 / FPS);
    return () => clearInterval(timer);
  }, [playing, frame, count, onFrame]);

  const step = useCallback(
    (by: number) => {
      setPlaying(false);
      onFrame(Math.min(count - 1, Math.max(0, frame + by)));
    },
    [count, frame, onFrame],
  );

  const drag = (e: PointerEvent<HTMLCanvasElement>) => {
    if (e.type === "pointerdown") e.currentTarget.setPointerCapture(e.pointerId);
    if (e.type === "pointermove" && !e.buttons) return;
    const box = e.currentTarget.getBoundingClientRect();
    setPlaying(false);
    const t = 1 - (e.clientY - box.top - 40) / (box.height - 100);
    onFrame(Math.round(Math.min(1, Math.max(0, t)) * (count - 1)));
  };

  const keys = (e: KeyboardEvent) => {
    const by = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1, PageUp: 5, PageDown: -5, Home: -count, End: count }[e.key];
    if (by === undefined) return;
    e.preventDefault();
    step(by);
  };

  return (
    <div className="viewer">
      <figure className="slice">
        <div style={{ aspectRatio: `${width} / ${height}`, "--ratio": width / height } as CSSProperties}>
          <img src={api.frameUrl(job.id, frame)} alt={`Slice ${frame + 1} of ${count}${shown.length ? ", with a marked area" : ""}`} draggable={false} />
          {shown.map(({ id, box: [x1, y1, x2, y2], score }) => (
            <span
              key={id}
              className="mark"
              style={{ left: at(x1), top: at(y1), width: at(x2 - x1), height: at(y2 - y1) }}
              title={`Finding ${id}, ${pct(score)} strength on this slice`}
            >
              <b>{id}</b>
            </span>
          ))}
        </div>
      </figure>
      <div className="pile">
        <canvas
          ref={pile}
          role="slider"
          tabIndex={0}
          aria-label="Slice"
          aria-orientation="vertical"
          aria-valuemin={1}
          aria-valuemax={count}
          aria-valuenow={frame + 1}
          aria-valuetext={`Slice ${frame + 1} of ${count}${shown.length ? ", marked" : ""}`}
          onPointerDown={drag}
          onPointerMove={drag}
          onKeyDown={keys}
        />
        <p>
          <button type="button" onClick={() => setPlaying((p) => !p)}>
            {playing ? "Pause" : "Play"}
          </button>
          <span>
            Slice {frame + 1} of {count}
          </span>
        </p>
      </div>
    </div>
  );
}
