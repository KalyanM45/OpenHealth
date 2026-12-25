import { useMemo, useState, type KeyboardEvent } from "react";
import { useNavigate } from "react-router-dom";
import type { Condition } from "../api/types";
import { GUIDES } from "../firstAid";
import { TOOLS } from "../tools";

interface Hit {
  to: string;
  name: string;
  note: string;
}

/** One box for everything: conditions, first aid, tools, medicines and questions. */
function find(text: string, conditions: Condition[]): Hit[] {
  const q = text.trim().toLowerCase();
  if (q.length < 2) return [];
  const has = (...fields: string[]) => fields.some((f) => ` ${f.toLowerCase()}`.includes(` ${q}`));
  const checks = conditions.filter((c) => c.model && has(c.name, c.organ)).map((c) => ({ to: `/check/${c.id}`, name: c.name, note: "Detection" }));
  const guides = GUIDES.filter((g) => has(g.name, g.words ?? "")).map((g) => ({ to: `/first-aid/${g.id}`, name: g.name, note: "First aid" }));
  const tools = TOOLS.filter((t) => has(t.name)).map((t) => ({ to: t.path, name: t.name, note: "Tool" }));
  const ask = { to: `/ask?q=${encodeURIComponent(text.trim())}`, name: `Ask about “${text.trim()}”`, note: "Ask" };
  const medicine = { to: `/medicines?name=${encodeURIComponent(text.trim())}`, name: `Look up “${text.trim()}”`, note: "Medicines" };
  const isQuestion = q.includes("?") || q.split(/\s+/).length > 3;
  return [...checks.slice(0, 3), ...guides.slice(0, 3), ...tools.slice(0, 2), ...(isQuestion ? [ask] : [medicine, ask])];
}

export function Search({ conditions, onText }: { conditions: Condition[]; onText?: (text: string) => void }) {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [option, setOption] = useState(0);
  const hits = useMemo(() => find(text, conditions), [text, conditions]);

  const type = (value: string) => {
    setText(value);
    setOption(0);
    onText?.(value);
  };

  const onKeyDown = (e: KeyboardEvent) => {
    if (!hits.length) return;
    const move = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (move) setOption((o) => (o + move + hits.length) % hits.length);
    else if (e.key === "Enter") navigate(hits[option].to);
    else if (e.key === "Escape") type("");
    else return;
    e.preventDefault();
    e.stopPropagation();
  };

  return (
    <div className="find">
      <label htmlFor="find">Search or ask</label>
      <input
        id="find"
        type="search"
        role="combobox"
        aria-expanded={hits.length > 0}
        aria-controls="find-hits"
        aria-activedescendant={hits.length ? `hit-${option}` : undefined}
        autoComplete="off"
        value={text}
        onChange={(e) => type(e.target.value)}
        onKeyDown={onKeyDown}
        placeholder="Heart, ibuprofen, choking"
      />
      {hits.length > 0 && (
        <ul id="find-hits" role="listbox" aria-label="Matches">
          {hits.map((h, i) => (
            <li key={h.to} id={`hit-${i}`} role="option" aria-selected={i === option} onPointerEnter={() => setOption(i)} onClick={() => navigate(h.to)}>
              <span>{h.name}</span> <small>{h.note}</small>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
