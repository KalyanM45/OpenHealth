import { useState, type FormEvent } from "react";
import type { FieldError } from "../api/client";
import type { Condition, FeatureField } from "../api/types";

type Values = Record<string, string>;

export function validate(fields: FeatureField[], values: Values): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const f of fields) {
    const raw = (values[f.name] ?? "").trim();
    const n = Number(raw);
    if (raw === "") errors[f.name] = "Enter a value";
    else if (!Number.isFinite(n)) errors[f.name] = "Enter a number";
    else if (f.min !== null && n < f.min) errors[f.name] = `Must be ${f.min} or more`;
    else if (f.max !== null && n > f.max) errors[f.name] = `Must be ${f.max} or less`;
  }
  return errors;
}

/** The scale covers the usual values with room either side, so the band is readable. */
function scaleFor(f: FeatureField, typical?: [number, number]): [number, number] {
  const low = f.min ?? 0;
  const high = f.max ?? 100;
  if (!typical) return [low, high];
  const room = Math.max((typical[1] - typical[0]) * 1.6, f.step * 10);
  return [Math.max(low, typical[0] - room), Math.min(high, typical[1] + room)];
}

function Gauge({ field: f, typical, value, error, onChange }: {
  field: FeatureField;
  typical?: [number, number];
  value: string;
  error?: string;
  onChange: (value: string) => void;
}) {
  const id = `f-${f.name}`;
  const [low, high] = scaleFor(f, typical);
  const at = (v: number) => `${Math.min(100, Math.max(0, ((v - low) / (high - low)) * 100))}%`;
  return (
    <div className={`gauge${error ? " invalid" : ""}`}>
      <label htmlFor={id}>
        {f.label}
        {f.unit && <span> {f.unit}</span>}
      </label>
      <div className="gauge-line">
        {typical && <i style={{ left: at(typical[0]), right: `calc(100% - ${at(typical[1])})` }} />}
        <input
          type="range"
          aria-label={`${f.label}, slider`}
          tabIndex={-1}
          min={low}
          max={high}
          step={f.step}
          className={value === "" ? "unset" : ""}
          value={value === "" ? (low + high) / 2 : Number(value)}
          onChange={(e) => onChange(e.target.value)}
        />
      </div>
      <input
        id={id}
        type="number"
        inputMode="decimal"
        step="any"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        aria-invalid={!!error}
        aria-describedby={error || f.help ? `${id}-note` : undefined}
      />
      {(error || f.help) && (
        <p id={`${id}-note`} className={error ? "gauge-error" : "gauge-help"}>
          {error ?? f.help}
        </p>
      )}
    </div>
  );
}

function Choice({ field: f, value, error, onChange }: { field: FeatureField; value: string; error?: string; onChange: (value: string) => void }) {
  return (
    <fieldset className={`choice${error ? " invalid" : ""}`}>
      <legend>{f.label}</legend>
      <div>
        {f.options!.map((o, i) => (
          <label key={o.value}>
            <input id={i === 0 ? `f-${f.name}` : undefined} type="radio" name={f.name} checked={value === String(o.value)} onChange={() => onChange(String(o.value))} />
            <span>{o.label}</span>
          </label>
        ))}
      </div>
      {error && <p className="gauge-error">Choose one</p>}
    </fieldset>
  );
}

interface Props {
  condition: Condition;
  busy: boolean;
  serverErrors: FieldError[];
  onSubmit: (values: Record<string, number>) => void;
}

export function ValueForm({ condition, busy, serverErrors, onSubmit }: Props) {
  const fields = condition.features;
  const [values, setValues] = useState<Values>(() => Object.fromEntries(fields.map((f) => [f.name, ""])));
  const [touched, setTouched] = useState<Record<string, string>>({});
  const errors: Record<string, string> = { ...Object.fromEntries(serverErrors.map((e) => [e.field, e.message])), ...touched };

  const groups = new Map<string, FeatureField[]>();
  for (const f of fields) groups.set(f.group, [...(groups.get(f.group) ?? []), f]);

  const set = (name: string) => (value: string) => {
    setValues((v) => ({ ...v, [name]: value }));
    setTouched((t) => Object.fromEntries(Object.entries(t).filter(([k]) => k !== name)));
  };

  const fillExample = () => {
    setValues(Object.fromEntries(fields.map((f) => [f.name, String(f.default)])));
    setTouched({});
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const found = validate(fields, values);
    setTouched(found);
    const first = Object.keys(found)[0];
    if (first) document.getElementById(`f-${first}`)?.focus();
    else onSubmit(Object.fromEntries(Object.entries(values).map(([k, v]) => [k, Number(v)])));
  };

  return (
    <form className="values" onSubmit={submit} noValidate>
      <p className="values-key">
        <i aria-hidden="true" /> Typical range.{" "}
        <button type="button" className="link" onClick={fillExample}>
          Fill in an example
        </button>
      </p>
      {[...groups].map(([group, members]) => (
        <section key={group}>
          <h2>{group}</h2>
          {members.map((f) =>
            f.options ? (
              <Choice key={f.name} field={f} value={values[f.name]} error={errors[f.name]} onChange={set(f.name)} />
            ) : (
              <Gauge key={f.name} field={f} typical={condition.typical[f.name]} value={values[f.name]} error={errors[f.name]} onChange={set(f.name)} />
            ),
          )}
        </section>
      ))}
      <button type="submit" className="button" disabled={busy}>
        {busy ? "Checking" : "Check these values"}
      </button>
    </form>
  );
}
