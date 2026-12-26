import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "../api/client";
import type { Answer, ChatContext, WebPage } from "../api/types";
import { visit } from "../utils/visit";

export interface Message {
  id: number;
  role: "user" | "assistant";
  text: string;
  images?: string[];
  /** Emergency, crisis and the page that fits, found before any model writes. */
  answer?: Answer;
  /** Who wrote it, such as "Nemotron, at NVIDIA". */
  by?: string;
  /** What the model found on the web. */
  pages?: WebPage[];
  state: "waiting" | "searching" | "writing" | "done" | "stopped" | "unfinished" | "page" | "failed";
  problem?: string;
}

export const source = (model: string, sentTo: string | null) => `${model}, ${sentTo ? `at ${sentTo}` : "on this computer"}`;

/** What the model is told was said before. An answer that was a page has no words of its own. */
const said = (m: Message) => ({ role: m.role, text: m.text.trim() || (m.answer?.topic ? `(The MedlinePlus page "${m.answer.topic.title}")` : "(No answer)") });

const running = (m?: Message) => !!m && ["waiting", "searching", "writing"].includes(m.state);
const halted = (messages: Message[]) => messages.map((m) => (running(m) ? { ...m, state: "stopped" as const } : m));

let ids = 0;

export function useChat({ kind, id, text: facts }: ChatContext) {
  /** Coming back to a page finds its conversation again. */
  const place = `chat ${kind} ${id ?? ""}`;
  const [messages, setMessages] = useState<Message[]>(() => (visit.get(place) as Message[] | undefined) ?? []);
  const latest = useRef(messages);
  const current = useRef<AbortController>();

  const put = useCallback(
    (next: Message[]) => {
      latest.current = next;
      visit.set(place, next);
      setMessages(next);
    },
    [place],
  );

  const ask = useCallback(
    async (question: string, images: string[] = [], fresh = false) => {
      current.current?.abort();
      const control = (current.current = new AbortController());
      const reply: Message = { id: ++ids, role: "assistant", text: "", state: "waiting" };
      const before = fresh ? [] : latest.current;
      const asked = [...before, { id: ++ids, role: "user" as const, text: question, images, state: "done" as const }];
      put([...asked, reply]);
      const change = (part: Partial<Message>) => {
        if (current.current === control) put(latest.current.map((m) => (m.id === reply.id ? Object.assign(reply, part) && { ...reply } : m)));
      };
      try {
        const body = { messages: asked.slice(-15).map(said), context: { kind, id: id ?? "", text: facts ?? "" }, images };
        for await (const event of api.chat(body, control.signal)) {
          if (event.type === "start") change({ answer: event.answer });
          else if (event.type === "searching") change({ state: "searching" });
          else if (event.type === "pages") change({ pages: event.pages });
          else if (event.type === "model") change({ by: source(event.model, event.sent_to), state: "writing" });
          else if (event.type === "text") change({ text: reply.text + event.text });
          else if (event.type === "no_model") change({ state: "page" });
          else if (event.type === "unfinished") change({ state: "unfinished" });
          else if (running(reply)) change({ state: "done" });
        }
        // The connection closed without saying that the answer was complete.
        if (running(reply)) change({ state: "unfinished" });
      } catch (e) {
        if (control.signal.aborted) return;
        change({ state: "failed", problem: e instanceof ApiError ? e.message : "The answer broke off. Please try again." });
      }
    },
    [kind, id, facts, put],
  );

  const stop = useCallback(() => {
    current.current?.abort();
    put(halted(latest.current));
  }, [put]);

  const again = useCallback(() => {
    const at = latest.current.map((m) => m.role).lastIndexOf("user");
    const { text, images } = latest.current[at];
    put(latest.current.slice(0, at));
    void ask(text, images);
  }, [ask, put]);

  const clear = useCallback(() => {
    current.current?.abort();
    put([]);
  }, [put]);

  useEffect(
    () => () => {
      current.current?.abort();
      visit.set(place, halted(latest.current));
    },
    [place],
  );

  /** For a question in the address. Going back to it shows the answer that is already there. */
  const begin = useCallback(
    (question: string) => {
      const [first, reply] = (visit.get(place) as Message[] | undefined) ?? [];
      if (first?.text !== question || reply?.state === "stopped") void ask(question, [], true);
    },
    [ask, place],
  );

  const last = messages[messages.length - 1];
  return { messages, busy: running(last), ask, begin, stop, again, clear };
}
