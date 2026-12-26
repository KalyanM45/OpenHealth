import { useCallback, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { AnalysisJob, Condition, Prediction, Trace } from "../api/types";
import { SideChat } from "../components/Chat";
import { Reading, type Shot } from "../components/Films";
import { ScanViewer } from "../components/ScanViewer";
import { TraceViewer } from "../components/TraceViewer";
import { useBodyView } from "../components/Shell";
import { Stage } from "../components/Stage";
import { List, Loading, Notice } from "../components/ui";
import { useAsync, useJob } from "../hooks/useAsync";
import { at, isClose, pct, span, verdict } from "../utils/format";

/** Conditions that have a food guide. */
const FOOD: Record<string, string> = { "heart-disease": "heart", diabetes: "diabetes" };

/** What the picture resembles, most likely first. */
function Kinds({ kinds }: Pick<Prediction, "kinds">) {
  const likely = kinds.filter((k, i) => i === 0 || k.share >= 0.01).slice(0, 5);
  return (
    <table className="kinds">
      <caption className="sr-only">What it resembles</caption>
      <tbody>
        {likely.map((k) => (
          <tr key={k.name}>
            <th scope="row">{k.name}</th>
            <td>
              <i className={k.flagged ? "up" : "down"} style={{ width: at(k.share) }} />
            </td>
            <td className="num">{pct(k.share)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** The recording in a few numbers. */
function Tally({ trace, unit }: { trace: Trace; unit: Condition["unit"] }) {
  const kinds = new Map<string, number>();
  for (const m of trace.marks) kinds.set(m.kind, (kinds.get(m.kind) ?? 0) + 1);
  return (
    <dl className="tally">
      {trace.pulse && (
        <div>
          <dt>Pulse</dt>
          <dd>{trace.pulse}</dd>
        </div>
      )}
      <div>
        <dt>{unit === "beat" ? "Beats" : "Seconds"} read</dt>
        <dd>{trace.pieces}</dd>
      </div>
      <div>
        <dt>Marked</dt>
        <dd className={trace.marked ? "flagged" : ""}>{trace.marked}</dd>
      </div>
      {kinds.size > 1 &&
        [...kinds].map(([kind, n]) => (
          <div key={kind}>
            <dt>{kind}</dt>
            <dd>{n}</dd>
          </div>
        ))}
    </dl>
  );
}

/** What pushed the estimate up or down. */
function Moved({ prediction, condition }: { prediction: Prediction; condition: Condition }) {
  const { contributions } = prediction;
  const largest = Math.max(...contributions.map((c) => Math.abs(c.effect)), 0.01);
  const moved = contributions.filter((c) => Math.abs(c.effect) >= 0.005).slice(0, 8);
  const show = (name: string, value: number) =>
    condition.features.find((f) => f.name === name)?.options?.find((o) => o.value === value)?.label ?? String(Number(value.toPrecision(4)));
  if (!moved.length) return null;
  return (
    <table className="moved">
      <caption>What raised or lowered it</caption>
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
              {show(c.name, c.value)} <span>typical {show(c.name, c.typical)}</span>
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
  );
}

function Score({ score, threshold, frames, trace }: Prediction) {
  return (
    <div className="score" role="img" aria-label={`Score ${pct(score)}. Flagged from ${pct(threshold)}.`}>
      <strong>{pct(score)}</strong>
      <span className="score-line">
        <i style={{ left: at(threshold) }} />
        <b style={{ left: at(score) }} />
      </span>
      <small>
        {trace ? "of it marked" : frames ? "how strongly it shows" : "estimated chance"}, flagged from {pct(threshold)}
        {isClose({ score, threshold }) && ", borderline"}
      </small>
    </div>
  );
}

function Fold({ title, open, children }: { title: string; open?: boolean; children: ReactNode }) {
  return (
    <details open={open}>
      <summary>{title}</summary>
      <div>{children}</div>
    </details>
  );
}

function Report({ job, condition, sample }: { job: AnalysisJob; condition: Condition; sample?: string }) {
  const navigate = useNavigate();
  const { prediction, insights } = job.result!;
  const { insight } = insights;
  const { tracks, frames, trace, kinds } = prediction;
  const pictured = !!(frames || trace);
  const [frame, setFrame] = useState(tracks[0]?.largest ?? Math.floor((frames?.count ?? 0) / 2));
  const [answer, setAnswer] = useState(job.feedback);
  const [failed, setFailed] = useState<string>();
  const run = (action: Promise<unknown>, done: () => void, problem: string) => {
    setFailed(undefined);
    return action.then(done, () => setFailed(problem));
  };
  const record = (diagnosis: "present" | "absent") =>
    run(api.feedback(job.id, diagnosis), () => setAnswer(diagnosis), "Your answer was not saved. Please try again.");
  const onFrame = useCallback((f: number) => setFrame(f), []);
  const several = (frames?.count ?? 1) > 1;

  return (
    <article className={`result${pictured ? "" : " beside"}`}>
      {pictured ? (
        <Stage condition={condition} current={sample} onSample={(sample, shot) => navigate(`/check/${condition.id}`, { state: { sample, shot } })}>
          {trace ? <TraceViewer trace={trace} unit={condition.unit} /> : <ScanViewer job={job} unit={condition.unit} frame={frame} onFrame={onFrame} />}
        </Stage>
      ) : (
        <p className="stage-top no-print">
          <Link to={`/check/${condition.id}`}>{condition.name}</Link>
        </p>
      )}
      <header>
        <div>
          <h1 className={prediction.label.is_normal || isClose(prediction) ? "" : "flagged"}>{verdict(prediction, condition, insight.headline)}</h1>
          <SideChat
            context={{ kind: "result", id: job.id }}
            title={frames ? "Ask about this scan" : trace ? "Ask about this recording" : "Ask about this result"}
            starters={["What does this mean?", "How sure is it?", "What should I ask a doctor?"]}
          />
        </div>
        <Score {...prediction} />
      </header>

      {(tracks.length > 1 || tracks[0]?.kind) && (
        <ol className="findings">
          {tracks.map((t) => (
            <li key={t.id}>
              <button type="button" disabled={!several} onClick={() => setFrame(t.largest)}>
                <b>{t.id}</b> {[t.kind, several && span(condition.unit, t.first, t.last), pct(t.score)].filter(Boolean).join(", ")}
              </button>
            </li>
          ))}
        </ol>
      )}
      {trace && <Tally trace={trace} unit={condition.unit} />}
      {kinds?.length > 0 && <Kinds kinds={kinds} />}
      <Moved prediction={prediction} condition={condition} />

      <div className="folds">
        <Fold title="What it means" open>
          <p>{insight.summary}</p>
        </Fold>
        <Fold title="Next steps">
          <List items={insight.next_steps} ordered />
          {FOOD[condition.id] && <Link to={`/food/${FOOD[condition.id]}`}>Food guide</Link>}
        </Fold>
        <Fold title="When to get help">
          <List items={insight.warning_signs} />
        </Fold>
        <Fold title="What did the doctor find?">
          <p className="confirm">
            <button type="button" className="button quiet" aria-pressed={answer === "present"} onClick={() => record("present")}>
              It was there
            </button>
            <button type="button" className="button quiet" aria-pressed={answer === "absent"} onClick={() => record("absent")}>
              It was not
            </button>
          </p>
        </Fold>
      </div>
      {failed && (
        <p className="problem" role="alert">
          {failed}
        </p>
      )}

      <p className="actions no-print">
        <Link to={`/check/${condition.id}`} className="button">
          {frames ? "New scan" : trace ? "New recording" : "New values"}
        </Link>
        <button type="button" className="link" onClick={() => window.print()}>
          Print
        </button>
        <button
          type="button"
          className="link"
          onClick={() =>
            window.confirm("Delete this result and its scan for good?") &&
            run(api.remove(job.id), () => navigate("/records"), "The result was not deleted. Please try again.")
          }
        >
          Delete
        </button>
      </p>
    </article>
  );
}

/** Values have no picture of their own, so the organ stands beside the result. */
function WithOrgan({ condition, children }: { condition: Condition; children: ReactNode }) {
  useBodyView(condition.organ, condition.height);
  return children;
}

export function ResultPage() {
  const { id } = useParams();
  const { shot, sample } = (useLocation().state as { shot?: Shot; sample?: string } | null) ?? {};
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
  if (job?.status === "failed")
    return (
      <Notice title={job.error?.code === "invalid_input" ? "Another file is needed" : "The check did not finish"}>
        <p>{job.error?.message}</p>
        <Link to={`/check/${job.disease_id}`} className="button">
          Try again
        </Link>
      </Notice>
    );
  if (!job?.result || !condition)
    return shot || (condition && condition.modality !== "tabular") ? (
      <div className="result">
        {condition ? (
          <Stage condition={condition} current={sample} busy onSample={() => {}}>
            <Reading shot={shot} />
          </Stage>
        ) : (
          <>
            <div className="stage-top" />
            <Reading shot={shot} />
          </>
        )}
      </div>
    ) : (
      <Loading />
    );
  const report = <Report key={job.id} job={job} condition={condition} sample={sample} />;
  return condition.modality === "tabular" ? <WithOrgan condition={condition}>{report}</WithOrgan> : report;
}
