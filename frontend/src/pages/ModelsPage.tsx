import { api } from "../api/client";
import type { Condition, ModelHealth } from "../api/types";
import { useBodyView } from "../components/Shell";
import { Loading, Notice } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { at, pct } from "../utils/format";

const MEASURES: Record<string, [key: string, label: string][]> = {
  stack: [
    ["patients_found", "Patients whose tumour was marked"],
    ["sensitivity", "Tumour slices marked"],
    ["specificity", "Clear slices left alone"],
  ],
  tabular: [
    ["sensitivity", "People with it who were caught"],
    ["specificity", "People without it who were cleared"],
  ],
};

/** A forest plot row: the dot is the test result, the bar is where the true value probably lies. */
function Measure({ label, value, range }: { label: string; value: number; range: [number, number] }) {
  return (
    <tr>
      <th scope="row">{label}</th>
      <td className="forest" title={`${pct(value)}, likely between ${pct(range[0])} and ${pct(range[1])}`}>
        <i style={{ left: at(range[0]), width: at(range[1] - range[0]) }} />
        <b style={{ left: at(value) }} />
      </td>
      <td className="num">{pct(value)}</td>
      <td className="num range">
        {pct(range[0])} to {pct(range[1])}
      </td>
    </tr>
  );
}

function Live({ health }: { health: ModelHealth }) {
  if (!health.analyses) return <p>Not used yet.</p>;
  const shifted = health.drift.filter((d) => d.status !== "stable");
  return (
    <>
      <p>
        Used {health.analyses} {health.analyses === 1 ? "time" : "times"}, flagged {pct(health.flag_rate ?? 0)}, usually takes{" "}
        {health.median_ms! < 1000 ? `${Math.round(health.median_ms!)} ms` : `${(health.median_ms! / 1000).toFixed(1)} s`}.
      </p>
      <p>{health.confirmed ? `Matched the doctor's diagnosis in ${health.agreed} of ${health.confirmed} confirmed cases.` : "No confirmed diagnoses yet."}</p>
      <p className={shifted.some((d) => d.status === "shifted") ? "flagged" : ""}>
        {health.needed_for_drift > 0
          ? `${health.needed_for_drift} more checks are needed before it can tell whether inputs still look like its training data.`
          : shifted.length
            ? `Inputs differ from its training data: ${shifted.map((d) => `${d.label} (PSI ${d.psi})`).join(", ")}.`
            : "Recent inputs look like its training data."}
      </p>
    </>
  );
}

function ModelEntry({ condition, health }: { condition: Condition; health?: ModelHealth }) {
  const model = condition.model;
  if (!model)
    return (
      <section className="model">
        <h2>{condition.name}</h2>
        <p>Switched off. Its model has not passed testing.</p>
      </section>
    );
  return (
    <section className="model">
      <h2>{condition.name}</h2>
      <table>
        <tbody>
          {MEASURES[condition.modality].map(([key, label]) => (
            <Measure key={key} label={label} value={model.metrics[key]} range={model.ci95[key]} />
          ))}
        </tbody>
      </table>
      <div className="model-notes">
        <div>
          <p>
            Tested by: {model.method}. Learned from <a href={model.data_url}>{model.data_title}</a>: {model.population}.
          </p>
          {model.caveats.map((c) => (
            <p key={c}>{c}</p>
          ))}
        </div>
        <div>{health && <Live health={health} />}</div>
      </div>
    </section>
  );
}

export function ModelsPage() {
  const catalog = useAsync(() => api.catalog(), []);
  const monitoring = useAsync(() => api.monitoring(), []);
  useBodyView(undefined);
  if (catalog.error)
    return (
      <Notice title="The test results could not be loaded">
        <p>{catalog.error.message}</p>
      </Notice>
    );
  if (!catalog.data) return <Loading />;
  return (
    <div className="page">
      <h1>How reliable is it?</h1>
      <p className="lede">
        Dot: measured in testing. Bar: likely range.
      </p>
      {catalog.data.ready.map((c) => (
        <ModelEntry key={c.id} condition={c} health={monitoring.data?.find((h) => h.disease_id === c.id)} />
      ))}
    </div>
  );
}
