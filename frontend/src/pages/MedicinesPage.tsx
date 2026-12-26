import { useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { ApiError, api } from "../api/client";
import { SideChat } from "../components/Chat";
import { PackSides } from "../components/Scenes";
import type { Medicine } from "../api/types";
import { Loading, Swap } from "../components/ui";
import { useAsync } from "../hooks/useAsync";

const EXAMPLE = "Paracetamol";
const LONG = 420;
/** Open on arrival. */
const FIRST = 1;

function Part({ title, text, open }: { title: string; text: string; open: boolean }) {
  const [all, setAll] = useState(false);
  // Cut at the end of a sentence, and always say that it was cut.
  const end = text.length > LONG ? text.lastIndexOf(". ", LONG) + 1 || text.lastIndexOf(" ", LONG) : text.length;
  const shown = all ? text : text.slice(0, end);
  const points = shown
    .split(/(?:^|\s)•\s/)
    .map((p) => p.trim())
    .filter(Boolean);
  return (
    <details open={open} className={title === "Serious warning" ? "serious" : undefined}>
      <summary>{title}</summary>
      {points.length > 2 ? (
        <ul>
          {points.map((p, i) => (
            <li key={i}>{p}</li>
          ))}
        </ul>
      ) : (
        <p>{points.join(" ")}</p>
      )}
      {end < text.length && (
        <button type="button" className="link" onClick={() => setAll(!all)}>
          {all ? "Show less" : "Show all of it"}
        </button>
      )}
    </details>
  );
}

/** Medicines that are not sold as one product: what each label says about the others. */
function Together({ medicine: { several, mentions }, onLook }: { medicine: Medicine; onLook: (name: string) => void }) {
  return (
    <article className="medicine together">
      <h2>{several.join(" and ")}</h2>
      {mentions.map((m) => (
        <section key={m.medicine + m.about}>
          <h3>
            The {m.medicine} label on {m.about}
          </h3>
          <p>{m.text}</p>
        </section>
      ))}
      <p>
        {mentions.length ? "Before taking them together, ask a pharmacist." : "The labels do not name each other. That does not make them safe together, so ask a pharmacist."}
      </p>
      <p>
        {several.map((n) => (
          <button key={n} type="button" className="button quiet spaced" onClick={() => onLook(n)}>
            {n}
          </button>
        ))}
      </p>
    </article>
  );
}

function Label({ medicine, onLook }: { medicine: Medicine; onLook: (name: string) => void }) {
  const { label, ingredients, asked, close, several } = medicine;
  if (!ingredients.length)
    return (
      <p className="lede" role="status">
        No medicine called “{asked}” was found.{" "}
        {close?.length ? (
          <>
            Did you mean{" "}
            {close.map((n) => (
              <button key={n} type="button" className="link spaced" onClick={() => onLook(n)}>
                {n}
              </button>
            ))}
          </>
        ) : (
          "Try the active ingredient printed on the pack."
        )}
      </p>
    );
  if (several?.length) return <Together medicine={medicine} onLook={onLook} />;
  const names = ingredients.join(" and ");
  return (
    <article className="medicine">
      <h2>{names}</h2>
      {label && (
        <SideChat
          context={{ kind: "medicine", id: asked }}
          title="Ask about this medicine"
          starters={["Can I drink alcohol with it?", "What should I not take with it?", "What if I miss a dose?", "What are the side effects?"]}
        />
      )}
      {names !== asked.toLowerCase() && (
        <p>{medicine.synonym ? `The US name for ${asked}.` : `“${asked}” contains ${names}. Brand names differ by country.`}</p>
      )}
      {label ? (
        <>
          <p>{label.over_the_counter ? "No prescription needed in the US" : "Prescription needed in the US"}</p>
          <div className="leaflet">
            {label.parts.map((p, i) => (
              <Part key={p.title} {...p} open={i < FIRST} />
            ))}
          </div>
          <p className="fine">
            <a href={label.url}>
              {label.product}
              {label.maker && `, ${label.maker}`}, DailyMed
            </a>
          </p>
        </>
      ) : (
        <p>There is no US label for this medicine.</p>
      )}
    </article>
  );
}

export function MedicinesPage() {
  const [params, setParams] = useSearchParams();
  const name = params.get("name") ?? "";
  const [text, setText] = useState(name);
  const [names, setNames] = useState<string[]>([]);
  const [photo, setPhoto] = useState<{ busy?: boolean; found?: string[]; problem?: string }>({});
  const file = useRef<HTMLInputElement>(null);
  const { data, error, loading } = useAsync(() => (name ? api.medicine(name) : Promise.resolve(undefined)), [name]);

  useEffect(() => setText(name), [name]);

  useEffect(() => {
    if (text.trim().length < 2 || text === name) return setNames([]);
    let live = true;
    const wait = setTimeout(() => {
      api.medicineNames(text).then(
        (n) => live && setNames(n),
        () => undefined,
      );
    }, 120);
    return () => {
      live = false;
      clearTimeout(wait);
    };
  }, [text, name]);

  const look = (value: string) => {
    if (value.trim().length > 1) setParams({ name: value.trim() });
  };

  const read = async (chosen: File | undefined) => {
    if (!chosen) return;
    setPhoto({ busy: true });
    try {
      const { names: found } = await api.readPack(chosen);
      setPhoto({ found });
      if (found.length === 1) look(found[0]);
    } catch (e) {
      setPhoto({ problem: e instanceof ApiError ? e.message : "The photo could not be read." });
    }
    if (file.current) file.current.value = "";
  };

  return (
    <div className={`page medicines${name ? " opened" : ""}`}>
      <h1 className="sr-only">Medicines</h1>
      <form
        className="pack"
        role="search"
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          look(text || EXAMPLE);
        }}
      >
        <label htmlFor="medicine" className="sr-only">
          Name on the pack
        </label>
        <input
          id="medicine"
          type="search"
          list="medicine-names"
          autoComplete="off"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={EXAMPLE}
          className={text.length > 14 ? "long" : undefined}
        />
        <datalist id="medicine-names">
          {names.map((n) => (
            <option key={n} value={n} />
          ))}
        </datalist>
        <div className="pack-foot">
          <button type="submit" className="button">
            Look up
          </button>
          <button type="button" className="button quiet" onClick={() => file.current!.click()} disabled={photo.busy}>
            <Swap on={!!photo.busy}>{["Photo", "Reading…"]}</Swap>
          </button>
        </div>
        <PackSides />
        <input ref={file} type="file" accept="image/*" hidden data-testid="pack" onChange={(e) => read(e.target.files?.[0])} />
      </form>

      {photo.problem && (
        <p className="problem" role="alert">
          {photo.problem}
        </p>
      )}
      {photo.found?.length === 0 && <p role="status">No medicine name could be read. Try the side with the name on it.</p>}
      {photo.found && photo.found.length > 1 && (
        <p role="status">
          The pack mentions{" "}
          {photo.found.map((n) => (
            <button key={n} type="button" className="link spaced" onClick={() => look(n)}>
              {n}
            </button>
          ))}
          Which one is it?
        </p>
      )}

      {error ? (
        <p className="problem" role="alert">
          {error.message}
        </p>
      ) : name && loading ? (
        <Loading>Finding the label</Loading>
      ) : (
        data && <Label key={data.asked} medicine={data} onLook={look} />
      )}
    </div>
  );
}
