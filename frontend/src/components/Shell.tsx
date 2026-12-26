import { Suspense, createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { Body, type Act, type View } from "../body/Body";
import { Tissue } from "../body/Tissue";
import { TOOLS } from "../tools";
import { ErrorBoundary } from "./ErrorBoundary";
import { Loading } from "./ui";

interface Stage {
  show: (view: View) => void;
  onPick: (handler?: Pick) => void;
  light: (organ?: string) => void;
}
/** Told which organ was clicked, or nothing when the click missed the body. */
type PickHandler = (organ?: string) => void;
type Caption = (organ: string) => string;
interface Pick {
  handler: PickHandler;
  caption: Caption;
}
const StageContext = createContext<Stage>({ show: () => {}, onPick: () => {}, light: () => {} });

/** The opening, in milliseconds: how long to wait for the body at most, and how long the scan line runs. */
const LONGEST = 15000;
const DAWN = 2100;
/** Without motion the text stands for this long. */
const READ = 3500;
const STILL = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

const HIDDEN: View = { hidden: true };

/** Points the body at an organ. `follow` keeps some distance and draws the scan line, for moving from organ to organ. */
export function useBodyView(organ: string | undefined, height?: number, follow = false) {
  const { show } = useContext(StageContext);
  useEffect(() => show({ organ, height, follow }), [show, organ, height, follow]);
  // Pages that never ask for the body do not get one.
  useEffect(() => () => show(HIDDEN), [show]);
}

/** Calls back when the body is clicked. `caption` is the second line of the label shown while pointing at an organ. */
export function useBodyPick(handler: PickHandler, caption: Caption) {
  const { onPick } = useContext(StageContext);
  useEffect(() => {
    onPick({ handler, caption });
    return () => onPick(undefined);
  }, [onPick, handler, caption]);
}

/** Lights up an organ without moving the body. */
export const useLight = () => useContext(StageContext).light;

export function Shell() {
  const [view, setView] = useState<View>(HIDDEN);
  const [picked, setPicked] = useState<Pick>();
  const [lit, setLit] = useState<string>();
  const { pathname } = useLocation();
  const page = pathname === "/" ? "home" : pathname.split("/")[1];
  const shell = useRef<HTMLDivElement>(null);
  const [act, setAct] = useState<Act>(page === "home" ? "night" : "day");
  // The line needs points to turn into a body. Without them, or without motion, day comes at once.
  const dawn = useCallback(() => {
    const line = !STILL && shell.current?.querySelector(".body.ready");
    setAct((a) => (a === "night" ? (line ? "dawn" : "day") : a));
  }, []);
  const drawLine = useRef<(y: number) => void>();
  const onLine = useCallback((y: number) => {
    drawLine.current?.(y);
    shell.current?.style.setProperty("--line", `${y}px`);
  }, []);
  const stage = useMemo<Stage>(() => ({ show: setView, onPick: setPicked, light: setLit }), []);

  useEffect(() => {
    window.scrollTo(0, 0);
    setLit(undefined);
  }, [pathname]);

  // The tab carries the page's own heading. A result stays private: its heading would end up in the browser history.
  useEffect(() => {
    const main = shell.current!.querySelector("main")!;
    const name = () => {
      const heading = page === "result" ? "Result" : page !== "home" && main.querySelector("h1")?.textContent;
      document.title = heading ? `${heading} – OpenHealth` : "OpenHealth";
    };
    name();
    const watch = new MutationObserver(name);
    watch.observe(main, { childList: true, subtree: true });
    return () => watch.disconnect();
  }, [page]);

  // The opening ends by itself, on any key or click, when someone leaves the homepage, or when the body takes too long.
  useEffect(() => {
    if (act === "day") return;
    if (page !== "home") return setAct("day");
    const timer = setTimeout(() => (act === "night" ? dawn() : setAct("day")), act === "dawn" ? DAWN : STILL ? READ : LONGEST);
    window.addEventListener("keydown", dawn);
    window.addEventListener("pointerdown", dawn);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("keydown", dawn);
      window.removeEventListener("pointerdown", dawn);
    };
  }, [act, page, dawn]);

  return (
    <StageContext.Provider value={stage}>
      <div ref={shell} className={`shell ${act} shell-${page}${view.hidden ? "" : " with-body"}${view.organ ? " on-organ" : ""}`}>
        <a className="skip" href="#main">
          Skip to the content
        </a>
        {page === "home" && <Tissue act={act} drawLine={drawLine} />}
        {act !== "day" && <span className="dark" aria-hidden="true" />}
        <Body view={view} page={page} act={act} onGathered={dawn} onLine={onLine} lit={lit} onPick={picked?.handler} caption={picked?.caption} />
        {act !== "day" && (
          // Nobody with an emergency should have to watch an opening. The press must not end it before the link has worked.
          <nav className="at-once" aria-label="Skip the opening" onPointerDown={(e) => e.stopPropagation()} onKeyDown={(e) => e.stopPropagation()}>
            <Link to="/first-aid">First aid</Link>
            <button type="button" onClick={dawn}>
              Skip
            </button>
          </nav>
        )}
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
          <nav aria-label="Results" className="about">
            <NavLink to="/records">Past results</NavLink>
            <NavLink to="/models">Accuracy</NavLink>
          </nav>
        </header>
        <main id="main" tabIndex={-1}>
          <ErrorBoundary key={page}>
            <Suspense fallback={<Loading />}>
              <Outlet />
            </Suspense>
          </ErrorBoundary>
        </main>
      </div>
    </StageContext.Provider>
  );
}
