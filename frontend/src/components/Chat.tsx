import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Link, useLocation } from "react-router-dom";
import { api } from "../api/client";
import type { Answer, ChatContext } from "../api/types";
import { GUIDES, emergencyNumber } from "../firstAid";
import { useAsync } from "../hooks/useAsync";
import { source, useChat, type Message } from "../hooks/useChat";
import { shrink } from "../utils/picture";

/** Paragraphs and lists. Anything else a model writes stays plain text, so nothing it says can become a link or a picture. */
export function Prose({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  let points: string[] = [];
  const close = () => {
    if (points.length)
      blocks.push(
        <ul key={blocks.length}>
          {points.map((p, i) => (
            <li key={i}>{p}</li>
          ))}
        </ul>,
      );
    points = [];
  };
  for (const raw of text.replace(/\*\*|__/g, "").split("\n")) {
    const line = raw.trim();
    const point = /^(?:[-•*]|\d+[.)])\s+(.*)/.exec(line);
    if (point) points.push(point[1]);
    else if (line) {
      close();
      blocks.push(<p key={blocks.length}>{line.replace(/^#+\s*/, "")}</p>);
    }
  }
  close();
  return <div className="prose">{blocks}</div>;
}

/** Comes from fixed rules on the server, before and without any model. */
export function Urgent({ answer }: { answer: Answer }) {
  const { pathname } = useLocation();
  const number = emergencyNumber();
  const call = <a href={`tel:${number}`}>{number}</a>;
  const guide = GUIDES.find((g) => g.id === answer.emergency);
  if (answer.crisis)
    return (
      <div className="warning" role="alert">
        <h2>You do not have to handle this alone</h2>
        <p>
          If you might act on these thoughts, call {call} now, or ask someone to stay with you. To talk to someone, find a free helpline in your country at{" "}
          <a href="https://findahelpline.com">findahelpline.com</a>.
        </p>
      </div>
    );
  if (!guide || pathname === `/first-aid/${guide.id}`) return null;
  return (
    <div className="warning" role="alert">
      <h2>If this is happening now</h2>
      <p>
        Call {call}, then follow <Link to={`/first-aid/${guide.id}`}>{guide.name}</Link>.
      </p>
    </div>
  );
}

interface LogProps {
  messages: Message[];
  onAgain: () => void;
  /** Shown under an answer, such as the page it is based on. */
  under?: (message: Message) => ReactNode;
}

export function Log({ messages, onAgain, under }: LogProps) {
  const last = messages[messages.length - 1];
  return (
    <ol className="log">
      {messages.map((m) =>
        m.role === "user" ? (
          <li key={m.id} className="asked-this">
            {m.images?.map((src) => (
              <img key={src} src={src} alt="The picture you sent" />
            ))}
            <p>{m.text}</p>
          </li>
        ) : (
          <li key={m.id} className="answer" aria-busy={["waiting", "searching", "writing"].includes(m.state)}>
            {m.answer && <Urgent answer={m.answer} />}
            {(m.state === "waiting" || m.state === "searching") && !m.answer?.crisis && (
              <p className="thinking" role="status">
                <span className={m.state === "searching" ? "" : "sr-only"}>{m.state === "searching" ? "Searching the web" : "Writing an answer"}</span>
              </p>
            )}
            {m.text && <Prose text={m.text} />}
            {m.state === "failed" && (
              <p className="problem" role="alert">
                {m.problem}
              </p>
            )}
            {m.state === "unfinished" && <p className="problem">The answer broke off.</p>}
            {m === last && ["failed", "unfinished", "stopped"].includes(m.state) && (
              <button type="button" className="link" onClick={onAgain}>
                Try again
              </button>
            )}
            {m.text && m.by && m.state !== "writing" && <p className="fine">{m.by}</p>}
            {m.pages && m.state !== "writing" && m.state !== "searching" && (
              <p className="pages">
                {m.pages.map((p) => (
                  <a key={p.url} href={p.url} title={p.title} target="_blank" rel="noreferrer">
                    {p.site}
                  </a>
                ))}
              </p>
            )}
            {under?.(m)}
          </li>
        ),
      )}
    </ol>
  );
}

/** Letters in one question. */
const MAX = 2000;

interface ComposerProps {
  label: string;
  placeholder: string;
  busy: boolean;
  /** Models read pictures. The page search does not. */
  pictures: boolean;
  autoFocus?: boolean;
  onAsk: (question: string, images: string[]) => void;
  onStop: () => void;
}

export function Composer({ label, placeholder, busy, pictures, autoFocus, onAsk, onStop }: ComposerProps) {
  const id = useId();
  const [text, setText] = useState("");
  const [picture, setPicture] = useState<string>();
  const [problem, setProblem] = useState(false);
  const field = useRef<HTMLTextAreaElement>(null);
  const file = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (autoFocus) field.current?.focus();
  }, [autoFocus]);

  const attach = async (chosen: File | undefined) => {
    if (!chosen) return;
    setProblem(false);
    try {
      setPicture(await shrink(chosen));
      field.current?.focus();
    } catch {
      setProblem(true);
    }
    if (file.current) file.current.value = "";
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const question = text.trim() || (picture ? "What does this picture show?" : "");
    if (busy) return;
    if (question.length < 2) return field.current?.focus();
    onAsk(question, picture ? [picture] : []);
    setText("");
    setPicture(undefined);
  };

  return (
    <form
      className="composer"
      onSubmit={submit}
      onPaste={(e) => {
        const image = pictures && [...e.clipboardData.files].find((f) => f.type.startsWith("image/"));
        if (image) {
          e.preventDefault();
          void attach(image);
        }
      }}
    >
      {picture && (
        <p className="attached">
          <img src={picture} alt="The picture you are sending" />
          <button type="button" className="link" onClick={() => setPicture(undefined)}>
            Remove
          </button>
        </p>
      )}
      {problem && (
        <p className="problem" role="alert">
          That picture could not be opened. Use a JPG or PNG.
        </p>
      )}
      <label htmlFor={id} className="sr-only">
        {label}
      </label>
      <textarea
        id={id}
        ref={field}
        rows={1}
        maxLength={MAX}
        className={text.length > 140 ? "long" : undefined}
        value={text}
        placeholder={placeholder}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key !== "Enter" || e.shiftKey || e.nativeEvent.isComposing) return;
          e.preventDefault();
          e.currentTarget.form!.requestSubmit();
        }}
      />
      {text.length > MAX - 300 && (
        <p className="fine" role="status">
          {text.length === MAX ? `Only the first ${MAX} letters fit` : `${MAX - text.length} letters left`}
        </p>
      )}
      <div className="composer-foot">
        {pictures && (
          <button type="button" className="button quiet" onClick={() => file.current!.click()}>
            Picture
          </button>
        )}
        {busy ? (
          <button type="button" className="button" onClick={onStop}>
            Stop
          </button>
        ) : (
          <button type="submit" className="button">
            Ask
          </button>
        )}
      </div>
      <input ref={file} type="file" accept="image/*" hidden data-testid="picture" onChange={(e) => attach(e.target.files?.[0])} />
    </form>
  );
}

export const useModel = () => useAsync(() => api.chatStatus(), []).data;

interface SideChatProps {
  context: ChatContext;
  /** Such as "Ask about this scan". */
  title: string;
  starters: string[];
  /** The starters stand on the page itself, instead of one button that opens the chat. */
  inline?: boolean;
  /** Where something else matters more, such as first aid steps. */
  quiet?: boolean;
}

/** A conversation about what is on the screen. It opens beside the page, so the scan, list or steps stay in view. */
export function SideChat({ context, title, starters, inline, quiet }: SideChatProps) {
  const model = useModel();
  const { messages, busy, ask, stop, again, clear } = useChat(context);
  const [open, setOpen] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);
  const log = useRef<HTMLDivElement>(null);
  /** A new question goes to the top and its answer grows below it, so nobody loses the beginning. */
  const newest = messages.filter((m) => m.role === "user").pop()?.id;
  useEffect(() => {
    const question = log.current?.querySelector<HTMLElement>(".asked-this:nth-last-child(2)");
    if (question) log.current!.scrollTop = question.offsetTop;
  }, [newest, open]);

  if (!model?.model) return null;
  const close = () => {
    setOpen(false);
    requestAnimationFrame(() => opener.current?.focus());
  };
  const send = (question: string, images: string[] = []) => {
    setOpen(true);
    void ask(question, images);
  };
  return (
    <>
      <div className="ask-this no-print">
        {inline &&
          starters.map((q) => (
            <button key={q} type="button" className="button quiet" onClick={() => send(q)}>
              {q}
            </button>
          ))}
        <button
          type="button"
          ref={opener}
          className={`button${quiet || inline ? " quiet" : ""}`}
          aria-expanded={open}
          onClick={() => (open ? close() : setOpen(true))}
        >
          {title}
        </button>
      </div>
      {open &&
        createPortal(
          <aside className="side-chat no-print" aria-label={title} onKeyDown={(e) => e.key === "Escape" && close()}>
            <header>
              <h2>{title}</h2>
              {messages.length > 0 && (
                <button type="button" className="link" onClick={clear}>
                  Clear
                </button>
              )}
              <button type="button" className="link" onClick={close}>
                Close
              </button>
            </header>
            <div ref={log} className="side-log">
              {messages.length ? (
                <Log messages={messages} onAgain={again} />
              ) : (
                <ul className="starters">
                  {starters.map((s) => (
                    <li key={s}>
                      <button type="button" onClick={() => send(s)}>
                        {s}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <Composer label={title} placeholder="Your question" busy={busy} pictures={context.kind !== "first-aid"} autoFocus onAsk={send} onStop={stop} />
            <p className="fine">Answers by {source(model.model, model.sent_to)}. They can be wrong.</p>
          </aside>,
          document.body,
        )}
    </>
  );
}
