import { useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { ApiError, api } from "../api/client";
import type { Medicine } from "../api/types";
import { useBodyView } from "../components/Shell";
import { Loading } from "../components/ui";
import { useAsync } from "../hooks/useAsync";

const LONG = 420;
/** Open on arrival: what someone needs before taking it. */
const FIRST = 4;

function Part({ title, text, open }: { title: string; text: string; open: boolean }) {
  const [all, setAll] = useState(false);
  // Cut at the end of a sentence, and always say that it was cut.
  const end = text.length > LONG ? text.lastIndexOf(". ", LONG) + 1 || text.lastIndexOf(" ", LONG) : text.length;
  const shown = all ? text : text.slice(0, end);
  const points = shown.split(" • ").map((p) => p.trim()).filter(Boolean);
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
        <p>{shown}</p>
      )}
      {end < text.length && (
        <button type="button" className="link" onClick={() => setAll(!all)}>
          {all ? "Show less" : "This part continues. Show all of it"}
        </button>
      )}
    </details>
  );
}

function Label({ medicine }: { medicine: Medicine }) {
  const { label, ingredients, asked } = medicine;
  if (!ingredients.length)
    return (
      <p className="lede" role="status">
        No medicine called “{asked}” was found. Try the active ingredient printed on the pack.
      </p>
    );
  const names = ingredients.join(" and ");
  return (
    <article className="medicine">
      <h2>{names}</h2>
      {names !== asked.toLowerCase() && (
        <p>
          {medicine.synonym
            ? `The US name for ${asked}.`
            : `“${asked}” contains ${names}. Brand names differ by country, so check your pack.`}
        </p>
      )}
      {label ? (
        <>
          <p>{label.over_the_counter ? "Sold without a prescription in the US." : "Needs a prescription in the US."}</p>
          <div className="label">
            {label.parts.map((p, i) => (
              <Part key={p.title} {...p} open={i < FIRST} />
            ))}
          </div>
          <p className="fine">
            From the US label of {label.product}
            {label.maker && `, ${label.maker}`}
            {label.updated && `, updated ${label.updated}`}. <a href={label.url}>Read the full label on DailyMed</a>
          </p>
        </>
      ) : (
        <p>There is no US label for this medicine. Ask a pharmacist, or read the leaflet in the pack.</p>
      )}
    </article>
  );
}

export function MedicinesPage() {
  // Where most medicines are processed.
  useBodyView("Liver");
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
    <div className="page">
      <h1>What is this medicine?</h1>
      <form
        className="ask-line"
        role="search"
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          look(text);
        }}
      >
        <label htmlFor="medicine">Name on the pack</label>
        <input
          id="medicine"
          type="search"
          list="medicine-names"
          autoComplete="off"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paracetamol, metformin, Augmentin"
        />
        <datalist id="medicine-names">
          {names.map((n) => (
            <option key={n} value={n} />
          ))}
        </datalist>
        <button type="submit" className="button">
          Look up
        </button>
        <button type="button" className="button quiet" onClick={() => file.current!.click()} disabled={photo.busy}>
          {photo.busy ? "Reading the pack" : "Use a photo"}
        </button>
        <input ref={file} type="file" accept="image/*" hidden data-testid="pack" onChange={(e) => read(e.target.files?.[0])} />
      </form>

      {photo.problem && (
        <p className="problem" role="alert">
          {photo.problem}
        </p>
      )}
      {photo.found?.length === 0 && (
        <p role="status">No medicine name could be read. Photograph the side with the name on it, flat and in good light, or type the name.</p>
      )}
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
      ) : data ? (
        <Label key={data.asked} medicine={data} />
      ) : (
        <p>Loose tablets cannot be identified from a photo.</p>
      )}
    </div>
  );
}
