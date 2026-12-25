import type { Condition, Insight, Modality } from "../api/types";

/** Never rounds an imperfect score up to 100%. */
export const pct = (p: number) => (p < 1 && p >= 0.995 ? "over 99%" : `${Math.round(p * 100)}%`);

/** A fraction as a CSS length. */
export const at = (p: number) => `${(p * 100).toFixed(2)}%`;

export const MODALITY: Record<Modality, string> = { stack: "Video or scan series", image: "Image", tabular: "Clinical values" };

export const URGENCY: Record<Insight["urgency"], string> = {
  routine: "No rush. Mention it at your next visit.",
  soon: "Book an appointment soon.",
  urgent: "Get this reviewed promptly.",
  emergency: "Seek care today.",
};

export function when(iso: string): string {
  const date = new Date(iso);
  const sameDay = date.toDateString() === new Date().toDateString();
  return date.toLocaleString(undefined, sameDay ? { timeStyle: "short" } : { dateStyle: "medium", timeStyle: "short" });
}

/** What the tests showed, in a sentence a patient could repeat. */
export function trackRecord({ model, modality }: Condition): string {
  if (!model) return "";
  const m = model.metrics;
  if (modality === "stack") {
    return `It marked the tumour in ${pct(m.patients_found)} of patients it had never seen, and ${pct(m.sensitivity)} of the slices that showed one.`;
  }
  return `In testing it caught ${pct(m.sensitivity)} of people with the condition and correctly cleared ${pct(m.specificity)} of those without it.`;
}
