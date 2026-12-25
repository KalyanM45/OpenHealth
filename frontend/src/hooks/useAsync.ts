import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "../api/client";
import type { AnalysisJob } from "../api/types";

interface AsyncState<T> {
  data: T | undefined;
  error: ApiError | undefined;
  loading: boolean;
  reload: () => void;
}

export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]): AsyncState<T> {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<ApiError>();
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(undefined);
    fn()
      .then((d) => !cancelled && setData(d))
      .catch((e) => !cancelled && setError(e instanceof ApiError ? e : new ApiError(String(e), 0, "unknown")))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { data, error, loading, reload };
}

/** Polls an analysis job until it finishes, backing off gently while it waits. */
export function useJob(jobId: string | undefined) {
  const [job, setJob] = useState<AnalysisJob>();
  const [error, setError] = useState<ApiError>();
  const attempt = useRef(0);

  useEffect(() => {
    if (!jobId) return;
    let timer: ReturnType<typeof setTimeout>;
    let cancelled = false;
    attempt.current = 0;
    setJob(undefined);
    setError(undefined);

    const poll = async () => {
      try {
        const next = await api.analysis(jobId);
        if (cancelled) return;
        setJob(next);
        if (next.status === "succeeded" || next.status === "failed") return;
      } catch (e) {
        if (cancelled) return;
        if (e instanceof ApiError && e.status === 404) {
          setError(e);
          return;
        }
      }
      attempt.current += 1;
      timer = setTimeout(poll, Math.min(400 + attempt.current * 150, 2000));
    };
    poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [jobId]);

  return { job, error };
}
