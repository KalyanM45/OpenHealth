import { useCallback, useMemo } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useBodyPick, useBodyView } from "../components/Shell";
import { headToToe, isReady } from "../conditions";
import { useAim } from "../hooks/useAim";
import { useAsync } from "../hooks/useAsync";
import { TOOLS } from "../tools";

/** Five tools of equal weight. The body turns beside them, and moves to the organ that belongs to a tool while that tool is pointed at. */
export function HomePage() {
  const navigate = useNavigate();
  const [organ, aim] = useAim();
  // Only for the labels on the body. The page works without it.
  const { data } = useAsync(() => api.catalog(), []);
  const ready = useMemo(() => (data ? headToToe(data).filter(isReady) : []), [data]);
  useBodyView(organ, undefined, organ !== undefined);
  useBodyPick(
    useCallback((name?: string) => name && navigate(`/detect?organ=${encodeURIComponent(name)}`), [navigate]),
    useCallback((name: string) => ready.filter((e) => e.organ === name).map((e) => e.name).join(", "), [ready]),
  );

  return (
    <div className="home">
      <h1 aria-label="OpenHealth">
        {[..."OpenHealth"].map((letter, i) => (
          <span key={i} aria-hidden="true" style={{ animationDelay: `${0.15 + i * 0.06}s` }}>
            {letter}
          </span>
        ))}
      </h1>
      <p>Your health, made easier to understand.</p>
      <div className="home-tools">
        <p className="home-about">
          A learning project that explores how AI can read scans and lab values, explain medicines, answer questions, guide what you eat and
          help in an emergency.
        </p>
        <ul>
        {TOOLS.map((t) => (
          <li key={t.path}>
            <Link
              to={t.path}
              aria-label={t.name}
              onPointerEnter={(e) => e.pointerType === "mouse" && aim(t.organ)}
              onPointerLeave={() => aim()}
              onFocus={() => aim(t.organ)}
              onBlur={() => aim()}
            >
              <span>{t.name}</span>
              <small>{t.takes}</small>
            </Link>
          </li>
        ))}
      </ul>
      </div>
    </div>
  );
}
