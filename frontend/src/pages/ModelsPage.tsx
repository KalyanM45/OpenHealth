import { useMemo, useState } from "react";
import { api } from "../api/client";
import type { Condition, ModelCard, ModelHealth } from "../api/types";
import { Loading, Notice } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { at, pct } from "../utils/format";

/** The other measures worth showing, when a model has them. */
const NAMES: Record<string, string> = {
  roc_auc: "ROC AUC",
  accuracy: "Accuracy",
  f1: "F1",
  ppv: "Precision",
  brier: "Brier score",
  patients_found: "Found, by patient",
  videos_found: "Found, by video",
  malignant_caught: "Cancers called suspicious",
  benign_cleared: "Harmless lumps cleared",
  kind_right: "Exact kind right",
};
/** Shares read best as percentages, the others as they are. */
const PLAIN = new Set(["roc_auc", "brier", "f1"]);

type Ready = Condition & { model: ModelCard };
const COLUMNS = { name: "Model", sensitivity: "Ill, found", specificity: "Healthy, cleared", people: "In the data" } as const;
type Column = keyof typeof COLUMNS;
const valueOf = (c: Ready, column: Column) => (column === "name" ? c.height : column === "people" ? c.model.people : c.model.metrics[column]);

/** The dot is the test result, the bar where the true value probably lies. */
function Dot({ value, range }: { value: number; range?: [number, number] }) {
  return (
    <span className="dot">
      <b>{pct(value).replace("over ", ">")}</b>
      <span title={range && `95% interval ${pct(range[0])} to ${pct(range[1])}`}>
        {range && <i style={{ left: at(range[0]), width: at(range[1] - range[0]) }} />}
        <em style={{ left: at(value) }} />
      </span>
    </span>
  );
}

function Row({ condition: c, health }: { condition: Ready; health?: ModelHealth }) {
  const m = c.model;
  return (
    <details>
      <summary>
        <strong>{c.name}</strong>
        <Dot value={m.metrics.sensitivity} range={m.ci95.sensitivity} />
        <Dot value={m.metrics.specificity} range={m.ci95.specificity} />
        <span className="people">{m.people.toLocaleString("en")}</span>
      </summary>
      <dl>
        {Object.entries(NAMES)
          .filter(([key]) => key in m.metrics)
          .map(([key, name]) => (
            <div key={key}>
              <dt>{name}</dt>
              <dd>{PLAIN.has(key) ? m.metrics[key].toFixed(2) : pct(m.metrics[key])}</dd>
            </div>
          ))}
        <div>
          <dt>Algorithm</dt>
          <dd>{m.algorithm.replaceAll("_", " ")}</dd>
        </div>
        <div>
          <dt>Tested with</dt>
          <dd>{m.method}</dd>
        </div>
        <div>
          <dt>Data</dt>
          <dd>
            <a href={m.data_url}>{m.data_title}</a>, {m.population}
          </dd>
        </div>
        {!!health?.analyses && (
          <div>
            <dt>In use</dt>
            <dd>
              {health.analyses} runs, {Math.round(health.median_ms ?? 0)} ms
              {health.drift.some((d) => d.status === "shifted") && ", inputs have drifted"}
            </dd>
          </div>
        )}
      </dl>
    </details>
  );
}

export function ModelsPage() {
  const catalog = useAsync(() => api.catalog(), []);
  const monitoring = useAsync(() => api.monitoring(), []);
  const [by, setBy] = useState<Column>("name");
  const rows = useMemo(() => {
    const ready = (catalog.data?.ready ?? []).filter((c): c is Ready => c.model !== null);
    return ready.sort((a, b) => (valueOf(b, by) - valueOf(a, by)) * (by === "name" ? -1 : 1));
  }, [catalog.data, by]);
  if (catalog.error)
    return (
      <Notice title="The test results could not be loaded">
        <p>{catalog.error.message}</p>
      </Notice>
    );
  if (!catalog.data) return <Loading />;
  return (
    <div className="page sheet">
      <h1>Accuracy</h1>
      <div>
        <div className="sheet-head">
          {(Object.keys(COLUMNS) as Column[]).map((c) => (
            <button key={c} type="button" aria-pressed={by === c} onClick={() => setBy(c)}>
              {COLUMNS[c]}
            </button>
          ))}
        </div>
        {rows.map((c) => (
          <Row key={c.id} condition={c} health={monitoring.data?.find((h) => h.disease_id === c.id)} />
        ))}
      </div>
      <p className="fine">
        Anatomy: <a href="https://doi.org/10.48539/HBM833.WZWN.425">Browne and Schlehlein</a>,{" "}
        <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, modified
      </p>
    </div>
  );
}
