import { useState, type PointerEvent } from "react";
import { flushSync } from "react-dom";
import { api } from "../api/client";
import type { Condition } from "../api/types";

/** A still of what is being read: one tile of a strip of square frames. */
export interface Shot {
  src: string;
  frames: number;
  at: number;
}

/** Lets a picture grow from where it lies into its next place, in browsers that can. */
export function morph(update: () => void) {
  const page = document as { startViewTransition?: (update: () => void) => unknown };
  if (!page.startViewTransition || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return update();
  page.startViewTransition(() => flushSync(update));
}

/** "video-2", the third example, becomes "C, video". */
export const sampleName = (sample: string, letter: string) => `${letter}, ${sample.replace(/-?\d*$/, "")}`;

export function Tile({ src, frames, at, onFrames }: Shot & { onFrames?: (n: number) => void }) {
  return (
    <img
      src={src}
      alt=""
      draggable={false}
      style={{ width: `${frames * 100}%`, transform: `translateX(${(-at / frames) * 100}%)` }}
      onLoad={(e) => onFrames?.(Math.max(1, Math.round(e.currentTarget.naturalWidth / e.currentTarget.naturalHeight)))}
    />
  );
}

/** One example: a small picture and its letter. Moving across it leafs through its frames. */
function Example({ condition, sample, letter, current, busy, onPick, onPeek }: Omit<ExamplesProps, "current"> & { sample: string; letter: string; current: boolean }) {
  const [frames, setFrames] = useState(1);
  const [over, setOver] = useState<number>();
  const middle = Math.floor(frames / 2);
  const src = api.sampleUrl(condition.id, sample);
  const leaf = (e: PointerEvent<HTMLElement>) => {
    if (e.pointerType !== "mouse") return;
    const box = e.currentTarget.getBoundingClientRect();
    const at = Math.min(frames - 1, Math.max(0, Math.floor(((e.clientX - box.left) / box.width) * frames)));
    if (at === over) return;
    setOver(at);
    onPeek?.({ src, frames, at });
  };
  const leave = () => {
    setOver(undefined);
    onPeek?.(undefined);
  };
  return (
    <button
      type="button"
      className="example"
      aria-label={sampleName(sample, letter)}
      aria-pressed={current}
      disabled={busy}
      onPointerMove={leaf}
      onPointerLeave={leave}
      onClick={() => onPick(sample, { src, frames, at: over ?? middle })}
    >
      <span>
        <Tile src={src} frames={frames} at={over ?? middle} onFrames={setFrames} />
      </span>
      {letter}
    </button>
  );
}

interface ExamplesProps {
  condition: Condition;
  current?: string;
  busy?: boolean;
  onPick: (sample: string, shot: Shot) => void;
  onPeek?: (shot?: Shot) => void;
}

export function Examples({ current, ...props }: ExamplesProps) {
  return (
    <div className="examples" role="group" aria-label="Examples">
      <span>Try an example</span>
      {props.condition.samples.map((s, i) => (
        <Example key={s} sample={s} letter={String.fromCharCode(65 + i)} current={s === current} {...props} />
      ))}
    </div>
  );
}

/** The scan line runs over the film until there is an answer. */
export function Reading({ shot }: { shot?: Shot }) {
  return (
    <div className="stage" role="status">
      <div className="stage-film reading">
        {shot && <Tile {...shot} />}
        <i />
      </div>
      <p className="sr-only">Reading</p>
    </div>
  );
}
