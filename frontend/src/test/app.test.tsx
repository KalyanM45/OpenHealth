import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { ErrorBoundary } from "../components/ErrorBoundary";
import type { AnalysisJob } from "../api/types";
import { GUIDES, emergencyNumber } from "../firstAid";
import { TOOLS } from "../tools";
import { pct } from "../utils/format";
import { brain, catalog, heart, job } from "./fixtures";

const calls: { method: string; path: string; body: unknown }[] = [];
let routes: Record<string, [status: number, body: unknown]>;

beforeEach(() => {
  calls.length = 0;
  routes = {
    "GET /catalog": [200, catalog],
    "GET /diseases/heart-disease": [200, heart],
    "GET /diseases/brain-tumor": [200, brain],
    "GET /analyses?limit=100": [200, []],
  };
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const path = url.replace("/api/v1", "");
    calls.push({ method, path, body: typeof init?.body === "string" ? JSON.parse(init.body) : init?.body });
    const [status, body] = routes[`${method} ${path}`] ?? [404, { error: { code: "not_found", message: "Not found" } }];
    return new Response(JSON.stringify(body), { status });
  });
});

const open = (path: string) =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );

const showResult = (result: AnalysisJob) => {
  routes["GET /analyses/job1"] = [200, result];
  open("/result/job1");
};

describe("disease detection", () => {
  it("starts with nothing chosen", async () => {
    open("/detect");
    expect(await screen.findByRole("heading", { level: 1, name: "Disease detection" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 2 })).not.toBeInTheDocument();
    expect(document.querySelector(".index .active")).toBeNull();
  });

  it("opens on an organ picked on the homepage", async () => {
    open("/detect?organ=Heart");
    expect(await screen.findByRole("heading", { level: 2, name: "Coronary heart disease" })).toBeInTheDocument();
  });

  it("lists conditions from head to toe", async () => {
    open("/detect");
    await screen.findByRole("link", { name: "Brain tumour" });
    const names = screen.getAllByRole("listitem").map((li) => li.textContent);
    expect(names).toEqual(["Brain tumour", "Coronary heart disease", "Kidney stone"]);
  });

  it("moves to a condition by search and says when it is not ready", async () => {
    open("/detect");
    fireEvent.change(await screen.findByRole("combobox"), { target: { value: "kidney" } });
    expect(screen.getByText("Not available yet")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Open a scan" })).not.toBeInTheDocument();
  });

  it("moves with the arrow keys", async () => {
    open("/detect");
    const box = await screen.findByRole("combobox");
    fireEvent.keyDown(box, { key: "ArrowDown" });
    fireEvent.keyDown(box, { key: "ArrowDown" });
    expect(screen.getByRole("link", { name: "Enter values" })).toHaveAttribute("href", "/check/heart-disease");
  });

  it("explains a server that is down", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("failed")));
    open("/detect");
    expect(await screen.findByText(/server is not responding/)).toBeInTheDocument();
  });
});

describe("clinical values", () => {
  it("does not send a blank form", async () => {
    open("/check/heart-disease");
    fireEvent.click(await screen.findByRole("button", { name: "Check these values" }));
    expect(screen.getByText("Choose one")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("sends the entered values and shows the result", async () => {
    routes["POST /analyses/tabular"] = [202, { job: job(heart, {}) }];
    routes["GET /analyses/job1"] = [200, job(heart, {})];
    open("/check/heart-disease");
    fireEvent.change(await screen.findByRole("spinbutton", { name: /Age/ }), { target: { value: "61" } });
    fireEvent.click(screen.getByRole("radio", { name: "Female" }));
    fireEvent.click(screen.getByRole("button", { name: "Check these values" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Something was found" })).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")!.body).toEqual({ disease_id: "heart-disease", values: { age: 61, sex: 0 } });
  });

  it("shows option names, not codes, in the explanation", async () => {
    showResult(job(heart, { contributions: [{ name: "sex", label: "Sex", value: 0, typical: 1, effect: -0.12 }] }));
    const row = (await screen.findByRole("rowheader", { name: "Sex" })).closest("tr")!;
    expect(row).toHaveTextContent("Female typical: Male");
    expect(row).toHaveTextContent("lowered by 12 points");
  });
});

describe("scan result", () => {
  const scan = job(brain, {
    frames: { count: 20, width: 256, height: 256, step: 1 },
    tracks: [
      {
        id: 1,
        score: 0.9,
        first: 6,
        last: 8,
        largest: 7,
        boxes: [6, 7, 8].map((frame) => ({ frame, box: [0.25, 0.5, 0.5, 0.75], score: 0.9 })),
      },
    ],
  });

  it("opens on the largest slice of the finding with its box in place", async () => {
    showResult(scan);
    expect(await screen.findByRole("img", { name: "Slice 8 of 20, with a marked area" })).toBeInTheDocument();
    expect(document.querySelector(".mark")).toHaveStyle({ left: "25.00%", top: "50.00%", width: "25.00%", height: "25.00%" });
  });

  it("steps through slices by keyboard and drops the box outside the finding", async () => {
    showResult(scan);
    const slider = await screen.findByRole("slider", { name: "Slice" });
    fireEvent.keyDown(slider, { key: "ArrowUp" });
    expect(slider).toHaveAttribute("aria-valuetext", "Slice 9 of 20, marked");
    fireEvent.keyDown(slider, { key: "ArrowUp" });
    expect(slider).toHaveAttribute("aria-valuetext", "Slice 10 of 20");
    expect(document.querySelector(".mark")).toBeNull();
  });

  it("sends chosen files together", async () => {
    routes["POST /analyses/stack"] = [413, { error: { code: "too_large", message: "That scan is too large." } }];
    open("/check/brain-tumor");
    const files = [new File(["a"], "1.png"), new File(["b"], "2.png")];
    fireEvent.change(await screen.findByTestId("scan-files"), { target: { files } });
    expect(await screen.findByRole("alert")).toHaveTextContent("That scan is too large.");
    const form = calls.find((c) => c.method === "POST")!.body as FormData;
    expect(form.getAll("files")).toHaveLength(2);
  });
});

it("records a doctor's confirmation", async () => {
  routes["POST /analyses/job1/feedback"] = [200, job(heart, {})];
  showResult(job(heart, {}));
  const yes = await screen.findByRole("button", { name: "Yes, it was there" });
  fireEvent.click(yes);
  await waitFor(() => expect(yes).toHaveAttribute("aria-pressed", "true"));
  expect(calls.at(-1)!.body).toEqual({ diagnosis: "present" });
});

it("switches off a condition whose model did not pass", async () => {
  routes["GET /diseases/heart-disease"] = [200, { ...heart, model: null }];
  open("/check/heart-disease");
  expect(await screen.findByText(/has not passed testing/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Check these values" })).not.toBeInTheDocument();
});

it("never rounds an imperfect score up to 100%", () => {
  expect([pct(0.9972), pct(1), pct(0.65)]).toEqual(["over 99%", "100%", "65%"]);
});

describe("one search for everything", () => {
  const typed = async (value: string) => {
    open("/");
    const box = await screen.findByRole("combobox");
    await waitFor(() => expect(calls.some((c) => c.path === "/catalog")).toBe(true));
    await new Promise((r) => setTimeout(r));
    fireEvent.change(box, { target: { value } });
    return { box, names: screen.getAllByRole("option").map((o) => o.textContent) };
  };

  it("offers checks, first aid, medicines and questions", async () => {
    const { names } = await typed("heart");
    expect(names[0]).toContain("Coronary heart disease");
    expect(names.join()).toContain("Heart attack");
    expect(names.at(-1)).toContain("Ask about “heart”");
  });

  it("opens the chosen match from the keyboard", async () => {
    const { box } = await typed("chok");
    fireEvent.keyDown(box, { key: "Enter" });
    expect(await screen.findByRole("heading", { level: 1, name: "Choking" })).toBeInTheDocument();
  });

  it("treats a sentence as a question", async () => {
    expect((await typed("why do I get migraines?")).names).toEqual([expect.stringContaining("Ask about")]);
  });
});

it("reaches every tool from the homepage and the navigation, even with the server down", async () => {
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("failed")));
  open("/");
  expect(await screen.findByRole("heading", { level: 1, name: "OpenHealth" })).toBeInTheDocument();
  for (const t of TOOLS)
    expect(screen.getAllByRole("link", { name: t.name }).map((a) => a.getAttribute("href"))).toEqual([t.path, t.path]);
});

describe("first aid", () => {
  it("opens without the server", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("failed")));
    open("/first-aid/cpr");
    expect(await screen.findByRole("link", { name: /^Call \d+ now$/ })).toHaveAttribute("href", expect.stringMatching(/^tel:\d{3}$/));
    expect(screen.getByRole("button", { name: "Start the beat" })).toBeInTheDocument();
  });

  it("knows local emergency numbers", () => {
    const zones = ["Asia/Kolkata", "Asia/Calcutta", "America/New_York", "Europe/London", "Europe/Paris", "Australia/Sydney", "America/Sao_Paulo"];
    expect(zones.map(emergencyNumber)).toEqual(["112", "112", "911", "999", "112", "000", "112"]);
  });

  it("says when to call in every guide", () => {
    expect(new Set(GUIDES.map((g) => g.id)).size).toBe(GUIDES.length);
    for (const g of GUIDES) expect(g.call !== "if" || Boolean(g.callIf), g.id).toBe(true);
  });
});

describe("medicines", () => {
  const label = { product: "Test", maker: null, over_the_counter: true, updated: "2026-01-01", url: "https://example.org", parts: [{ title: "Warnings", text: `${"Long warning. ".repeat(60)}LAST` }] };

  it("cuts a long section but offers all of it", async () => {
    routes["GET /medicines?name=paracetamol"] = [200, { asked: "paracetamol", synonym: true, ingredients: ["acetaminophen"], label }];
    open("/medicines?name=paracetamol");
    expect(await screen.findByText("The US name for paracetamol.")).toBeInTheDocument();
    expect(screen.queryByText(/LAST/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Show all of it/ }));
    expect(screen.getByText(/LAST/)).toBeInTheDocument();
  });

  it("asks which medicine when a pack names two", async () => {
    routes["POST /medicines/photo"] = [200, { names: ["ibuprofen", "aspirin"], text: [] }];
    open("/medicines");
    fireEvent.change(await screen.findByTestId("pack"), { target: { files: [new File(["x"], "p.jpg")] } });
    expect(await screen.findByRole("button", { name: "aspirin" })).toBeInTheDocument();
    expect(screen.getByText(/Which one is it/)).toBeInTheDocument();
  });
});

describe("ask", () => {
  const reply = { question: "q", emergency: null, crisis: false, topic: null, others: [], written: null };

  it("puts an emergency before the answer", async () => {
    routes["POST /ask"] = [200, { ...reply, emergency: "heart-attack" }];
    open("/ask?q=chest%20pain");
    expect(await screen.findByRole("alert")).toHaveTextContent("Heart attack");
  });

  it("shows help first in a crisis", async () => {
    routes["POST /ask"] = [200, { ...reply, crisis: true }];
    open("/ask?q=xx");
    expect(await screen.findByRole("alert")).toHaveTextContent("You do not have to handle this alone");
  });

  it("opens the part that was asked about", async () => {
    const sections = [
      { heading: "What is it?", body: ["About."], asked: false },
      { heading: "What are the symptoms?", body: ["Signs.", ["One", "Two"]], asked: true },
    ];
    routes["POST /ask"] = [200, { ...reply, topic: { title: "Migraine", url: "https://medlineplus.gov/migraine.html", groups: [], sections } }];
    open("/ask?q=symptoms");
    expect(await screen.findByRole("heading", { level: 2, name: "What are the symptoms?" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Migraine" })).toHaveAttribute("href", "https://medlineplus.gov/migraine.html");
  });
});

it("filters a food guide", async () => {
  const food = (name: string) => ({ name, group: "Fruit", why: ["5 g fibre"], fdc_id: 1 });
  routes["GET /food/heart"] = [200, { id: "heart", name: "Heart disease", aim: "Less salt.", notes: ["Note."], choose: [food("Guava"), food("Pear")], limit: [food("Dates")] }];
  open("/food/heart");
  fireEvent.change(await screen.findByRole("searchbox"), { target: { value: "gua" } });
  expect(screen.getAllByRole("rowheader").map((r) => r.textContent)).toEqual(["Guava"]);
});

it("logs a crashed page and offers a reload instead of a blank screen", () => {
  const log = vi.spyOn(console, "error").mockImplementation(() => undefined);
  const Broken = () => {
    throw new Error("boom");
  };
  render(
    <ErrorBoundary>
      <Broken />
    </ErrorBoundary>,
  );
  expect(screen.getByRole("button", { name: "Reload" })).toBeInTheDocument();
  expect(log).toHaveBeenCalledWith("[openhealth] Page crashed", expect.objectContaining({ error: "boom" }));
  log.mockRestore();
});
