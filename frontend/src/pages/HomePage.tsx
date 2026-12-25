import { useCallback, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { ORGAN_OF } from "../body/views";
import { Search } from "../components/Search";
import { useBodyPick, useBodyView } from "../components/Shell";
import { useAsync } from "../hooks/useAsync";
import { TOOLS } from "../tools";

export function HomePage() {
  const navigate = useNavigate();
  const [organ, setOrgan] = useState<string>();
  // Only for search. The page works without it.
  const { data } = useAsync(() => api.catalog(), []);
  useBodyView(organ, undefined, organ !== undefined);
  useBodyPick(
    useCallback((part: string) => ORGAN_OF[part] && navigate(`/detect?organ=${encodeURIComponent(ORGAN_OF[part])}`), [navigate]),
  );

  return (
    <div className="home">
      <h1>OpenHealth</h1>
      <ul onPointerLeave={() => setOrgan(undefined)}>
        {TOOLS.map((t) => (
          <li key={t.path} onPointerEnter={() => setOrgan(t.organ)}>
            <Link to={t.path} onFocus={() => setOrgan(t.organ)} onBlur={() => setOrgan(undefined)}>
              {t.name}
            </Link>
          </li>
        ))}
      </ul>
      <Search conditions={data?.ready ?? []} />
    </div>
  );
}
