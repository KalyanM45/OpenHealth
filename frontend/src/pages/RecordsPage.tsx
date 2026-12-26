import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { AnalysisJob } from "../api/types";
import { Glimpse } from "../components/TraceViewer";
import { Loading, Notice } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { at, pct } from "../utils/format";

const day = (iso: string) => new Date(iso).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
const time = (iso: string) => new Date(iso).toLocaleTimeString(undefined, { timeStyle: "short" });

function Print({ job }: { job: AnalysisJob }) {
  const p = job.result?.prediction;
  const flagged = p && !p.label.is_normal;
  const state = p ? (flagged ? "Flagged" : "Not flagged") : job.status === "failed" ? "Did not finish" : "In progress";
  return (
    <li>
      <Link to={`/result/${job.id}`} className={flagged ? "marked" : ""}>
        {p?.frames ? (
          <span className="print">
            <img src={api.frameUrl(job.id, p.tracks[0]?.largest ?? Math.floor(p.frames.count / 2))} alt="" loading="lazy" />
          </span>
        ) : p?.trace ? (
          <span className="print">
            <Glimpse trace={p.trace} />
          </span>
        ) : (
          <span className="print values-print">
            {p && (
              <>
                <b>{pct(p.score)}</b>
                <span className="score-line">
                  <i style={{ left: at(p.threshold) }} />
                  <b style={{ left: at(p.score) }} />
                </span>
              </>
            )}
          </span>
        )}
        <strong>{job.disease_name}</strong>
        <small>
          <span className={flagged ? "flagged" : ""}>{state}</span> {job.sample && "Example"} <time dateTime={job.created_at}>{time(job.created_at)}</time>
        </small>
      </Link>
    </li>
  );
}

export function RecordsPage() {
  const { data, error } = useAsync(() => api.analyses(), []);
  if (error)
    return (
      <Notice title="Past results could not be loaded">
        <p>{error.message}</p>
      </Notice>
    );
  if (!data) return <Loading />;
  const days = new Map<string, AnalysisJob[]>();
  for (const job of data) days.set(day(job.created_at), [...(days.get(day(job.created_at)) ?? []), job]);
  return (
    <div className="page prints">
      <h1>Past results</h1>
      <p>Kept on this computer for 30 days, for everyone who uses it.</p>
      {!data.length && <Link to="/detect">Check something</Link>}
      {[...days].map(([name, jobs]) => (
        <section key={name}>
          <h2>{name}</h2>
          <ul>
            {jobs.map((job) => (
              <Print key={job.id} job={job} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
