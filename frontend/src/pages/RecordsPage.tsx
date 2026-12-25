import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useBodyView } from "../components/Shell";
import { Loading, Notice } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { when } from "../utils/format";

export function RecordsPage() {
  const { data, error } = useAsync(() => api.analyses(), []);
  useBodyView(undefined);
  if (error)
    return (
      <Notice title="Past results could not be loaded">
        <p>{error.message}</p>
      </Notice>
    );
  if (!data) return <Loading />;
  return (
    <div className="page">
      <h1>Past results</h1>
      {data.length === 0 ? (
        <p className="lede">
          Nothing here yet. <Link to="/detect">Check something</Link>
        </p>
      ) : (
        <ul className="records">
          {data.map((job) => {
            const p = job.result?.prediction;
            return (
              <li key={job.id}>
                <Link to={`/result/${job.id}`}>
                  <strong>{job.disease_name}</strong>
                  <span className={p && !p.label.is_normal ? "flagged" : ""}>
                    {p ? (p.label.is_normal ? "Not flagged" : "Flagged") : job.status === "failed" ? "Did not finish" : "In progress"}
                  </span>
                  <time dateTime={job.created_at}>{when(job.created_at)}</time>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
