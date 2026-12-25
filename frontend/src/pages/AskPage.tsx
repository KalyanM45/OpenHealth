import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { Answer } from "../api/types";
import { useBodyView } from "../components/Shell";
import { Loading } from "../components/ui";
import { GUIDES, emergencyNumber } from "../firstAid";
import { useAsync } from "../hooks/useAsync";

/** MedlinePlus subject area to body part. The first that matches wins. */
const ORGANS: [RegExp, string][] = [
  [/brain|mental|sleep/i, "Brain"],
  [/eyes/i, "Eyes"],
  [/teeth/i, "Teeth"],
  [/ear, nose/i, "Throat"],
  [/lungs/i, "Lungs"],
  [/heart/i, "Heart"],
  [/kidney/i, "Kidneys"],
  [/digestive/i, "Bowel"],
  [/diabetes|endocrine/i, "Pancreas"],
  [/female|pregnan/i, "Womb"],
  [/male repro/i, "Prostate"],
  [/bones/i, "Bones"],
  [/skin/i, "Skin"],
  [/immune|infection/i, "Blood"],
];
const organOf = (groups: string[]) => ORGANS.find(([pattern]) => groups.some((g) => pattern.test(g)))?.[1];

const EXAMPLES = ["What are the symptoms of migraine?", "How can I lower my blood pressure?", "What causes kidney stones?"];

function Section({ heading, body }: { heading: string; body: (string | string[])[] }) {
  return (
    <section>
      {heading && <h2>{heading}</h2>}
      {body.map((block, i) =>
        typeof block === "string" ? (
          <p key={i}>{block}</p>
        ) : (
          <ul key={i}>
            {block.map((point, j) => (
              <li key={j}>{point}</li>
            ))}
          </ul>
        ),
      )}
    </section>
  );
}

function Reply({ answer }: { answer: Answer }) {
  const guide = GUIDES.find((g) => g.id === answer.emergency);
  const { topic } = answer;
  const asked = topic?.sections.filter((s) => s.asked) ?? [];
  const [first, ...rest] = topic ? (asked.length ? [...asked, ...topic.sections.filter((s) => !s.asked)] : topic.sections) : [];
  const open = asked.length > 1 ? rest.slice(0, asked.length - 1) : [];
  const folded = rest.slice(open.length);
  useBodyView(guide?.organ ?? organOf(topic?.groups ?? []) ?? "Brain");

  return (
    <article className="reply">
      {answer.crisis && (
        <div className="warning" role="alert">
          <h2>You do not have to handle this alone</h2>
          <p>
            If you might act on these thoughts, call <a href={`tel:${emergencyNumber()}`}>{emergencyNumber()}</a> now, or ask someone to stay
            with you. To talk to someone, find a free helpline in your country at <a href="https://findahelpline.com">findahelpline.com</a>.
          </p>
        </div>
      )}
      {guide && !answer.crisis && (
        <div className="warning" role="alert">
          <h2>If this is happening now</h2>
          <p>
            Call <a href={`tel:${emergencyNumber()}`}>{emergencyNumber()}</a>, then follow <Link to={`/first-aid/${guide.id}`}>{guide.name}</Link>.
          </p>
        </div>
      )}
      {answer.written && (
        <div className="written">
          <p>{answer.written}</p>
          <p className="fine">Written by an AI model from the page below.</p>
        </div>
      )}
      {topic && first ? (
        <>
          <p className="source">
            Source: <a href={topic.url}>{topic.title}</a>, MedlinePlus
          </p>
          <Section {...first} />
          {open.map((s) => (
            <Section key={s.heading} {...s} />
          ))}
          <div className="label">
            {folded.map((s, i) => (
              <details key={s.heading || i}>
                <summary>{s.heading || "More"}</summary>
                <Section heading="" body={s.body} />
              </details>
            ))}
          </div>
          {answer.others.length > 0 && (
            <p>
              Close to this:{" "}
              {answer.others.map((o) => (
                <Link key={o} className="spaced" to={`/ask?q=${encodeURIComponent(o)}`}>
                  {o}
                </Link>
              ))}
            </p>
          )}
        </>
      ) : (
        !answer.crisis && (
          <p className="lede" role="status">
            No page clearly answers that. Try naming the condition or symptom, such as “back pain” or “anaemia”.
          </p>
        )
      )}
    </article>
  );
}

export function AskPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const [text, setText] = useState(q);
  const { data, error, loading } = useAsync(() => (q.length > 1 ? api.ask(q) : Promise.resolve(undefined)), [q]);
  useBodyView("Brain");
  useEffect(() => setText(q), [q]);

  return (
    <div className="page">
      <h1>Ask about your health</h1>
      <form
        className="ask-line"
        role="search"
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          if (text.trim().length > 1) setParams({ q: text.trim() });
        }}
      >
        <label htmlFor="question">Your question</label>
        <input id="question" type="search" autoComplete="off" maxLength={400} value={text} onChange={(e) => setText(e.target.value)} />
        <button type="submit" className="button">
          Ask
        </button>
      </form>
      {error ? (
        <p className="problem" role="alert">
          {error.message}
        </p>
      ) : q && loading ? (
        <Loading>Looking it up</Loading>
      ) : data ? (
        <Reply key={data.question} answer={data} />
      ) : (
          <ul className="examples">
            {EXAMPLES.map((e) => (
              <li key={e}>
                <Link to={`/ask?q=${encodeURIComponent(e)}`}>{e}</Link>
              </li>
            ))}
          </ul>

      )}
    </div>
  );
}
