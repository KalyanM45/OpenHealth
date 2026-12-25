import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useBodyView } from "../components/Shell";
import { List, Notice } from "../components/ui";
import { GUIDES, emergencyNumber, type Guide } from "../firstAid";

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
        {on ? "Stop the beat" : "Start the beat"}
      </button>
      <span>{on ? <b key={count}>{count || ""}</b> : `Push on every click, ${BEATS_PER_MINUTE} a minute.`}</span>
    </p>
  );
}

function Steps({ guide }: { guide: Guide }) {
  useBodyView(guide.organ);
  const number = emergencyNumber();
  return (
    <div className="page aid">
      <p>
        <Link to="/first-aid">All first aid</Link>
      </p>
      <h1>{guide.name}</h1>
      <p className="lede">{guide.signs}</p>
      {guide.call === "now" && (
        <a className="button call" href={`tel:${number}`}>
          Call {number} now
        </a>
      )}
      {guide.call === "if" && (
        <p className="call-if">
          <a href={`tel:${number}`}>Call {number}</a> if {guide.callIf}.
        </p>
      )}
      <ol className="steps">
        {guide.steps.map((s) => (
          <li key={s}>{s}</li>
        ))}
      </ol>
      {guide.beat && <Beat />}
      {guide.never && (
        <section className="warning">
          <h2>Do not</h2>
          <ul>
            {guide.never.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
        </section>
      )}
      {guide.also?.map((a) => (
        <section key={a.title}>
          <h2>{a.title}</h2>
          {a.steps.length > 1 ? <List items={a.steps} ordered /> : <p>{a.steps[0]}</p>}
        </section>
      ))}
    </div>
  );
}

function Choose() {
  const [query, setQuery] = useState("");
  const [over, setOver] = useState("Heart");
  useBodyView(over);
  const q = query.trim().toLowerCase();
  const found = GUIDES.filter((g) => `${g.name} ${g.words ?? ""} ${g.signs}`.toLowerCase().includes(q));
  return (
    <div className="page">
      <h1>What has happened?</h1>
      <label className="filter">
        <span>Find it</span>
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Burn, fit, snake" />
      </label>
      <ul className="choices">
        {found.map((g) => (
          <li key={g.id} onPointerEnter={() => setOver(g.organ)}>
            <Link to={`/first-aid/${g.id}`} onFocus={() => setOver(g.organ)}>
              <strong>{g.name}</strong>
            </Link>
          </li>
        ))}
      </ul>
      {!found.length && (
        <p role="status">
          Nothing matches. If someone is in danger, call <a href={`tel:${emergencyNumber()}`}>{emergencyNumber()}</a>.
        </p>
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
