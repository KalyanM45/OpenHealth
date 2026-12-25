import { Suspense, createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { Body, type View } from "../body/Body";
import { TOOLS } from "../tools";
import { ErrorBoundary } from "./ErrorBoundary";
import { Loading } from "./ui";

interface Stage {
  show: (view: View) => void;
  onPick: (handler?: (part: string) => void) => void;
}
const StageContext = createContext<Stage>({ show: () => {}, onPick: () => {} });

/** Points the body at an organ. `follow` keeps some distance and draws the scan line, for moving from organ to organ. */
export function useBodyView(organ: string | undefined, height?: number, follow = false) {
  const { show } = useContext(StageContext);
  useEffect(() => show({ organ, height, follow }), [show, organ, height, follow]);
}

/** Calls back with the name of a body part when it is clicked. */
export function useBodyPick(handler: (part: string) => void) {
  const { onPick } = useContext(StageContext);
  useEffect(() => {
    onPick(handler);
    return () => onPick(undefined);
  }, [onPick, handler]);
}

export function Shell() {
  const [view, setView] = useState<View>({});
  const picked = useRef<(part: string) => void>();
  const { pathname } = useLocation();
  const page = pathname === "/" ? "home" : pathname.split("/")[1];
  const pick = useCallback((part: string) => picked.current?.(part), []);
  const stage = useMemo<Stage>(() => ({ show: setView, onPick: (handler) => (picked.current = handler) }), []);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <StageContext.Provider value={stage}>
      <div className={`shell shell-${page}`}>
        <Body view={view} page={page} onPick={pick} />
        <header className="masthead">
          <Link to="/" className="wordmark">
            OpenHealth
          </Link>
          <nav aria-label="Tools" className="tools">
            {TOOLS.map((t) => (
              <NavLink
                key={t.path}
                to={t.path}
                className={({ isActive }) => (isActive || (t.path === "/detect" && ["check", "result"].includes(page)) ? "active" : "")}
              >
                {t.name}
              </NavLink>
            ))}
          </nav>
          <nav aria-label="About your results" className="about">
            <NavLink to="/records">Past results</NavLink>
            <NavLink to="/models">Accuracy</NavLink>
          </nav>
        </header>
        <main>
          <ErrorBoundary key={page}>
            <Suspense fallback={<Loading />}>
              <Outlet />
            </Suspense>
          </ErrorBoundary>
        </main>
        <footer>
          <p>
            Portfolio project, not medical advice. Anatomy: <a href="https://doi.org/10.48539/HBM833.WZWN.425">Browne and Schlehlein</a>,{" "}
            <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, modified
          </p>
        </footer>
      </div>
    </StageContext.Provider>
  );
}
