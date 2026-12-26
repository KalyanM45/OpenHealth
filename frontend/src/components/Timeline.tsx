import { type KeyboardEvent, type PointerEvent } from "react";
import type { FindingTrack } from "../api/types";
import { at } from "../utils/format";

interface Props {
  tracks: FindingTrack[];
  frame: number;
  count: number;
  marked: boolean;
  /** Slice or frame. */
  word: string;
  onSeek: (frame: number) => void;
}

/** One lane per finding, filled while it is on screen, under a shared playhead. */
export function Timeline({ tracks, frame, count, marked, word, onSeek }: Props) {
  const last = Math.max(count - 1, 1);

  const drag = (e: PointerEvent<HTMLDivElement>) => {
    if (e.type === "pointerdown") e.currentTarget.setPointerCapture(e.pointerId);
    if (e.type === "pointermove" && !e.buttons) return;
    const box = e.currentTarget.getBoundingClientRect();
    onSeek(Math.round(Math.min(1, Math.max(0, (e.clientX - box.left) / box.width)) * last));
  };

  const keys = (e: KeyboardEvent) => {
    const by = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 10, PageDown: -10, Home: -count, End: count }[e.key];
    if (by === undefined) return;
    e.preventDefault();
    onSeek(Math.min(count - 1, Math.max(0, frame + by)));
  };

  return (
    <div
      className="timeline"
      role="slider"
      tabIndex={0}
      aria-label={word}
      aria-valuemin={1}
      aria-valuemax={count}
      aria-valuenow={frame + 1}
      aria-valuetext={`${word} ${frame + 1} of ${count}${marked ? ", marked" : ""}`}
      onPointerDown={drag}
      onPointerMove={drag}
      onKeyDown={keys}
    >
      {(tracks.length ? tracks : [undefined]).map((t, lane) => (
        <span key={lane} className="lane">
          {t?.boxes.map((b) => <i key={b.frame} style={{ left: at(b.frame / count), width: at(1 / count), opacity: 0.35 + b.score * 0.65 }} />)}
        </span>
      ))}
      <span className="playhead" style={{ left: at(frame / last) }} />
    </div>
  );
}
