import type { Condition, Modality, Prediction } from "../api/types";

/** Never rounds an imperfect score up to 100%. */
export const pct = (p: number) => (p < 1 && p >= 0.995 ? "over 99%" : p > 0 && p < 0.005 ? "under 1%" : `${Math.round(p * 100)}%`);

/** Near the cut-off on the scale of odds. The same rule as Prediction.borderline in backend/app/domain/schemas.py. */
export function isClose({ score, threshold }: { score: number; threshold: number }): boolean {
  const odds = (p: number) => Math.log(p / (1 - p));
  const inside = (p: number) => Math.min(1 - 1e-6, Math.max(1e-6, p));
  return Math.abs(odds(inside(score)) - odds(inside(threshold))) < 0.5;
}

/** A fraction as a CSS length. */
export const at = (p: number) => `${(p * 100).toFixed(2)}%`;

export const MODALITY: Record<Modality, string> = { stack: "Video or scan series", image: "Image", tabular: "Clinical values", signal: "Recording" };

/** 1-based, for people. */
export const span = (unit: string, first: number, last: number) => (first === last ? `${unit} ${first + 1}` : `${unit}s ${first + 1} to ${last + 1}`);

export const UNIT: Record<Condition["unit"], string> = { slice: "Slice", frame: "Frame", image: "Image", beat: "Beat", second: "Second" };

/** The whole result in one line. `headline` is used where nothing was drawn on a picture. */
export function verdict({ label, tracks, frames, trace, kinds, score, threshold }: Prediction, { finding, name, unit }: Condition, headline: string): string {
  if (trace && label.is_normal) return trace.marked ? `${trace.marked} of ${trace.pieces} ${unit}s marked` : "Nothing found";
  if (trace) return headline;
  if (label.is_normal) return frames && !kinds?.length ? "Nothing found" : `No sign of ${name.toLowerCase()}`;
  // The share that raises the flag can be smaller than the largest one.
  if (kinds?.some((k) => k.share > kinds[0].share)) return `Could be ${kinds[0].name.toLowerCase()}`;
  if (!tracks.length) return isClose({ score, threshold }) ? `Borderline for ${name.toLowerCase()}` : headline;
  const what = finding ?? name;
  if (tracks.length > 1) return `${tracks.length} findings: ${what.toLowerCase()}`;
  return frames && frames.count > 1 ? `${what}, ${span(unit, tracks[0].first, tracks[0].last)}` : what;
}
