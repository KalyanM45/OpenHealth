import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { ErrorBoundary } from "../components/ErrorBoundary";
import type { AnalysisJob, ChatRequest } from "../api/types";
import { GUIDES, emergencyNumber, guidesFor } from "../firstAid";
import { TOOLS } from "../tools";
import { isClose, pct } from "../utils/format";
import { visit } from "../utils/visit";
import { bowel, brain, catalog, heart, job, lump, rhythm } from "./fixtures";

const calls: { method: string; path: string; body: unknown }[] = [];
let routes: Record<string, [status: number, body: unknown]>;

beforeEach(() => {
  calls.length = 0;
  visit.clear();
  routes = {
    "GET /catalog": [200, catalog],
    "GET /diseases/heart-disease": [200, heart],
    "GET /diseases/brain-tumor": [200, brain],
    "GET /diseases/bowel-polyp": [200, bowel],
    "GET /diseases/arrhythmia": [200, rhythm],
    "GET /diseases/breast-lump": [200, lump],
    "GET /analyses?limit=100": [200, []],
    "GET /chat": [200, { model: "Nemotron", sent_to: "NVIDIA" }],
  };
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const path = url.replace("/api/v1", "");
    calls.push({ method, path, body: typeof init?.body === "string" ? JSON.parse(init.body) : init?.body });
    const [status, body] = routes[`${method} ${path}`] ?? [404, { error: { code: "not_found", message: "Not found" } }];
    return new Response(typeof body === "string" ? body : JSON.stringify(body), { status });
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
    expect(document.querySelector("[aria-pressed=true].row")).toBeNull();
  });

  it("opens on an organ picked on the homepage", async () => {
    open("/detect?organ=Heart");
    expect(await screen.findByRole("heading", { level: 2, name: "Coronary heart disease" })).toBeInTheDocument();
  });

  const rows = () => [...document.querySelectorAll(".row span")].map((r) => r.textContent);

  it("lists working checks from head to toe, and the rest by area on request", async () => {
    open("/detect");
    await screen.findByRole("button", { name: /Brain tumour/ });
    expect(rows()).toEqual(["Brain tumour", "Coronary heart disease"]);
    fireEvent.click(screen.getByRole("button", { name: "All 3" }));
    expect(rows().sort()).toEqual(["Brain tumour", "Coronary heart disease", "Kidney stone"]);
  });

  it("chooses first and starts only on request", async () => {
    open("/detect");
    fireEvent.click(await screen.findByRole("button", { name: /Coronary heart disease/ }));
    expect(screen.getByRole("link", { name: "Start" })).toHaveAttribute("href", "/check/heart-disease");
    fireEvent.click(screen.getByRole("button", { name: "Show the whole body" }));
    expect(screen.queryByRole("heading", { level: 2 })).not.toBeInTheDocument();
  });

  it("searches in everyday words and never keeps an old match", async () => {
    open("/detect");
    const box = await screen.findByRole("searchbox");
    const type = (value: string) => fireEvent.change(box, { target: { value } });
    type("headache problem");
    expect(rows()).toEqual(["Brain tumour"]);
    type("kidney");
    fireEvent.click(screen.getByRole("button", { name: /Kidney stone/ }));
    expect(screen.getByText("Planned", { selector: ".focus p" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Start" })).not.toBeInTheDocument();
    type("zebra");
    expect(rows()).toEqual([]);
    expect(screen.queryByRole("heading", { level: 2 })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ask about it" })).toHaveAttribute("href", "/ask?q=zebra");
  });

  it("puts first aid above the checks when it fits what was typed", async () => {
    open("/detect");
    fireEvent.change(await screen.findByRole("searchbox"), { target: { value: "chest pain" } });
    expect(screen.getByRole("link", { name: "First aid: Heart attack" })).toBeInTheDocument();
  });

  it("shows examples and accuracy with a chosen scan, and opens an example at once", async () => {
    routes["POST /analyses/sample"] = [202, { job }];
    routes["GET /analyses/job1"] = [200, job];
    open("/detect?check=brain-tumor");
    const example = await screen.findByRole("button", { name: "A, patient" });
    expect(screen.getByText("Ill, found").nextSibling).toHaveTextContent(pct(brain.model!.metrics.sensitivity));
    fireEvent.click(example);
    await waitFor(() => expect(calls).toContainEqual(expect.objectContaining({ method: "POST", path: "/analyses/sample" })));
  });

  it("moves with the arrow keys", async () => {
    open("/detect");
    const box = await screen.findByRole("searchbox");
    box.focus();
    fireEvent.keyDown(box, { key: "ArrowDown" });
    fireEvent.keyDown(document.activeElement!, { key: "ArrowDown" });
    expect(document.activeElement).toHaveTextContent("Coronary heart disease");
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
    fireEvent.click(await screen.findByRole("button", { name: "Check" }));
    expect(screen.getByText("Choose one")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("fills in an example on request", async () => {
    routes["POST /analyses/tabular"] = [202, { job: job(heart, {}) }];
    routes["GET /analyses/job1"] = [200, job(heart, {})];
    open("/check/heart-disease");
    fireEvent.click(await screen.findByRole("button", { name: "Try an example" }));
    fireEvent.click(screen.getByRole("button", { name: "Check" }));
    await screen.findByRole("heading", { level: 1, name: "Something was found" });
    expect(calls.find((c) => c.method === "POST")!.body).toEqual({ disease_id: "heart-disease", values: { age: 54, sex: 1 } });
  });

  it("brings back what was cleared by mistake", async () => {
    open("/check/heart-disease");
    fireEvent.change(await screen.findByRole("spinbutton", { name: /Age/ }), { target: { value: "61" } });
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(screen.getByRole("spinbutton", { name: /Age/ })).toHaveValue(null);
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(screen.getByRole("spinbutton", { name: /Age/ })).toHaveValue(61);
  });

  it("sends the entered values and shows the result", async () => {
    routes["POST /analyses/tabular"] = [202, { job: job(heart, {}) }];
    routes["GET /analyses/job1"] = [200, job(heart, {})];
    open("/check/heart-disease");
    fireEvent.change(await screen.findByRole("spinbutton", { name: /Age/ }), { target: { value: "61" } });
    fireEvent.click(screen.getByRole("radio", { name: "Female" }));
    fireEvent.click(screen.getByRole("button", { name: "Check" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Something was found" })).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")!.body).toEqual({ disease_id: "heart-disease", values: { age: 61, sex: 0 } });
  });

  it("shows option names, not codes, in the explanation", async () => {
    showResult(job(heart, { contributions: [{ name: "sex", label: "Sex", value: 0, typical: 1, effect: -0.12 }] }));
    const row = (await screen.findByRole("rowheader", { name: "Sex" })).closest("tr")!;
    expect(row).toHaveTextContent("Female typical Male");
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
        kind: null,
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
    fireEvent.keyDown(slider, { key: "ArrowRight" });
    expect(slider).toHaveAttribute("aria-valuetext", "Slice 9 of 20, marked");
    fireEvent.keyDown(slider, { key: "ArrowRight" });
    expect(slider).toHaveAttribute("aria-valuetext", "Slice 10 of 20");
    expect(document.querySelector(".mark")).toBeNull();
  });

  it("says what was found in one line", async () => {
    showResult(scan);
    expect(await screen.findByRole("heading", { level: 1, name: "Tumour, slices 7 to 9" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Score 62%. Flagged from 20%." })).toBeInTheDocument();
  });

  it("asks for a scan first, with the examples as a line above", async () => {
    open("/check/brain-tumor");
    expect(await screen.findByRole("button", { name: /Drop an MRI scan here/ })).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Examples" })).toHaveTextContent("Try an example");
  });

  it("runs an example", async () => {
    routes["POST /analyses/sample"] = [202, { job: scan }];
    routes["GET /analyses/job1"] = [200, scan];
    open("/check/brain-tumor");
    fireEvent.click(await screen.findByRole("button", { name: "A, patient" }));
    expect(await screen.findByRole("img", { name: /Slice 8 of 20/ })).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")!.body).toEqual({ disease_id: "brain-tumor", sample: "patient-1" });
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
  const yes = await screen.findByRole("button", { name: "It was there" });
  fireEvent.click(yes);
  await waitFor(() => expect(yes).toHaveAttribute("aria-pressed", "true"));
  expect(calls.at(-1)!.body).toEqual({ diagnosis: "present" });
});

it("switches off a condition whose model did not pass", async () => {
  routes["GET /diseases/heart-disease"] = [200, { ...heart, model: null }];
  open("/check/heart-disease");
  expect(await screen.findByText("Planned.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Check" })).not.toBeInTheDocument();
});

it("never rounds an imperfect score up to 100%", () => {
  expect([pct(0.9972), pct(1), pct(0.65)]).toEqual(["over 99%", "100%", "65%"]);
});

it("calls a result close only when it is near the cut-off on the scale of odds", () => {
  expect(isClose({ score: 0.28, threshold: 0.23 })).toBe(true);
  expect(isClose({ score: 0.01, threshold: 0.09 })).toBe(false);
  expect(isClose({ score: 1, threshold: 0.9 })).toBe(false);
});

it("reaches every tool from the homepage and the navigation, even with the server down", async () => {
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("failed")));
  open("/");
  expect(await screen.findByRole("heading", { level: 1, name: "OpenHealth" })).toBeInTheDocument();
  for (const t of TOOLS)
    expect(new Set(screen.getAllByRole("link", { name: t.name }).map((a) => a.getAttribute("href")))).toEqual(new Set([t.path]));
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

describe("chat", () => {
  const reply = { question: "q", emergency: null, crisis: false, topic: null, others: [] };
  const stream = (...events: object[]) => events.map((e) => `data: ${JSON.stringify(e)}\n\n`).join("");
  const start = (answer: object = {}) => ({ type: "start", answer: { ...reply, ...answer } });
  const written = (text: string) => [{ type: "model", model: "Nemotron", sent_to: "NVIDIA" }, { type: "text", text }, { type: "done" }];
  const says = (...events: object[]) => (routes["POST /chat"] = [200, stream(...events)]);
  const sent = () => calls.filter((c) => c.path === "/chat" && c.method === "POST").map((c) => c.body as ChatRequest);
  const type = (label: string, text: string) => {
    const field = screen.getByRole("textbox", { name: label });
    fireEvent.change(field, { target: { value: text } });
    fireEvent.keyDown(field, { key: "Enter" });
  };

  it("puts an emergency before the answer", async () => {
    says(start({ emergency: "heart-attack" }), ...written("Call now."));
    open("/ask?q=chest%20pain");
    expect(await screen.findByRole("alert")).toHaveTextContent("Heart attack");
  });

  it("shows help first in a crisis", async () => {
    says(start({ crisis: true }), { type: "done" });
    open("/ask?q=xx");
    expect(await screen.findByRole("alert")).toHaveTextContent("You do not have to handle this alone");
  });

  it("shows the page itself when no model can answer", async () => {
    const sections = [
      { heading: "What is it?", body: ["About."], asked: false },
      { heading: "What are the symptoms?", body: ["Signs.", ["One", "Two"]], asked: true },
    ];
    says(start({ topic: { title: "Migraine", url: "https://medlineplus.gov/migraine.html", groups: [], sections } }), { type: "no_model" }, { type: "done" });
    open("/ask?q=symptoms");
    expect(await screen.findByRole("heading", { level: 2, name: "What are the symptoms?" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Migraine" })).toHaveAttribute("href", "https://medlineplus.gov/migraine.html");
  });

  it("keeps the conversation for follow-ups and says who wrote it", async () => {
    says(start(), ...written("Rest.\n- Water\n- Sleep"));
    open("/ask?q=headache");
    expect(await screen.findByText("Water")).toBeInTheDocument();
    expect((await screen.findAllByText(/Nemotron, at NVIDIA/)).length).toBeGreaterThan(0);
    type("Your question", "and then?");
    await waitFor(() => expect(sent()).toHaveLength(2));
    expect(sent()[1].messages.map((m) => m.role)).toEqual(["user", "assistant", "user"]);
  });

  it("talks about the result on the screen", async () => {
    says(start(), ...written("It is a bright area."));
    showResult(job(bowel, { tracks: [mark(4)], frames: { count: 30, width: 600, height: 500, step: 1 } }));
    fireEvent.click(await screen.findByRole("button", { name: "Ask about this scan" }));
    fireEvent.click(screen.getByRole("button", { name: "What does this mean?" }));
    expect(await screen.findByText("It is a bright area.")).toBeInTheDocument();
    expect(sent()[0].context).toMatchObject({ kind: "result", id: "job1" });
    fireEvent.keyDown(screen.getByRole("complementary"), { key: "Escape" });
    expect(screen.queryByRole("complementary")).not.toBeInTheDocument();
  });

  it("sends the first-aid steps along, because the server does not have them", async () => {
    says(start(), ...written("Use one hand."));
    open("/first-aid/cpr");
    fireEvent.click(await screen.findByRole("button", { name: "Ask about this" }));
    type("Ask about this", "It is a child");
    expect(await screen.findByText("Use one hand.")).toBeInTheDocument();
    expect(sent()[0].context.text).toContain(GUIDES.find((g) => g.id === "cpr")!.steps[0]);
  });

  it("shows which web pages an answer used", async () => {
    const pages = [{ title: "Measles", url: "https://www.who.int/measles", site: "who.int" }];
    says(start(), { type: "searching" }, { type: "pages", pages }, ...written("Cases rose."));
    open("/ask?q=measles%20now");
    expect(await screen.findByRole("link", { name: "who.int" })).toHaveAttribute("href", "https://www.who.int/measles");
  });

  it("finds the conversation again after a look at another page", async () => {
    says(start(), ...written("Drink water."));
    const { unmount } = open("/ask?q=headache");
    await screen.findByText("Drink water.");
    unmount();
    open("/ask");
    expect(screen.getByText("Drink water.")).toBeInTheDocument();
    expect(sent()).toHaveLength(1);
  });

  it("asks nothing when nothing was typed", async () => {
    open("/ask");
    fireEvent.click(await screen.findByRole("button", { name: "Ask" }));
    expect(sent()).toHaveLength(0);
    expect(document.activeElement).toBe(screen.getByRole("textbox", { name: "Your question" }));
  });

  it("offers to try again when an answer breaks off", async () => {
    says(start(), { type: "model", model: "Nemotron", sent_to: "NVIDIA" }, { type: "text", text: "Half" }, { type: "unfinished" }, { type: "done" });
    open("/ask?q=asthma");
    expect(await screen.findByText("The answer broke off.")).toBeInTheDocument();
    says(start(), ...written("Whole."));
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Whole.")).toBeInTheDocument();
    expect(screen.queryByText("Half")).not.toBeInTheDocument();
  });

  it("offers no chat beside a result without a model", async () => {
    routes["GET /chat"] = [200, { model: null, sent_to: null }];
    open("/first-aid/cpr");
    await waitFor(() => expect(calls.some((c) => c.path === "/chat")).toBe(true));
    expect(screen.queryByRole("button", { name: "Ask about this" })).not.toBeInTheDocument();
  });
});

it("opens at night with what this is, only on the homepage, and any key brings the day", () => {
  const { unmount } = open("/");
  expect(document.querySelector(".shell")).toHaveClass("night");
  expect(screen.getByText(/^A learning project/)).toBeInTheDocument();
  fireEvent.keyDown(window, { key: "Enter" });
  expect(document.querySelector(".shell")).toHaveClass("day");
  unmount();
  open("/ask");
  expect(document.querySelector(".shell")).toHaveClass("day");
});

it("gives every tool the same place on the homepage", async () => {
  open("/");
  await screen.findByRole("heading", { level: 1 });
  expect([...document.querySelectorAll(".home li a span")].map((e) => e.textContent)).toEqual(TOOLS.map((t) => t.name));
});

it("walks through first aid one step at a time with every step in view", async () => {
  open("/first-aid/choking");
  const steps = GUIDES.find((g) => g.id === "choking")!.steps;
  fireEvent.click(await screen.findByRole("button", { name: "Next" }));
  expect(screen.getByRole("button", { name: steps[1] })).toHaveAttribute("aria-current", "step");
  for (const step of steps) expect(screen.getByRole("button", { name: step })).toBeInTheDocument();
});

it("keeps the keyboard on the step that Next leads to", async () => {
  open("/first-aid/choking");
  fireEvent.click(await screen.findByRole("button", { name: "Next" }));
  expect(document.activeElement).toHaveAttribute("aria-current", "step");
});

it.each([
  ["fainted", "fainting"],
  ["hit head", "head-injury"],
  ["he hit his head", "head-injury"],
  ["hot oil", "burns"],
  ["burned hand", "burns"],
  ["bee sting", "bee-sting"],
  ["bee", "bee-sting"],
  ["choke", "choking"],
  ["my baby is choking", "choking"],
  ["chest pain", "heart-attack"],
  ["not breathing", "cpr"],
  ["dog bite blood", "bleeding"],
  ["broke her arm", "fracture"],
  ["electrocuted", "electric-shock"],
])("finds first aid for “%s”", (typed, id) => {
  expect(guidesFor(typed)[0]?.id).toBe(id);
});

it("offers the guides for trouble breathing, and the main emergencies when nothing fits", async () => {
  expect(guidesFor("can’t breathe").map((g) => g.id)).toEqual(expect.arrayContaining(["choking", "allergy", "cpr"]));
  open("/first-aid");
  fireEvent.change(await screen.findByRole("searchbox"), { target: { value: "zebra" } });
  expect(screen.getByRole("status")).toHaveTextContent("Nothing fits “zebra”");
  expect(screen.getByRole("link", { name: "Choking" })).toBeInTheDocument();
});

it("replaces the steps for a baby and leads on to CPR for a baby", async () => {
  open("/first-aid/choking");
  fireEvent.click(await screen.findByRole("button", { name: "Baby under 1" }));
  expect(screen.queryByText(/above the belly button/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("link", { name: "Start CPR" }));
  expect(await screen.findByRole("button", { name: "Child or baby" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByText(/5 rescue breaths/)).toBeInTheDocument();
});

it("makes one food guide for several conditions without what someone does not eat", async () => {
  const diets = [{ id: "heart", name: "Heart disease", aim: "" }, { id: "diabetes", name: "Diabetes", aim: "" }];
  const plan = { id: "heart,diabetes", name: "Heart disease + Diabetes", aim: "", notes: ["Note."], choose: [], limit: [], without: ["fish"] };
  routes["GET /food"] = [200, diets];
  routes["GET /food/heart,diabetes?without=fish"] = [200, plan];
  open("/food");
  expect(await screen.findByRole("button", { name: "Show the food" })).toBeDisabled();
  for (const name of ["Diabetes", "Heart disease", "fish", "Show the food"]) fireEvent.click(screen.getByRole("button", { name }));
  expect(await screen.findByRole("heading", { level: 1, name: "Heart disease + Diabetes" })).toBeInTheDocument();
  expect(screen.getByText("Without fish")).toBeInTheDocument();
  expect(await screen.findByRole("button", { name: "Dinner tonight" })).toBeInTheDocument();
});

it("opens first aid at once, without waiting for the opening", () => {
  open("/");
  const link = within(screen.getByRole("navigation", { name: "Skip the opening" })).getByRole("link", { name: "First aid" });
  fireEvent.pointerDown(link);
  expect(link).toBeInTheDocument();
  fireEvent.click(link);
  expect(screen.getByRole("searchbox", { name: "What has happened" })).toBeInTheDocument();
});

it("moves the body to what is pointed at and back, without hiding it", async () => {
  const { container } = open("/");
  const shell = container.querySelector(".shell")!;
  const tool = document.querySelector('.home a[href="/food"]')!;
  fireEvent.focus(tool);
  await waitFor(() => expect(shell).toHaveClass("on-organ", "with-body"));
  fireEvent.blur(tool);
  await waitFor(() => expect(shell).not.toHaveClass("on-organ"));
  expect(shell).toHaveClass("with-body");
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

const mark = (frame: number, kind: string | null = null) => ({
  id: 1,
  score: 0.8,
  first: frame,
  last: frame,
  largest: frame,
  kind,
  boxes: [{ frame, box: [0.1, 0.1, 0.4, 0.4] as [number, number, number, number], score: 0.8 }],
});

it("lays footage along a timeline that can be scrubbed", async () => {
  showResult(job(bowel, { tracks: [mark(4)], frames: { count: 30, width: 600, height: 500, step: 1 } }));
  const slider = await screen.findByRole("slider", { name: "Frame" });
  expect(slider).toHaveAttribute("aria-valuetext", "Frame 5 of 30, marked");
  fireEvent.keyDown(slider, { key: "ArrowRight" });
  expect(slider).toHaveAttribute("aria-valuetext", "Frame 6 of 30");
  expect(screen.getByRole("heading", { level: 1, name: "Suspected polyp, frame 5" })).toBeInTheDocument();
});

it("shows a single image without playback and says what the lump resembles", async () => {
  showResult(job(lump, { tracks: [mark(0, "looks suspicious")], frames: { count: 1, width: 600, height: 500, step: 1 } }));
  expect(await screen.findByText(/looks suspicious/)).toBeInTheDocument();
  expect(screen.queryByRole("slider")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Play" })).not.toBeInTheDocument();
});

it("shows what a sorted picture resembles and lets the glow be hidden", async () => {
  const kinds = [
    { name: "Melanoma", share: 0.7, flagged: true },
    { name: "Mole", share: 0.299, flagged: false },
    { name: "Dermatofibroma", share: 0.001, flagged: false },
  ];
  showResult(job({ ...lump, finding: null }, { kinds, heat: [[0, 1]], frames: { count: 1, width: 600, height: 450, step: 1 } }));
  expect(await screen.findByRole("row", { name: /Melanoma.*70%/ })).toBeInTheDocument();
  expect(screen.queryByText("Dermatofibroma")).not.toBeInTheDocument();
  expect(document.querySelector(".heat")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Glow" }));
  expect(document.querySelector(".heat")).not.toBeInTheDocument();
});

it("jumps from mark to mark in a recording", async () => {
  const points = Array.from({ length: 40 * 125 }, (_, i) => Math.sin(i / 9));
  const marks = [5, 6, 30].map((start) => ({ start, end: start + 0.4, kind: "Extra beat, lower heart", score: 0.9 }));
  showResult(job(rhythm, { trace: { rate: 125, seconds: 40, points, pieces: 50, marked: 3, pulse: 72, marks } }));
  const slider = await screen.findByRole("slider");
  const place = () => Number(slider.getAttribute("aria-valuenow"));
  expect(place()).toBe(3);
  expect(screen.getAllByText("Extra beat, lower heart")).toHaveLength(1);
  fireEvent.click(screen.getByRole("button", { name: "Next mark" }));
  expect(place()).toBeGreaterThan(24);
  fireEvent.click(screen.getByRole("button", { name: "Next mark" }));
  expect(place()).toBeLessThan(6);
});
