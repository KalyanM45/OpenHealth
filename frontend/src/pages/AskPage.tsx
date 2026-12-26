import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import type { Answer } from "../api/types";
import { Composer, Log, useModel } from "../components/Chat";
import { source, useChat, type Message } from "../hooks/useChat";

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

type Topic = NonNullable<Answer["topic"]>;

/** The page itself, with the part that was asked about open. */
function Page({ topic }: { topic: Topic }) {
  const asked = topic.sections.filter((s) => s.asked);
  const open = asked.length ? asked : topic.sections.slice(0, 1);
  return (
    <>
      {open.map((s) => (
        <Section key={s.heading} {...s} />
      ))}
      <div className="folds">
        {topic.sections
          .filter((s) => !open.includes(s))
          .map((s, i) => (
            <details key={s.heading || i}>
              <summary>{s.heading || "More"}</summary>
              <div>
                <Section heading="" body={s.body} />
              </div>
            </details>
          ))}
      </div>
    </>
  );
}

/** Under a written answer: the page it is based on. Without a model, the page is the answer. */
function Based({ message: { answer, state, text } }: { message: Message }) {
  if (!answer || answer.crisis || ["waiting", "searching", "writing"].includes(state)) return null;
  const { topic, others } = answer;
  if (!topic) return state === "page" ? <p role="status">No page answers that. Try the name of the condition or symptom.</p> : null;
  return (
    <div className="based">
      {!text && <Page topic={topic} />}
      <p className="source">
        MedlinePlus: <a href={topic.url}>{topic.title}</a>
      </p>
      {others.length > 0 && (
        <p className="others">
          {others.map((o) => (
            <Link key={o} to={`/ask?q=${encodeURIComponent(o)}`}>
              {o}
            </Link>
          ))}
        </p>
      )}
    </div>
  );
}

/** Types the examples into the empty field, one after the other. */
function useExample(active: boolean): string {
  const [{ which, letters }, setAt] = useState({ which: 0, letters: 0 });
  const whole = EXAMPLES[which];
  const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  useEffect(() => {
    if (!active || still) return;
    const done = letters >= whole.length;
    const next = setTimeout(() => setAt(done ? { which: (which + 1) % EXAMPLES.length, letters: 0 } : { which, letters: letters + 1 }), done ? 2600 : 42);
    return () => clearTimeout(next);
  }, [active, still, which, letters, whole]);
  return still ? whole : whole.slice(0, letters);
}

export function AskPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const model = useModel();
  const { messages, busy, ask, begin, stop, again, clear } = useChat({ kind: "none" });
  const begun = messages.length > 0 || q.length > 1;
  const typed = useExample(!begun);
  const end = useRef<HTMLDivElement>(null);

  // A link with a question in it starts a new conversation.
  useEffect(() => {
    if (q.length > 1) begin(q);
  }, [q, begin]);

  // The newest question goes to the top, with its answer growing below it. The page does not move while someone reads.
  const newest = messages.filter((m) => m.role === "user").pop()?.id;
  useEffect(() => {
    if (messages.length > 2) end.current?.querySelector(".asked-this:nth-last-child(2)")?.scrollIntoView?.({ block: "start", behavior: "smooth" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [newest]);

  return (
    <div className={`page ask${begun ? " begun" : ""}`}>
      <h1 className="sr-only">Ask</h1>
      <div ref={end}>
        <Log messages={messages} onAgain={again} under={(m) => <Based message={m} />} />
      </div>
      <div className="ask-bar">
        <Composer
          label="Your question"
          placeholder={begun ? "Ask more" : typed}
          busy={busy}
          pictures={!!model?.model}
          onAsk={(question, images) => void ask(question, images)}
          onStop={stop}
        />
        {begun ? (
          <p>
            <button
              type="button"
              className="link"
              onClick={() => {
                clear();
                setParams({});
              }}
            >
              New conversation
            </button>
          </p>
        ) : (
          model?.model && (
            <p className="fine">
              {source(model.model, model.sent_to)}
              {model.web && ", with web search"}
            </p>
          )
        )}
      </div>
    </div>
  );
}
