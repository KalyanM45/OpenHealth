import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { AnalysisJob, Condition, Prediction } from "../api/types";
import { ScanViewer } from "../components/ScanViewer";
import { useBodyView } from "../components/Shell";
import { List, Loading, Notice } from "../components/ui";
import { useAsync, useJob } from "../hooks/useAsync";
import { URGENCY, at, pct, trackRecord } from "../utils/format";

/** Conditions that have a food guide. */
const FOOD: Record<string, string> = { "heart-disease": "heart", diabetes: "diabetes" };

function Findings({ prediction, name, onFrame }: { prediction: Prediction; name: string; onFrame: (f: number) => void }) {
  const { tracks, frames } = prediction;
  if (!tracks.length) return <p className="lede">Nothing was marked on any of the {frames!.count} slices. That does not rule a tumour out.</p>;
  return (
    <ol className="findings">
      {tracks.map((t) => (
        <li key={t.id}>
          <button type="button" className="link" onClick={() => onFrame(t.largest)}>
            {name} {t.id}
          </button>{" "}
          runs from slice {t.first + 1} to {t.last + 1} and is largest on slice {t.largest + 1}. Signal strength {pct(t.score)}.
        </li>
      ))}
    </ol>
  );
}

/** Probability on one line with the cut-off, then what pushed it up or down. */
function Reading({ prediction, condition }: { prediction: Prediction; condition: Condition }) {
  const { score, threshold, contributions } = prediction;
  const largest = Math.max(...contributions.map((c) => Math.abs(c.effect)), 0.01);
  const moved = contributions.filter((c) => Math.abs(c.effect) >= 0.005).slice(0, 8);
  const show = (name: string, value: number) =>
    condition.features.find((f) => f.name === name)?.options?.find((o) => o.value === value)?.label ?? String(Number(value.toPrecision(4)));
  return (
    <>
      <div className="line" role="img" aria-label={`Estimated chance ${pct(score)}. Flagged from ${pct(threshold)}.`}>
        <span className="line-flag" style={{ left: at(threshold) }} />
        <span className="line-cut" style={{ left: at(threshold) }}>
          <em>flagged from {pct(threshold)}</em>
        </span>
        <span className="line-you" style={{ left: `clamp(24px, ${at(score)}, calc(100% - 24px))` }}>
          <strong>{pct(score)}</strong>
        </span>
      </div>
      {moved.length > 0 && (
        <table className="moved">
          <caption>What moved the estimate, compared with a typical value</caption>
          <thead className="sr-only">
            <tr>
              <th>Value</th>
              <th>Yours and typical</th>
              <th>Effect in percentage points</th>
            </tr>
          </thead>
          <tbody>
            {moved.map((c) => (
              <tr key={c.name}>
                <th scope="row">{c.label}</th>
                <td>
                  {show(c.name, c.value)} <span>typical: {show(c.name, c.typical)}</span>
                </td>
                <td className="moved-bar">
                  <i
                    className={c.effect > 0 ? "up" : "down"}
                    style={{ width: `${(Math.abs(c.effect) / largest) * 50}%`, [c.effect > 0 ? "left" : "right"]: "50%" }}
                  />
                  <span className="sr-only">
                    {c.effect > 0 ? "raised" : "lowered"} by {Math.round(Math.abs(c.effect) * 100)} points
                  </span>
                </td>
                <td className="num">
                  {c.effect > 0 ? "+" : "−"}
                  {Math.round(Math.abs(c.effect) * 100)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

function Confirm({ job }: { job: AnalysisJob }) {
  const navigate = useNavigate();
  const [answer, setAnswer] = useState(job.feedback);
  const [failed, setFailed] = useState(false);
  const run = (action: Promise<unknown>, done: () => void) => action.then(done, () => setFailed(true));
  const record = (diagnosis: "present" | "absent") => run(api.feedback(job.id, diagnosis), () => setAnswer(diagnosis));
  return (
    <section className="confirm no-print">
      <h2>Has a doctor confirmed it?</h2>
      <p>
        <button type="button" className="button quiet" aria-pressed={answer === "present"} onClick={() => record("present")}>
          Yes, it was there
        </button>
        <button type="button" className="button quiet" aria-pressed={answer === "absent"} onClick={() => record("absent")}>
          No, it was not
        </button>
      </p>
      <p>
        <button type="button" className="link" onClick={() => window.print()}>
          Print
        </button>
        <button
          type="button"
          className="link"
          onClick={() => window.confirm("Delete this result and its scan for good?") && run(api.remove(job.id), () => navigate("/records"))}
        >
          Delete this result
        </button>
      </p>
      {failed && (
        <p className="problem" role="alert">
          That was not saved. Please try again.
        </p>
      )}
    </section>
  );
}

function Report({ job, condition }: { job: AnalysisJob; condition: Condition }) {
  const { prediction, insights } = job.result!;
  const { insight } = insights;
  const flagged = !prediction.label.is_normal;
  const [frame, setFrame] = useState(prediction.tracks[0]?.largest ?? Math.floor((prediction.frames?.count ?? 0) / 2));
  const onFrame = useCallback((f: number) => setFrame(f), []);

  return (
    <article className="result">
      {prediction.frames && <ScanViewer job={job} frame={frame} onFrame={onFrame} />}
      <header>
        <h1 className={flagged ? "flagged" : ""}>{flagged ? insight.headline : `${condition.name}: ${prediction.frames ? "nothing marked" : "not flagged"}`}</h1>
        <p className="lede">{flagged ? URGENCY[insight.urgency] : "This is a screening result. See a doctor if you have symptoms."}</p>
        {prediction.frames ? <Findings prediction={prediction} name={condition.finding ?? "Finding"} onFrame={onFrame} /> : <Reading prediction={prediction} condition={condition} />}
      </header>

      <div className="columns">
        <section>
          <h2>What this means</h2>
          <p>{insight.summary}</p>
          <h2>What to do next</h2>
          <List items={insight.next_steps} ordered />
          {FOOD[condition.id] && (
            <p>
              <Link to={`/food/${FOOD[condition.id]}`}>See which foods suit this condition</Link>
            </p>
          )}
          <h2>What doctors may consider</h2>
          <dl>
            {insight.treatment_options.map((t) => (
              <div key={t.name}>
                <dt>{t.name}</dt>
                <dd>{t.description}</dd>
              </div>
            ))}
          </dl>
        </section>
        <section>
          <div className="warning">
            <h2>Get help straight away if you notice</h2>
            <List items={insight.warning_signs} />
          </div>
          <h2>Ask your doctor</h2>
          <List items={insight.questions_for_doctor} />
          <h2>How far to trust this</h2>
          <p>{trackRecord(condition)}</p>
          <p>
            <Link to="/models">Known limits</Link>
          </p>
          {insights.source === "llm" && <p className="fine">Text written by an AI model.</p>}
        </section>
      </div>
      <Confirm job={job} />
    </article>
  );
}

function Outcome({ job, condition }: { job: AnalysisJob; condition: Condition }) {
  useBodyView(condition.organ, condition.height);
  if (job.status === "succeeded") return <Report job={job} condition={condition} />;
  if (job.status === "failed")
    return (
      <Notice title="The check did not finish">
        <p>{job.error?.message}</p>
        <Link to={`/check/${condition.id}`} className="button">
          Try again
        </Link>
      </Notice>
    );
  const text = { queued: "Waiting for a free slot", detecting: "Looking through it", generating_insights: "Writing it up", done: "Finishing" }[job.stage];
  return <Loading>{text}</Loading>;
}

export function ResultPage() {
  const { id } = useParams();
  const { job, error } = useJob(id);
  const diseaseId = job?.disease_id;
  const { data: condition, error: missing } = useAsync(() => (diseaseId ? api.condition(diseaseId) : Promise.resolve(undefined)), [diseaseId]);
  if (error || missing)
    return (
      <Notice title="This result is not here">
        <p>{(error ?? missing)!.message}</p>
        <Link to="/detect">Start a new check</Link>
      </Notice>
    );
  return job && condition ? <Outcome job={job} condition={condition} /> : <Loading />;
}
