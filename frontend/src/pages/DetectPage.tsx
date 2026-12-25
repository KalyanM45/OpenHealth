import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { Catalog, Condition, PlannedCondition } from "../api/types";
import { ORGAN_OF } from "../body/views";
import { Search } from "../components/Search";
import { useBodyPick, useBodyView } from "../components/Shell";
import { Loading, Notice } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { MODALITY } from "../utils/format";

type Entry = Condition | PlannedCondition;
const isReady = (e: Entry): e is Condition => "model" in e && e.model !== null;

/** The conditions as a lens: rows swell around the one in focus and thin out away from it. */
function rowHeights(count: number, focus: number | undefined, total: number): number[] {
  if (focus === undefined) return Array<number>(count).fill(total / count);
  const weights = Array.from({ length: count }, (_, i) => 1 + 2.6 * Math.exp(-(((i - focus) / 1.5) ** 2)));
  const sum = weights.reduce((a, b) => a + b, 0);
  return weights.map((w) => (w / sum) * total);
}

function Index({ catalog }: { catalog: Catalog }) {
  const { key } = useLocation();
  const [params] = useSearchParams();
  const organ = params.get("organ");
  const entries = useMemo<Entry[]>(() => [...catalog.ready, ...catalog.planned].sort((a, b) => a.height - b.height), [catalog]);
  /** Nothing is chosen until the person points at something, so the whole body shows first. */
  const [focus, setFocus] = useState<number>();
  const [{ width, height: total }, setBox] = useState({ width: 400, height: 700 });
  const list = useRef<HTMLOListElement>(null);
  const current = focus === undefined ? undefined : entries[Math.round(focus)];
  useBodyView(current?.organ, current?.height, current !== undefined);

  const pick = useCallback(
    (name: string) => {
      const same = entries.map((e, i) => ({ e, i })).filter(({ e }) => e.organ === name);
      setFocus((same.find(({ e }) => isReady(e)) ?? same[0])?.i);
    },
    [entries],
  );
  useBodyPick(useCallback((part: string) => pick(ORGAN_OF[part]), [pick]));

  // Arriving, or choosing the page again in the navigation, starts fresh.
  useEffect(() => {
    if (organ) pick(organ);
    else setFocus(undefined);
  }, [key, organ, pick]);
  const clamp = useCallback((i: number) => Math.min(entries.length - 1, Math.max(0, i)), [entries.length]);

  useEffect(() => {
    const el = list.current!;
    const observer = new ResizeObserver(([entry]) => setBox({ width: entry.contentRect.width, height: entry.contentRect.height }));
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // The wheel moves the scan line, one condition per notch or a smooth glide on a trackpad.
  useEffect(() => {
    const onWheel = (e: WheelEvent) => {
      if (e.ctrlKey) return;
      setFocus((f) => (f === undefined ? 0 : clamp(f + Math.max(-1, Math.min(1, e.deltaY / 100)))));
    };
    window.addEventListener("wheel", onWheel, { passive: true });
    return () => window.removeEventListener("wheel", onWheel);
  }, [clamp]);

  const point = (e: PointerEvent<HTMLElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    setFocus(clamp(((e.clientY - box.top) / box.height) * entries.length - 0.5));
  };

  const search = (text: string) => {
    const q = text.trim().toLowerCase();
    if (!q) return setFocus(undefined);
    const starts = entries.findIndex((e) => e.name.toLowerCase().startsWith(q));
    const contains = entries.findIndex((e) => `${e.name} ${e.organ}`.toLowerCase().includes(q));
    if (starts >= 0 || contains >= 0) setFocus(starts >= 0 ? starts : contains);
  };

  const onKeyDown = (e: KeyboardEvent) => {
    const move = { ArrowDown: 1, ArrowUp: -1, PageDown: 6, PageUp: -6 }[e.key];
    if (e.key === "Escape") setFocus(undefined);
    if (!move) return;
    e.preventDefault();
    const next = focus === undefined ? 0 : clamp(Math.round(focus) + move);
    setFocus(next);
    if (list.current!.contains(document.activeElement)) list.current!.querySelectorAll<HTMLElement>("a, button")[next].focus();
  };

  const rows = rowHeights(entries.length, focus, total);
  const active = focus === undefined ? -1 : Math.round(focus);

  return (
    <div className="detect" onKeyDown={onKeyDown}>
      <ol className="index" ref={list} onPointerMove={point} onPointerDown={point}>
        {entries.map((e, i) => {
          const near = focus !== undefined && Math.abs(i - focus) < 3.5;
          // Large enough to read, but never wider than the column.
          const fits = (width - 56) / (e.name.length * 0.56);
          const style = { height: rows[i], fontSize: Math.max(12, Math.min(32, fits, rows[i] * 0.66)) };
          const className = `${isReady(e) ? "ready" : "planned"}${i === active ? " active" : ""}${near || rows[i] >= 13 || isReady(e) ? "" : " tick"}`;
          return (
            <li key={e.id} style={style} className={className}>
              {isReady(e) ? (
                <Link to={`/check/${e.id}`} onFocus={() => setFocus(i)}>
                  {e.name}
                </Link>
              ) : (
                <button type="button" onFocus={() => setFocus(i)} onClick={() => setFocus(i)}>
                  {e.name}
                </button>
              )}
            </li>
          );
        })}
      </ol>

      <section className="focus" aria-live="polite">
        <h1>Disease detection</h1>
        {current && (
          <>
            <h2>{current.name}</h2>
            <p className="focus-organ">
              {current.organ}, {MODALITY[current.modality].toLowerCase()}
            </p>
            {isReady(current) ? (
              <Link to={`/check/${current.id}`} className="button">
                {current.modality === "tabular" ? "Enter values" : "Open a scan"}
              </Link>
            ) : (
              <>
                <p>Not available yet</p>
                <Link to={`/ask?q=${encodeURIComponent(current.name)}`} className="button quiet">
                  Read about it
                </Link>
              </>
            )}
          </>
        )}
      </section>

      <Search conditions={catalog.ready} onText={search} />
    </div>
  );
}

export function DetectPage() {
  const { data, error, reload } = useAsync(() => api.catalog(), []);
  if (error)
    return (
      <Notice title="The checks could not be loaded">
        <p>{error.message}</p>
        <button type="button" className="button" onClick={reload}>
          Try again
        </button>
        <p>
          <Link to="/first-aid">First aid</Link> still works.
        </p>
      </Notice>
    );
  return data ? <Index catalog={data} /> : <Loading />;
}
