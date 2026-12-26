import type { AnalysisJob, Catalog, Condition, ModelCard, Prediction } from "../api/types";

const model: ModelCard = {
  version: "abc1234567",
  algorithm: "logistic_regression",
  trained_at: "2026-12-01T00:00:00Z",
  threshold: 0.2,
  method: "Nested 5-fold cross-validation",
  metrics: { sensitivity: 0.89, specificity: 0.65, patients_found: 0.96 },
  ci95: { sensitivity: [0.84, 0.94], specificity: [0.58, 0.72], patients_found: [0.8, 1] },
  data_title: "Test data",
  data_url: "https://example.org",
  people: 303,
  population: "303 patients",
  caveats: ["Small sample."],
};

const classes: Condition["classes"] = [
  { key: "clear", name: "No sign", severity: "none", is_normal: true },
  { key: "found", name: "Found", severity: "high", is_normal: false },
];

export const heart: Condition = {
  id: "heart-disease",
  name: "Coronary heart disease",
  organ: "Heart",
  height: 0.27,
  modality: "tabular",
  description: "Estimates risk.",
  image_hint: null,
  unit: "slice",
  finding: null,
  classes,
  features: [
    { name: "age", label: "Age", group: "About you", unit: "years", min: 1, max: 100, step: 1, default: 54, help: null, options: null },
    {
      name: "sex",
      label: "Sex",
      group: "About you",
      unit: null,
      min: null,
      max: null,
      step: 1,
      default: 1,
      help: null,
      options: [
        { value: 0, label: "Female" },
        { value: 1, label: "Male" },
      ],
    },
  ],
  model,
  samples: [],
  typical: { age: [45, 61] },
};

export const brain: Condition = {
  ...heart,
  id: "brain-tumor",
  name: "Brain tumour",
  organ: "Brain",
  height: 0.04,
  modality: "stack",
  image_hint: "An MRI",
  unit: "slice",
  finding: "Tumour",
  features: [],
  samples: ["patient-1"],
  typical: {},
};

export const bowel: Condition = { ...brain, id: "bowel-polyp", name: "Bowel polyp", organ: "Bowel", unit: "frame", finding: "Suspected polyp" };
export const rhythm: Condition = { ...brain, id: "arrhythmia", name: "Heart rhythm", organ: "Heart", modality: "signal", unit: "beat", finding: null };
export const lump: Condition = { ...brain, id: "breast-lump", name: "Breast lump", organ: "Breast", modality: "image", unit: "image", finding: "Lump" };

export const catalog: Catalog = {
  ready: [brain, heart],
  planned: [{ id: "kidney-stone", name: "Kidney stone", organ: "Kidney", height: 0.4, modality: "image", source: "CT images" }],
};

export function job(condition: Condition, prediction: Partial<Prediction>): AnalysisJob {
  return {
    id: "job1",
    disease_id: condition.id,
    disease_name: condition.name,
    status: "succeeded",
    stage: "done",
    created_at: "2026-12-20T10:00:00Z",
    input_summary: {},
    error: null,
    feedback: null,
    result: {
      prediction: {
        label: classes[1],
        score: 0.62,
        threshold: 0.2,
        model_version: "abc1234567",
        inference_ms: 3,
        contributions: [],
        tracks: [],
        frames: null,
        kinds: [],
        heat: [],
        ...prediction,
      },
      insights: {
        source: "knowledge_base",
        disclaimer: "Not a medical device.",
        insight: {
          headline: "Something was found",
          summary: "Summary.",
          urgency: "soon",
          specialist: "Cardiologist",
          key_facts: [],
          next_steps: ["See a doctor"],
          treatment_options: [],
          lifestyle: [],
          diet_recommended: [],
          diet_avoid: [],
          warning_signs: ["Chest pain"],
          questions_for_doctor: [],
        },
      },
    },
  };
}
