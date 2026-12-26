import { useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import type { DietPlan, Food } from "../api/types";
import { SideChat } from "../components/Chat";
import { List, Loading, Notice } from "../components/ui";
import { useAsync } from "../hooks/useAsync";

const FIRST = 10;

/** "5.5 g fibre" as a number and what it counts. Other reasons, such as "salted", have no amount and get no bar. */
function amount(why: string | undefined): { value: number; of: string } {
  const [, number, of] = /^(?:only )?([\d.]+)\s*(.+)$/.exec(why ?? "") ?? [];
  return { value: Number(number ?? 0), of: of ?? "" };
}

function Side({ title, foods, className }: { title: string; foods: Food[]; className: string }) {
  const [all, setAll] = useState(false);
  const bars = useMemo(() => {
    const rows = foods.map((f) => ({ ...f, ...amount(f.why[0]) }));
    const most = new Map<string, number>();
    for (const r of rows) most.set(r.of, Math.max(most.get(r.of) ?? 0, r.value));
    return rows
      .map((r) => ({ ...r, share: r.value / (most.get(r.of) || 1) }))
      .sort((a, b) => Number(!a.of) - Number(!b.of) || a.of.localeCompare(b.of) || b.value - a.value);
  }, [foods]);
  // A few of every nutrient first, instead of ten of the same.
  const nutrients = [...new Set(bars.map((b) => b.of))];
  const each = Math.max(3, Math.ceil(FIRST / nutrients.length));
  // Seeds and nuts lead every list per 100 g, but nobody eats 100 g of them. One of each is enough at first.
  const usual = (rows: typeof bars) => {
    const small = rows.filter((r) => r.group === "Nuts and seeds").slice(1);
    return rows.filter((r) => !small.includes(r));
  };
  const shown = all ? bars : nutrients.flatMap((n) => usual(bars.filter((b) => b.of === n)).slice(0, each));
  return (
    <section className={`side ${className}`}>
      <h2>{title}</h2>
      <table>
        <tbody>
          {shown.map((f, i) => (
            <tr key={f.name} className={i && f.of !== shown[i - 1].of ? "next" : ""}>
              <th scope="row">{f.name}</th>
              <td className={`amount${f.of ? "" : " said"}`}>
                {f.of && <i style={{ width: `calc((100% - 7.5rem) * ${Math.max(0.02, f.share)})` }} />}
                <span>{f.why[0]}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {bars.length > shown.length && (
        <button type="button" className="link" onClick={() => setAll(true)}>
          All {bars.length}
        </button>
      )}
    </section>
  );
}

function Plan({ plan }: { plan: DietPlan }) {
  const params = new URLSearchParams({ for: plan.id, ...(plan.without?.length && { without: plan.without.join(",") }) });
  const [query, setQuery] = useState("");
  /** The bars grow once, on arrival, and not again at every letter typed. */
  const [fresh, setFresh] = useState(true);
  const q = query.trim().toLowerCase();
  const pick = (foods: Food[]) => foods.filter((f) => [f.name, ...(f.tags ?? [])].some((n) => n.toLowerCase().includes(q)));
  const [more, less] = [pick(plan.choose), pick(plan.limit)];
  return (
    <div className="page plan">
      <header>
        <p>
          <Link to={`/food?${params}`}>Change</Link>
        </p>
        <h1>{plan.name}</h1>
        {!!plan.without?.length && <p>Without {plan.without.join(", ")}</p>}
        <List items={plan.notes} />
        <SideChat
          inline
          context={{ kind: "food", id: plan.id, text: plan.without?.join(",") }}
          title="Ask"
          starters={["Dinner tonight", "Breakfast", "Snacks", "A whole day"]}
        />
      </header>
      <input
        type="search"
        className="find-food"
        aria-label="Find a food"
        value={query}
        onChange={(e) => {
          setQuery(e.target.value);
          setFresh(false);
        }}
        placeholder="Find a food"
      />
      {more.length + less.length === 0 ? (
        <p role="status">“{query}” is in neither list. That does not make it good or bad.</p>
      ) : (
        <div className={`balance${fresh ? " fresh" : ""}`}>
          <Side key={`more${q}`} title="More" foods={more} className="more" />
          <Side key={`less${q}`} title="Less" foods={less} className="less" />
        </div>
      )}
      <p className="fine">
        Per 100 g, <a href="https://fdc.nal.usda.gov">USDA FoodData Central</a>
      </p>
    </div>
  );
}

const LEFT_OUT = ["fish", "meat", "eggs", "dairy", "nuts"];
const toggled = (list: string[], item: string) => (list.includes(item) ? list.filter((i) => i !== item) : [...list, item]);

/** Several conditions at once, because one food can be good for one and bad for the other. */
function Choose() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const listed = (name: string) => params.get(name)?.split(",") ?? [];
  const [chosen, setChosen] = useState(() => listed("for"));
  const [without, setWithout] = useState(() => listed("without"));
  const { data, error } = useAsync(() => api.diets(), []);
  if (error)
    return (
      <Notice title="The food guides could not be loaded">
        <p>{error.message}</p>
      </Notice>
    );
  if (!data) return <Loading />;
  const ids = data.filter((d) => chosen.includes(d.id)).map((d) => d.id);
  return (
    <form
      className="page goals"
      onSubmit={(e) => {
        e.preventDefault();
        if (ids.length) navigate(`/food/${ids.join(",")}${without.length ? `?without=${without.join(",")}` : ""}`);
      }}
    >
      <h1>Food for</h1>
      <ul>
        {data.map((d) => (
          <li key={d.id}>
            <button type="button" aria-pressed={chosen.includes(d.id)} onClick={() => setChosen(toggled(chosen, d.id))}>
              {d.name}
            </button>
          </li>
        ))}
      </ul>
      <div className="goals-foot">
        <p role="group" aria-label="Leave out">
          <span>Without</span>
          {LEFT_OUT.map((w) => (
            <button key={w} type="button" className="button quiet" aria-pressed={without.includes(w)} onClick={() => setWithout(toggled(without, w))}>
              {w}
            </button>
          ))}
        </p>
        <button type="submit" className="button" disabled={!ids.length}>
          Show the food
        </button>
      </div>
    </form>
  );
}

function Loaded({ id }: { id: string }) {
  const without = useSearchParams()[0].get("without") ?? "";
  const { data, error } = useAsync(() => api.diet(id, without), [id, without]);
  if (error)
    return (
      <Notice title={error.status === 404 ? "There is no guide for this yet" : "This guide could not be loaded"}>
        <Link to="/food">See all food guides</Link>
      </Notice>
    );
  return data ? <Plan plan={data} /> : <Loading />;
}

export function FoodPage() {
  const { id } = useParams();
  return id ? <Loaded key={id} id={id} /> : <Choose />;
}
