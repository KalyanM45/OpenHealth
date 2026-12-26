import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type RefObject } from "react";
import type { Condition, Trace, TraceMark } from "../api/types";
import { at, pct } from "../utils/format";

const LINE = "#2ff0bd";
const MARK = "#ff5a3c";
const MINUTE = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** Sizes a canvas to its box and draws again whenever the box or `draw` changes. */
function useCanvas(canvas: RefObject<HTMLCanvasElement>, draw: (ctx: CanvasRenderingContext2D, w: number, h: number) => void) {
  const latest = useRef(draw);
  latest.current = draw;
  const paint = useRef(() => {});
  useEffect(() => {
    const el = canvas.current;
    const ctx = el?.getContext("2d");
    if (!el || !ctx) return;
    paint.current = () => {
      const { clientWidth: w, clientHeight: h } = el;
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      if (el.width !== Math.round(w * ratio) || el.height !== Math.round(h * ratio)) {
        el.width = Math.round(w * ratio);
        el.height = Math.round(h * ratio);
      }
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      ctx.clearRect(0, 0, w, h);
      latest.current(ctx, w, h);
    };
    const observer = new ResizeObserver(() => paint.current());
    observer.observe(el);
    return () => observer.disconnect();
  }, [canvas]);
  useEffect(() => paint.current());
}

function drawLine(ctx: CanvasRenderingContext2D, { points, rate, marks }: Trace, from: number, to: number, w: number, h: number, width: number) {
  const x = (s: number) => ((s - from) / (to - from)) * w;
  const y = (p: number) => h * (0.5 - Math.max(-1.25, Math.min(1.25, p)) * 0.36);
  const run = (a: number, b: number, color: string) => {
    ctx.beginPath();
    const last = Math.min(points.length - 1, Math.ceil(b * rate));
    for (let i = Math.max(0, Math.floor(a * rate)); i <= last; i++) ctx.lineTo(x(i / rate), y(points[i]));
    ctx.strokeStyle = color;
    ctx.stroke();
  };
  ctx.lineJoin = "round";
  ctx.lineWidth = width;
  run(from, to, LINE);
  for (const m of marks) if (m.end > from && m.start < to) run(Math.max(m.start, from), Math.min(m.end, to), MARK);
}

interface Props {
  trace: Trace;
  unit: Condition["unit"];
}

/** A recording as a strip of paper: a few seconds large, all of it small below, and everything that was marked in red. */
export function TraceViewer({ trace, unit }: Props) {
  const { seconds, marks } = trace;
  const strip = useRef<HTMLCanvasElement>(null);
  const whole = useRef<HTMLCanvasElement>(null);
  const [span, setSpan] = useState(8);
  const shown = Math.min(span, seconds);
  const latest = seconds - shown;
  const within = (s: number) => Math.min(latest, Math.max(0, s));
  const [start, setStart] = useState(() => within((marks[0]?.start ?? 0) - 2));
  const [playing, setPlaying] = useState(false);
  const from = within(start);
  const held = useRef<{ x: number; start: number }>();

  useEffect(() => {
    const el = strip.current;
    if (!el) return;
    const observer = new ResizeObserver(([e]) => setSpan(e.contentRect.width < 600 ? 4 : 8));
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!playing) return;
    let frame = 0;
    let before = performance.now();
    const step = (now: number) => {
      const passed = (now - before) / 1000;
      before = now;
      setStart((s) => (s >= latest ? 0 : s + passed));
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [playing, latest]);

  useCanvas(strip, (ctx, w, h) => {
    // The paper of an ECG: a line every fifth of a second, a stronger one every second.
    const x = (s: number) => ((s - from) / shown) * w;
    for (let i = Math.ceil(from * 5); i <= (from + shown) * 5; i++) {
      ctx.fillStyle = i % 5 ? "rgb(255 255 255 / 0.05)" : "rgb(255 255 255 / 0.13)";
      ctx.fillRect(Math.round(x(i / 5)), 0, 1, h);
    }
    const square = w / shown / 5;
    for (let y = (h / 2) % square; y < h; y += square) {
      ctx.fillStyle = "rgb(255 255 255 / 0.05)";
      ctx.fillRect(0, Math.round(y), w, 1);
    }
    ctx.fillStyle = "rgb(255 90 60 / 0.14)";
    for (const m of marks) if (m.end > from && m.start < from + shown) ctx.fillRect(x(m.start), 0, x(m.end) - x(m.start), h);
    drawLine(ctx, trace, from, from + shown, w, h, 2);
  });
  useCanvas(whole, (ctx, w, h) => {
    drawLine(ctx, trace, 0, seconds, w, h, 1);
  });

  const go = (s: number) => {
    setPlaying(false);
    setStart(within(s));
  };
  const seek = (e: PointerEvent<HTMLElement>) => {
    if (e.type === "pointerdown") e.currentTarget.setPointerCapture(e.pointerId);
    if (e.type === "pointermove" && !e.buttons) return;
    const box = e.currentTarget.getBoundingClientRect();
    go(((e.clientX - box.left) / box.width) * seconds - shown / 2);
  };
  const pull = (e: PointerEvent<HTMLCanvasElement>) => {
    if (e.type === "pointerdown") {
      e.currentTarget.setPointerCapture(e.pointerId);
      held.current = { x: e.clientX, start: from };
      setPlaying(false);
    }
    if (!e.buttons || !held.current) return;
    setStart(within(held.current.start - ((e.clientX - held.current.x) / e.currentTarget.clientWidth) * shown));
  };
  const keys = (e: KeyboardEvent) => {
    const by = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 10, PageDown: -10, Home: -seconds, End: seconds }[e.key];
    if (by === undefined) return;
    e.preventDefault();
    go(from + by);
  };
  /** The first mark that is not on the strip yet, or the first one again. */
  const middle = (m: TraceMark) => (m.start + m.end) / 2;
  const next = () => {
    const mark = marks.find((m) => m.end > from + shown + 0.01) ?? marks[0];
    go(middle(mark) - shown / 2);
  };
  const visible = marks.filter((m) => m.end > from && m.start < from + shown);
  // Neighbours of the same kind share one name.
  const named = visible.filter((m, i) => m.kind !== visible[i - 1]?.kind);

  return (
    <div className="viewer trace">
      <figure className="strip">
        <canvas
          ref={strip}
          role="img"
          aria-label={`${MINUTE(from)} to ${MINUTE(from + shown)}, ${visible.length} marked`}
          onPointerDown={pull}
          onPointerMove={pull}
        />
        {named.map((m) => (
          <span key={m.start} className="tag" style={{ left: at((Math.max(from, m.start) - from) / shown) }} title={`${m.kind}, ${pct(m.score)}`}>
            {m.kind}
          </span>
        ))}
      </figure>
      <div className="controls">
        <button type="button" onClick={() => setPlaying((p) => !p)}>
          {playing ? "Pause" : "Play"}
        </button>
        {marks.length > 1 && (
          <button type="button" onClick={next}>
            Next mark
          </button>
        )}
        <div
          className="whole"
          role="slider"
          tabIndex={0}
          aria-label="Place in the recording"
          aria-valuemin={0}
          aria-valuemax={Math.round(latest)}
          aria-valuenow={Math.round(from)}
          aria-valuetext={`${MINUTE(from)} of ${MINUTE(seconds)}, ${visible.length} ${unit}s marked here`}
          onPointerDown={seek}
          onPointerMove={seek}
          onKeyDown={keys}
        >
          <canvas ref={whole} aria-hidden="true" />
          <i style={{ left: at(from / seconds), width: at(shown / seconds) }} />
        </div>
        <span className="place">
          {MINUTE(from)} / {MINUTE(seconds)}
        </span>
      </div>
    </div>
  );
}

/** The first seconds of a recording, for the list of past results. */
export function Glimpse({ trace }: { trace: Trace }) {
  const points = trace.points.slice(0, 3 * trace.rate);
  return (
    <svg viewBox="0 0 100 100" aria-hidden="true">
      <polyline
        points={points.map((p, i) => `${((i / points.length) * 100).toFixed(1)},${(50 - Math.max(-1.2, Math.min(1.2, p)) * 34).toFixed(1)}`).join(" ")}
        fill="none"
        stroke={LINE}
        strokeWidth="1.2"
      />
    </svg>
  );
}
