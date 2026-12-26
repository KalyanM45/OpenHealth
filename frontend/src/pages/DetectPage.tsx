import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { flushSync } from "react-dom";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { Catalog } from "../api/types";
import { Examples } from "../components/Films";
import { useBodyPick, useBodyView, useLight } from "../components/Shell";
import { Loading, Notice } from "../components/ui";
import { byArea, headToToe, isReady, matching, needs, type Entry } from "../conditions";
import { aidPath, guidesFor } from "../firstAid";
import { useAim } from "../hooks/useAim";
import { useAsync } from "../hooks/useAsync";
import { pct } from "../utils/format";

function Row({ entry, chosen, onChoose, onAim }: { entry: Entry; chosen: boolean; onChoose: (e: Entry, byKey?: boolean) => void; onAim: (organ?: string) => void }) {
  const light = useLight();
  const ready = isReady(entry);
  const point = (organ?: string) => {
    light(organ);
    onAim(organ);
  };
  return (
    <li>
      <button
        type="button"
        className={`row${ready ? "" : " planned"}`}
        aria-pressed={chosen}
        data-id={entry.id}
        onClick={(e) => onChoose(entry, e.detail === 0)}
        onPointerEnter={(e) => e.pointerType === "mouse" && point(entry.organ)}
        onPointerLeave={() => point()}
        onBlur={() => point()}
      >
        <span>{entry.name}</span>
        <small>{ready ? needs(entry) : "Planned"}</small>
      </button>
    </li>
  );
}

function Chosen({ entry, others, onChoose, onClear }: { entry: Entry; others: Entry[]; onChoose: (e: Entry) => void; onClear: () => void }) {
  const navigate = useNavigate();
  return (
    <>
      <button type="button" className="close-panel" aria-label="Show the whole body" onClick={onClear} />
      <h2>{entry.name}</h2>
      {isReady(entry) ? (
        <>
          <p>{needs(entry)}</p>
          <Link to={`/check/${entry.id}`} className="button">
            Start
          </Link>
          {entry.samples.length > 0 && (
            <Examples condition={entry} onPick={(sample, shot) => navigate(`/check/${entry.id}`, { state: { sample, shot } })} />
          )}
          <dl className="focus-score">
            <div>
              <dt>Ill, found</dt>
              <dd>{pct(entry.model!.metrics.sensitivity)}</dd>
            </div>
            <div>
              <dt>Healthy, cleared</dt>
              <dd>{pct(entry.model!.metrics.specificity)}</dd>
            </div>
          </dl>
        </>
      ) : (
        <>
          <p>Planned</p>
          <Link to={`/ask?q=${encodeURIComponent(entry.name)}`} className="button quiet">
            Read about it
          </Link>
          {others.map((e) => (
            <button key={e.id} type="button" className="link" onClick={() => onChoose(e)}>
              {e.name}
            </button>
          ))}
        </>
      )}
    </>
  );
}

function Detect({ catalog }: { catalog: Catalog }) {
  const { key } = useLocation();
  const [params] = useSearchParams();
  const wanted = { organ: params.get("organ") ?? undefined, check: params.get("check") ?? undefined };
  const entries = useMemo(() => headToToe(catalog), [catalog]);
  const ready = useMemo(() => entries.filter(isReady), [entries]);

  const [chosen, setChosen] = useState<Entry>();
  const [organ, setOrgan] = useState<string>();
  const [text, setText] = useState("");
  const [all, setAll] = useState(false);
  const list = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLElement>(null);
  // Pointing at a check moves the body there. Once one is chosen, the body stays with it.
  const [aimed, aim] = useAim();
  const shownOrgan = chosen?.organ ?? organ ?? aimed;
  useBodyView(shownOrgan, chosen?.height, shownOrgan !== undefined);

  const clear = useCallback(() => {
    setChosen(undefined);
    setOrgan(undefined);
    setText("");
    aim();
  }, [aim]);

  /** Shows what there is for an organ, and chooses for the person only when there is one working check. */
  const pick = useCallback(
    (name?: string) => {
      clear();
      if (!name) return;
      const here = entries.filter((e) => e.organ === name);
      const working = here.filter(isReady);
      setOrgan(name);
      if (working.length === 1) setChosen(working[0]);
    },
    [entries, clear],
  );
  const caption = useCallback(
    (name: string) => {
      const working = ready.filter((e) => e.organ === name);
      return working.length ? working.map((e) => e.name).join(", ") : entries.some((e) => e.organ === name) ? "Planned" : "";
    },
    [ready, entries],
  );
  useBodyPick(pick, caption);

  // Arriving, or choosing the page again in the navigation, starts fresh.
  useEffect(() => {
    pick(wanted.organ);
    if (wanted.check) setChosen(entries.find((e) => e.id === wanted.check));
  }, [key, wanted.organ, wanted.check, entries, pick]);

  /** With the keyboard, focus goes along to the panel, past the rest of the list. */
  const choose = (entry: Entry, byKey = false) => {
    if (!byKey) return setChosen(entry);
    flushSync(() => setChosen(entry));
    panel.current?.querySelector<HTMLElement>(".button")?.focus();
  };

  /** Closing the panel removes the button that was pressed, so focus goes back to the row it came from. */
  const close = () => {
    const name = chosen?.id;
    flushSync(clear);
    list.current?.querySelector<HTMLElement>(`[data-id="${name}"]`)?.focus();
  };

  const typed = text.trim();
  const found = typed ? matching(entries, typed) : organ ? entries.filter((e) => e.organ === organ) : undefined;
  const shown = found && [...found.filter(isReady), ...found.filter((e) => !isReady(e))];
  const guides = typed.length > 2 ? guidesFor(typed).slice(0, 2) : [];
  const row = (e: Entry) => <Row key={e.id} entry={e} chosen={e.id === chosen?.id} onChoose={choose} onAim={aim} />;

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === "Escape") return clear();
    const move = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (!move) return;
    e.preventDefault();
    const rows = [...list.current!.querySelectorAll<HTMLElement>(".row, summary")].filter((r) => !r.closest("details:not([open]) ul"));
    const now = rows.indexOf(document.activeElement as HTMLElement);
    const next = rows[Math.max(0, Math.min(rows.length - 1, now + move))];
    next?.focus();
    aim(entries.find((x) => x.id === next?.dataset.id)?.organ);
  };

  return (
    <div className={`detect${chosen ? " chosen" : ""}`} onKeyDown={onKeyDown}>
      <section className="picker" aria-label="Checks" ref={list}>
        <h1 className="sr-only">Disease detection</h1>
        <label htmlFor="pick" className="sr-only">
          Find a check
        </label>
        <input
          id="pick"
          type="search"
          autoComplete="off"
          placeholder="Knee, sugar, skin…"
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            aim();
            setChosen(undefined);
            setOrgan(undefined);
          }}
        />
        {shown ? (
          <>
            {!typed && (
              <p className="picker-for">
                {organ}
                <button type="button" className="link" onClick={clear}>
                  Show all
                </button>
              </p>
            )}
            {guides.map((g) => (
              <p key={g.id} className="picker-aid">
                <Link to={aidPath(g, typed)}>First aid: {g.name}</Link>
              </p>
            ))}
            <ul className="rows">{shown.map(row)}</ul>
            {!shown.length && (
              <p className="picker-none">
                {typed ? `No check for “${typed}”.` : "Nothing here yet."}{" "}
                {typed && <Link to={`/ask?q=${encodeURIComponent(typed)}`}>Ask about it</Link>}
              </p>
            )}
          </>
        ) : (
          <>
            <div className="picker-tabs" role="group" aria-label="Which checks to show">
              <button type="button" aria-pressed={!all} onClick={() => setAll(false)}>
                Ready <small>{ready.length}</small>
              </button>
              <button type="button" aria-pressed={all} onClick={() => setAll(true)}>
                All <small>{entries.length}</small>
              </button>
            </div>
            {all ? (
              byArea(entries).map((area) => {
                const working = area.entries.filter(isReady).length;
                return (
                  <details key={area.name} name="area">
                    <summary>
                      {area.name}
                      <small>{working ? `${working} ready` : "Planned"}</small>
                    </summary>
                    <ul className="rows">{area.entries.map(row)}</ul>
                  </details>
                );
              })
            ) : (
              <ul className="rows">{ready.map(row)}</ul>
            )}
          </>
        )}
      </section>

      <section className="focus" aria-live="polite" ref={panel}>
        {chosen && <Chosen key={chosen.id} entry={chosen} others={ready.filter((e) => e.organ === chosen.organ)} onChoose={setChosen} onClear={close} />}
      </section>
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
  return data ? <Detect catalog={data} /> : <Loading />;
}
