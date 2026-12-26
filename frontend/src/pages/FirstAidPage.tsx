import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { SideChat } from "../components/Chat";
import { List, Notice, Swap } from "../components/ui";
import { GUIDES, URGENT, aidPath, emergencyNumber, guidesFor, type Guide } from "../firstAid";

const BEATS_PER_MINUTE = 110;

/** Clicks at the pace of chest compressions and counts to 30. */
function Beat() {
  const [on, setOn] = useState(false);
  const [count, setCount] = useState(0);
  const audio = useRef<AudioContext>();

  useEffect(() => {
    if (!on) return;
    const ctx = (audio.current ??= new AudioContext());
    ctx.resume().catch(() => undefined);
    const gap = 60 / BEATS_PER_MINUTE;
    let next = ctx.currentTime + 0.1;
    let beat = 0;
    // Timers drift, so sounds are booked ahead on the audio clock.
    const book = setInterval(() => {
      while (next < ctx.currentTime + 0.2) {
        const tone = ctx.createOscillator();
        const volume = ctx.createGain();
        tone.frequency.value = beat % 30 === 0 ? 1320 : 880;
        volume.gain.setValueAtTime(0.5, next);
        volume.gain.exponentialRampToValueAtTime(0.001, next + 0.07);
        tone.connect(volume).connect(ctx.destination);
        tone.start(next);
        tone.stop(next + 0.08);
        const shown = (beat % 30) + 1;
        setTimeout(() => setCount(shown), (next - ctx.currentTime) * 1000);
        beat += 1;
        next += gap;
      }
    }, 50);
    return () => {
      clearInterval(book);
      setCount(0);
    };
  }, [on]);

  useEffect(() => () => void audio.current?.close(), []);

  return (
    <p className="beat">
      <button type="button" className="button" aria-pressed={on} onClick={() => setOn(!on)}>
        <Swap on={on}>{["Start the beat", "Stop the beat"]}</Swap>
      </button>
      <span>{on ? <b key={count}>{count || ""}</b> : `${BEATS_PER_MINUTE} a minute`}</span>
    </p>
  );
}

/** The steps on the screen as text, for the chat. */
const spoken = (g: Guide, steps: string[], never: string[] = [], who?: string) =>
  [
    `${g.name}${who ? `, ${who}` : ""}. ${g.signs}`,
    g.call === "now" ? "Call the ambulance first." : g.call === "if" ? `Call the ambulance if ${g.callIf}.` : "",
    ...steps.map((s, i) => `${i + 1}. ${s}`),
    ...never,
    ...(g.also ?? []).flatMap((a) => [a.title, ...a.steps]),
    ...(g.after ?? []),
  ]
    .filter(Boolean)
    .join("\n");

/** One step large, the others in reach. Nothing is hidden: in an emergency a second look must not cost a click. */
function Steps({ guide }: { guide: Guide }) {
  const [params, setParams] = useSearchParams();
  const young = params.has("young") ? guide.young : undefined;
  const { steps, never, signs = guide.signs } = { ...guide, ...young };
  const [step, setStep] = useState(0);
  const number = emergencyNumber();
  const last = steps.length - 1;
  const list = useRef<HTMLOListElement>(null);
  // "Next" disappears with its step, so the keyboard and the screen reader are taken to the new one.
  const next = (i: number) => {
    flushSync(() => setStep(i));
    list.current?.querySelector<HTMLElement>("[aria-current]")?.focus();
  };
  const choose = (isYoung: boolean) => {
    setStep(0);
    setParams(isYoung ? { young: "" } : {}, { replace: true });
  };
  return (
    <div className="page aid">
      <header>
        <p>
          <Link to="/first-aid">First aid</Link>
        </p>
        <h1>{guide.name}</h1>
        <p>{signs}</p>
        {guide.call !== "rarely" && (
          <a className={`call${guide.call === "now" ? " now" : ""}`} href={`tel:${number}`}>
            <strong>Call {number}</strong> <span>{guide.call === "now" ? "now" : `if ${guide.callIf}`}</span>
          </a>
        )}
        {guide.beat && <Beat />}
      </header>
      <div>
        {guide.young && (
          <p className="who" role="group" aria-label="Who needs help">
            <button type="button" className="button quiet" aria-pressed={!young} onClick={() => choose(false)}>
              {guide.young.name.startsWith("Child") ? "Adult" : "Adult or child"}
            </button>
            <button type="button" className="button quiet" aria-pressed={!!young} onClick={() => choose(true)}>
              {guide.young.name}
            </button>
          </p>
        )}
        <ol className="steps" ref={list}>
          {steps.map((s, i) => (
            <li key={s} className={i === step ? "now" : i < step ? "done" : ""}>
              <button type="button" aria-current={i === step ? "step" : undefined} onClick={() => setStep(i)}>
                {s}
              </button>
              {/start CPR/.test(s) && guide.id !== "cpr" && (
                <Link className="button start-cpr" to={`/first-aid/cpr${young ? "?young" : ""}`}>
                  Start CPR
                </Link>
              )}
              {i === step && i < last && (
                <button type="button" className="button" onClick={() => next(i + 1)}>
                  Next
                </button>
              )}
            </li>
          ))}
        </ol>
        {never && (
          <section className="never">
            <h2>Do not</h2>
            <List items={never} />
          </section>
        )}
        {!young &&
          guide.also?.map((a) => (
            <section key={a.title} className="also">
              <h2>{a.title}</h2>
              {a.steps.length > 1 ? <List items={a.steps} ordered /> : <p>{a.steps[0]}</p>}
            </section>
          ))}
        {guide.after && (
          <section className="also">
            <h2>Afterwards</h2>
            <List items={guide.after} />
          </section>
        )}
        <SideChat
          quiet
          context={{ kind: "first-aid", id: guide.id, text: spoken(guide, steps, never, young?.name) }}
          title="Ask about this"
          starters={["I am alone", "It is not working", "When is it safe to stop?"]}
        />
      </div>
    </div>
  );
}

const row = (g: Guide, asked?: string) => (
  <li key={g.id}>
    <Link to={aidPath(g, asked)}>{g.name}</Link>
  </li>
);

function Choose() {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const typed = query.trim().length > 1;
  const number = emergencyNumber();
  const found = typed ? guidesFor(query) : [];
  return (
    <div className="page aids">
      <h1 className="sr-only">First aid</h1>
      <form
        role="search"
        className="aids-head"
        onSubmit={(e) => {
          e.preventDefault();
          if (found.length) navigate(aidPath(found[0], query));
        }}
      >
        <input type="search" aria-label="What has happened" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="What happened?" />
        <a className="number" href={`tel:${number}`} aria-label={`Call ${number}`}>
          <small>Call</small> {number}
        </a>
      </form>
      {found.length > 0 ? (
        <ul className="urgent">{found.slice(0, 6).map((g) => row(g, query))}</ul>
      ) : (
        <>
          {typed && (
            <p role="status">
              Nothing fits “{query.trim()}”. If it looks serious, <a href={`tel:${number}`}>call {number}</a>. Or{" "}
              <Link to={`/ask?q=${encodeURIComponent(query.trim())}`}>ask about it</Link>.
            </p>
          )}
          <ul className="urgent">{GUIDES.filter((g) => URGENT.includes(g.id)).map((g) => row(g))}</ul>
          <ul className="lesser">{GUIDES.filter((g) => !URGENT.includes(g.id)).map((g) => row(g))}</ul>
        </>
      )}
    </div>
  );
}

export function FirstAidPage() {
  const { id } = useParams();
  if (!id) return <Choose />;
  const guide = GUIDES.find((g) => g.id === id);
  return guide ? (
    <Steps key={guide.id} guide={guide} />
  ) : (
    <Notice title="There is no guide for this">
      <Link to="/first-aid">See all first aid</Link>
    </Notice>
  );
}
