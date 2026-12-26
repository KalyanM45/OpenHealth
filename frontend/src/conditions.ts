import type { Catalog, Condition, PlannedCondition } from "./api/types";
import { MODALITY } from "./utils/format";

export type Entry = Condition | PlannedCondition;

/** Has a model that passed its tests. */
export const isReady = (e: Entry): e is Condition => "model" in e && e.model !== null;

/** Every condition, from head to toe. */
export const headToToe = (catalog: Catalog): Entry[] => [...catalog.ready, ...catalog.planned].sort((a, b) => a.height - b.height);

/** Body areas for browsing. An organ missing here lands under "Other", so new conditions always show. */
const AREAS: [name: string, organs: string[]][] = [
  ["Brain and nerves", ["Brain", "Nervous system"]],
  ["Eyes, ears, mouth and throat", ["Eyes", "Ears", "Teeth", "Throat"]],
  ["Heart and blood", ["Heart", "Blood"]],
  ["Lungs", ["Lungs"]],
  ["Hormones", ["Thyroid", "Pancreas"]],
  ["Digestion", ["Liver", "Stomach", "Bowel", "Appendix"]],
  ["Breast and womb", ["Breast", "Ovaries", "Womb", "Cervix"]],
  ["Kidneys and prostate", ["Kidneys", "Bladder", "Prostate"]],
  ["Bones and joints", ["Spine", "Bones", "Knees", "Feet"]],
  ["Skin, hair and nails", ["Skin", "Scalp", "Nails"]],
];

export function byArea(entries: Entry[]): { name: string; entries: Entry[] }[] {
  const known = new Set(AREAS.flatMap(([, organs]) => organs));
  const other = [...new Set(entries.map((e) => e.organ).filter((o) => !known.has(o)))];
  return [...AREAS, ["Other", other] as [string, string[]]]
    .map(([name, organs]) => ({
      name,
      entries: entries.filter((e) => organs.includes(e.organ)).sort((a, b) => Number(isReady(b)) - Number(isReady(a))),
    }))
    .filter((area) => area.entries.length > 0);
}

/** What a person needs to have at hand, in a few words. */
const NEEDS: Record<string, string> = {
  "brain-tumor": "MRI scan",
  "brain-bleed": "Head CT scan",
  "multiple-sclerosis": "MRI scan",
  "covid-ct": "Chest CT scan",
  "liver-tumour": "Abdominal CT scan",
  "kidney-tumour": "Abdominal CT scan",
  "bowel-polyp": "Colonoscopy video",
  arrhythmia: "ECG recording",
  epilepsy: "EEG recording",
  "breast-lump": "Ultrasound",
  "knee-arthritis": "X-ray",
  pneumonia: "Chest X-ray",
  malaria: "Microscope image",
  skin: "Close-up skin photo",
  retina: "Photo of the retina",
  leukaemia: "Microscope image",
  mpox: "Photo of the rash",
  "foot-ulcer": "Close-up photo",
  nails: "Close-up photo",
  anaemia: "Photo of the inner eyelid",
  "ear-infection": "Otoscope photo",
  dental: "Dental X-ray",
  "sore-throat": "Photo of the throat",
  "thyroid-nodule": "Ultrasound",
  tuberculosis: "Chest X-ray",
  "kidney-stone": "CT slice",
  cervical: "Microscope image",
  "sickle-cell": "Microscope image",
  fracture: "X-ray",
  "breast-cancer": "Lab report of a needle sample",
  diabetes: "Blood test and body measurements",
  "heart-disease": "Heart examination results",
  "hepatitis-c": "Blood test",
  "liver-disease": "Blood test",
  "thyroid-function": "Hormone blood test",
  spine: "Angles measured on an X-ray",
  parkinsons: "Voice measurements",
  "kidney-disease": "Blood and urine test",
  "stroke-risk": "Age, blood pressure and habits",
  appendicitis: "Examination and blood test",
  "fetal-health": "CTG report",
  "maternal-risk": "Six simple measurements",
  sepsis: "Monitor and blood test",
  pcos: "Symptoms and one blood test",
};
export const needs = (e: Entry) => NEEDS[e.id] ?? MODALITY[e.modality];

/** Everyday words people type, by organ or by condition. */
const WORDS: Record<string, string> = {
  Scalp: "hair bald head",
  Brain: "head headache",
  "Nervous system": "nerves shaking tremor",
  Eyes: "eye sight vision blind",
  Ears: "ear hearing",
  Teeth: "tooth mouth gum dentist",
  Throat: "neck swallow",
  Thyroid: "neck hormones gland",
  Lungs: "chest cough breath breathing",
  Heart: "chest cardiac",
  Breast: "chest",
  Kidneys: "urine pee",
  Spine: "back disc",
  Bowel: "gut belly stomach colon intestine",
  Appendix: "belly stomach",
  Womb: "pregnant baby uterus",
  Ovaries: "period hormones",
  Skin: "rash mole spot itch itchy",
  Knees: "joints leg",
  Bones: "broken arm leg",
  Feet: "foot toe leg",
  Nails: "toe finger fungus",
  diabetes: "sugar glucose",
  "hepatitis-c": "virus",
  arrhythmia: "ecg ekg palpitations pulse arrhythmia skipped beat",
  epilepsy: "eeg epilepsy fit convulsion",
  "thyroid-function": "tired tsh",
  "knee-arthritis": "osteoarthritis",
  spine: "slipped",
};
const FILLER = new Set("a an and any bad can check do for have hurt hurts i in is it it's low high my of on or pain painful problem problems sick sore the test to with".split(" "));
const words = (text: string) => text.toLowerCase().split(/[^a-z0-9'-]+/).filter(Boolean);

/** Conditions that fit what was typed: every word that means something has to match. */
export function matching<T extends Entry>(entries: T[], text: string): T[] {
  const typed = words(text);
  const telling = typed.filter((w) => !FILLER.has(w));
  const asked = telling.length ? telling : typed;
  if (!asked.length) return [];
  return entries.filter((e) => {
    const known = words(`${e.name} ${e.organ} ${WORDS[e.organ] ?? ""} ${WORDS[e.id] ?? ""}`);
    return asked.every((w) => known.some((k) => k.startsWith(w)));
  });
}
