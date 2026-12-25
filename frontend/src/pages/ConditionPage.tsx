import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, api } from "../api/client";
import type { AnalysisJob, Condition } from "../api/types";
import { ScanIntake } from "../components/ScanIntake";
import { useBodyView } from "../components/Shell";
import { Loading, Notice } from "../components/ui";
import { ValueForm } from "../components/ValueForm";
import { useAsync } from "../hooks/useAsync";
import { trackRecord } from "../utils/format";

function Check({ condition }: { condition: Condition }) {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError>();
  useBodyView(condition.organ, condition.height);

  const submit = async (send: () => Promise<{ job: AnalysisJob }>) => {
    setBusy(true);
    setError(undefined);
    try {
      const { job } = await send();
      navigate(`/result/${job.id}`);
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError("Something went wrong. Please try again.", 0, "unknown"));
      setBusy(false);
    }
  };

  const model = condition.model;
  return (
    <div className="check">
      <h1>{condition.name}</h1>

      {!model && (
        <p>
          The model for this has not passed testing, so it is switched off. <Link to="/detect">Choose something else</Link>
        </p>
      )}
      {model && condition.modality === "tabular" && (
        <ValueForm
          condition={condition}
          busy={busy}
          serverErrors={error?.fieldErrors ?? []}
          onSubmit={(values) => submit(() => api.analyzeValues(condition.id, values))}
        />
      )}
      {model && condition.modality !== "tabular" && (
        <ScanIntake
          condition={condition}
          busy={busy}
          onFiles={(files) => submit(() => api.analyzeStack(condition.id, files))}
          onSample={(sample) => submit(() => api.analyzeSample(condition.id, sample))}
        />
      )}
      {error && (
        <p className="problem" role="alert">
          {error.message}
        </p>
      )}

      {model && (
        <p className="fine">
          {trackRecord(condition)} <Link to="/models">Limits</Link>
        </p>
      )}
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
  return data ? <Check key={data.id} condition={data} /> : <Loading />;
}
