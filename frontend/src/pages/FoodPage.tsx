import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { DietPlan, Food } from "../api/types";
import { useBodyView } from "../components/Shell";
import { List, Loading, Notice } from "../components/ui";
import { useAsync } from "../hooks/useAsync";

const ORGAN: Record<string, string> = {
  heart: "Heart",
  "blood-pressure": "Blood",
  diabetes: "Pancreas",
  kidney: "Kidneys",
  liver: "Liver",
  anaemia: "Blood",
  pregnancy: "Womb",
  bones: "Bones",
  constipation: "Bowel",
};

function Foods({ title, foods }: { title: string; foods: Food[] }) {
  const groups = [...new Set(foods.map((f) => f.group))];
  return (
    <section className="foods">
      <h2>{title}</h2>
      {groups.map((g) => (
        <table key={g}>
          <caption>{g}</caption>
          <tbody>
            {foods
              .filter((f) => f.group === g)
              .map((f) => (
                <tr key={f.name}>
                  <th scope="row">{f.name}</th>
                  <td>{f.why.slice(0, 2).join(", ")}</td>
                </tr>
              ))}
          </tbody>
        </table>
      ))}
    </section>
  );
}

function Plan({ plan }: { plan: DietPlan }) {
  useBodyView(ORGAN[plan.id]);
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const pick = (foods: Food[]) => foods.filter((f) => f.name.toLowerCase().includes(q));
  const [choose, limit] = [pick(plan.choose), pick(plan.limit)];
  return (
    <div className="page">
      <p>
        <Link to="/food">All conditions</Link>
      </p>
      <h1>{plan.name}</h1>
      <List items={plan.notes} />
      <label className="filter">
        <span>Check a food</span>
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Banana, rice, cheese" />
      </label>
      {choose.length + limit.length === 0 ? (
        <p role="status">“{query}” is not in either list. It is either neutral for this condition or not covered.</p>
      ) : (
        <div className="columns">
          {choose.length > 0 && <Foods title="Eat more of" foods={choose} />}
          {limit.length > 0 && <Foods title="Keep small or rare" foods={limit} />}
        </div>
      )}
      <p className="fine">
        Per 100 g or 100 ml. Source: <a href="https://fdc.nal.usda.gov">USDA FoodData Central</a>
      </p>
    </div>
  );
}

function Choose() {
  const [over, setOver] = useState("heart");
  const { data, error } = useAsync(() => api.diets(), []);
  useBodyView(ORGAN[over]);
  if (error)
    return (
      <Notice title="The food guides could not be loaded">
        <p>{error.message}</p>
      </Notice>
    );
  if (!data) return <Loading />;
  return (
    <div className="page">
      <h1>What are you eating for?</h1>
      <ul className="choices">
        {data.map((d) => (
          <li key={d.id} onPointerEnter={() => setOver(d.id)}>
            <Link to={`/food/${d.id}`} onFocus={() => setOver(d.id)}>
              <strong>{d.name}</strong>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Loaded({ id }: { id: string }) {
  const { data, error } = useAsync(() => api.diet(id), [id]);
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
