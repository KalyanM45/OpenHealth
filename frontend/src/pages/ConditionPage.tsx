import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { ApiError, api } from "../api/client";
import type { AnalysisJob, Condition } from "../api/types";
import { SideChat } from "../components/Chat";
import { Reading, morph, type Shot } from "../components/Films";
import { ScanIntake } from "../components/ScanIntake";
import { useBodyView } from "../components/Shell";
import { Stage } from "../components/Stage";
import { Loading, Notice } from "../components/ui";
import { ValueForm } from "../components/ValueForm";
import { useAsync } from "../hooks/useAsync";

const Chat = ({ condition }: { condition: Condition }) => (
  <SideChat
    context={{ kind: "check", id: condition.id }}
    title="Ask about this check"
    starters={[
      condition.modality === "tabular" ? "Where do I find these values?" : "What can I upload?",
      "How good is it?",
      `What is ${condition.name.toLowerCase()}?`,
    ]}
  />
);

const problem = (e: unknown) => (e instanceof ApiError ? e : new ApiError("Something went wrong. Please try again.", 0, "unknown"));

function Values({ condition }: { condition: Condition }) {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError>();
  useBodyView(condition.organ, condition.height);

  const submit = async (values: Record<string, number>) => {
    setBusy(true);
    setError(undefined);
    try {
      navigate(`/result/${(await api.analyzeValues(condition.id, values)).job.id}`);
    } catch (e) {
      setError(problem(e));
      setBusy(false);
    }
  };
  return (
    <div className="check beside">
      <h1>{condition.name}</h1>
      {condition.image_hint && <p>{condition.image_hint}</p>}
      <Chat condition={condition} />
      <ValueForm condition={condition} busy={busy} serverErrors={error?.fieldErrors ?? []} onSubmit={submit} />
      {error && (
        <p className="problem" role="alert">
          {error.message}
        </p>
      )}
    </div>
  );
}

function Scan({ condition }: { condition: Condition }) {
  const navigate = useNavigate();
  /** An example that was already chosen on the page before. */
  const chosen = useRef((useLocation().state as { sample?: string; shot?: Shot } | null) ?? undefined);
  const [reading, setReading] = useState<{ shot?: Shot; sample?: string }>();
  const [peek, setPeek] = useState<Shot>();
  const [error, setError] = useState<ApiError>();

  const run = useCallback(
    async (send: () => Promise<{ job: AnalysisJob }>, shot?: Shot, sample?: string) => {
      setError(undefined);
      morph(() => setReading({ shot, sample }));
      try {
        navigate(`/result/${(await send()).job.id}`, { state: { shot, sample } });
      } catch (e) {
        setError(problem(e));
        setReading(undefined);
      }
    },
    [navigate],
  );
  const onSample = useCallback((sample: string, shot?: Shot) => run(() => api.analyzeSample(condition.id, sample), shot, sample), [run, condition.id]);

  const onFiles = (files: File[]) => {
    const picture = files.find((f) => /^image\/(png|jpeg|webp|gif|bmp)$/.test(f.type));
    void run(() => api.analyzeStack(condition.id, files), picture && { src: URL.createObjectURL(picture), frames: 1, at: 0 });
  };

  useEffect(() => {
    const { sample, shot } = chosen.current ?? {};
    chosen.current = undefined;
    if (sample) void onSample(sample, shot);
  }, [onSample]);

  return (
    <div className="check">
      <h1 className="sr-only">{condition.name}</h1>
      <Stage condition={condition} current={reading?.sample} busy={!!reading} onSample={onSample} onPeek={setPeek}>
        {reading ? <Reading shot={reading.shot} /> : <ScanIntake condition={condition} peek={peek} onFiles={onFiles} />}
      </Stage>
      {error && (
        <p className="problem" role="alert">
          {error.message}
        </p>
      )}
      {!reading && <Chat condition={condition} />}
    </div>
  );
}

export function ConditionPage() {
  const { id = "" } = useParams();
  const { data, error } = useAsync(() => api.condition(id), [id]);
  if (error)
    return (
      <Notice title={error.status === 404 ? "This condition is not covered" : "This could not be loaded"}>
        <p>{error.message}</p>
        <Link to="/detect">All conditions</Link>
      </Notice>
    );
  if (!data) return <Loading />;
  if (!data.model)
    return (
      <Notice title={data.name}>
        <p>Planned.</p>
        <Link to="/detect">All conditions</Link>
      </Notice>
    );
  return data.modality === "tabular" ? <Values key={data.id} condition={data} /> : <Scan key={data.id} condition={data} />;
}
