import type { AnalysisJob, Answer, Catalog, Condition, Diet, DietPlan, Medicine, ModelHealth, PhotoReading } from "./types";
import { logger } from "../utils/logger";

const BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export interface FieldError {
  field: string;
  message: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly details: Record<string, unknown> = {},
    readonly requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }

  get fieldErrors(): FieldError[] {
    const errors = this.details.errors;
    return Array.isArray(errors) ? (errors as FieldError[]) : [];
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, init);
  } catch {
    logger.warn("Server not reachable");
    throw new ApiError("OpenHealth's server is not responding. Start the backend, then try again.", 0, "network_error");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const err = body?.error;
    // The id finds the same request in the server's logs. The path is left out because it can hold what was typed.
    logger.warn("Request failed", { status: response.status, code: err?.code, requestId: err?.request_id });
    throw new ApiError(
      err?.message ?? `Request failed (${response.status})`,
      response.status,
      err?.code ?? "http_error",
      err?.details ?? {},
      err?.request_id,
    );
  }
  return body as T;
}

interface Created {
  job: AnalysisJob;
}

const post = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

const path = (id: string) => `/analyses/${encodeURIComponent(id)}`;

export const api = {
  catalog: () => request<Catalog>("/catalog"),
  condition: (id: string) => request<Condition>(`/diseases/${encodeURIComponent(id)}`),
  monitoring: () => request<ModelHealth[]>("/monitoring"),

  analysis: (id: string) => request<AnalysisJob>(path(id)),
  analyses: (limit = 100) => request<AnalysisJob[]>(`/analyses?limit=${limit}`),
  frameUrl: (id: string, frame: number) => `${BASE}${path(id)}/frames/${frame}`,
  feedback: (id: string, diagnosis: "present" | "absent") => request<AnalysisJob>(`${path(id)}/feedback`, post({ diagnosis })),
  remove: (id: string) => request<null>(path(id), { method: "DELETE" }),

  analyzeStack: (diseaseId: string, files: File[]) => {
    const form = new FormData();
    form.append("disease_id", diseaseId);
    files.forEach((f) => form.append("files", f));
    return request<Created>("/analyses/stack", { method: "POST", body: form });
  },
  analyzeSample: (diseaseId: string, sample: string) => request<Created>("/analyses/sample", post({ disease_id: diseaseId, sample })),
  analyzeValues: (diseaseId: string, values: Record<string, number>) =>
    request<Created>("/analyses/tabular", post({ disease_id: diseaseId, values })),

  medicine: (name: string) => request<Medicine>(`/medicines?name=${encodeURIComponent(name)}`),
  medicineNames: (text: string) => request<string[]>(`/medicines/names?q=${encodeURIComponent(text)}`),
  readPack: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<PhotoReading>("/medicines/photo", { method: "POST", body: form });
  },
  ask: (question: string) => request<Answer>("/ask", post({ question })),
  diets: () => request<Diet[]>("/food"),
  diet: (id: string) => request<DietPlan>(`/food/${encodeURIComponent(id)}`),
};
