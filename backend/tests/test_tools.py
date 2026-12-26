import io
import re
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.tools import ask, food, medicines

GUIDES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "firstAid.ts"
ASK = ask.AskService()
FOOD = food.FoodService()


# ------------------------------------------------------------------------- ask


@pytest.mark.parametrize(
    ("question", "title"),
    [
        ("What are the symptoms of migraine?", "Migraine"),
        ("how do I lower my BP", "High Blood Pressure"),
        ("piles treatment", "Hemorrhoids"),
        ("anaemia causes", "Anemia"),
        ("loose motions", "Diarrhea"),
        ("fever in a child", "Fever"),
        ("pcos", "Polycystic Ovary Syndrome"),
    ],
)
def test_finds_the_right_page(question, title):
    assert ASK.find(question).topic.title == title


def test_marks_the_part_that_was_asked_about():
    asked = [s.heading for s in ASK.find("symptoms of migraine").topic.sections if s.asked]
    assert asked == ["What are the symptoms of migraines?"]


def test_says_nothing_rather_than_guess():
    assert ASK.find("can dogs fly").topic is None


@pytest.mark.parametrize(
    ("question", "guide"),
    [
        ("my chest pain won\u2019t go away", "heart-attack"),
        ("is my kid choking? my baby is choking", "choking"),
        ("she took too many tablets", "poisoning"),
        ("dad has slurred speech", "stroke"),
        ("what is a healthy diet", None),
    ],
)
def test_emergencies_come_first(question, guide):
    assert ASK.find(question).emergency == guide


def test_every_emergency_has_a_guide():
    ids = set(re.findall(r'^    id: "([a-z-]+)"', GUIDES.read_text(encoding="utf8"), re.M))
    assert {guide for _, guide in ask.EMERGENCIES} <= ids


# ------------------------------------------------------------------------ food


def names(foods):
    return {f.name for f in foods}


def test_one_food_guide_for_two_conditions():
    pressure, both = FOOD.plan_for("blood-pressure"), FOOD.plan_for("blood-pressure,diabetes")
    # Good for blood pressure, but too sweet for diabetes.
    assert "Dried apricots" in names(pressure.choose) and "Dried apricots" in names(both.limit)
    assert not names(both.choose) & names(FOOD.plan_for("diabetes").limit)
    assert not names(both.choose) & names(pressure.limit)
    assert both.name == "High blood pressure + Diabetes"


def test_every_pair_of_conditions_leaves_something_to_eat():
    ids = list(FOOD.diets)
    for a in ids:
        for b in ids:
            assert len(FOOD.plan_for(f"{a},{b}").choose) >= 5, (a, b)


def test_leaves_out_what_someone_does_not_eat():
    plan = FOOD.plan_for("heart", "fish,nuts,<script>")
    assert plan.without == ["fish", "nuts"]
    left = names(plan.choose) | names(plan.limit)
    assert not left & {"Salmon", "Cod", "Almonds", "Salted peanuts"} and "Lentils" in left
    known = {f["name"] for f in FOOD.foods}
    assert set().union(*food.LEFT_OUT.values()) <= known


def test_food_guides_make_sense():
    plans = {d.id: FOOD.plan(d) for d in food.DIETS}
    for p in plans.values():
        assert p.choose, p.id
        assert not names(p.choose) & names(p.limit), p.id
        assert not names(p.choose) & {"Butter", "Ghee", "Coconut oil", "Cola", "Salami"}, p.id
    assert {"Lentils", "Almonds"} <= names(plans["heart"].choose)
    assert {"Cola", "Orange juice", "White rice"} <= names(plans["diabetes"].limit)
    assert {"Banana", "Potato, baked with skin"} <= names(plans["kidney"].limit)
    assert "Chicken liver" in names(plans["pregnancy"].limit)
    assert "Olive oil" not in names(plans["heart"].limit)


async def test_food_routes(client):
    assert len((await client.get("/api/v1/food")).json()) == len(food.DIETS)
    assert (await client.get("/api/v1/food/heart")).json()["notes"]
    assert (await client.get("/api/v1/food/nope")).status_code == 404


# ------------------------------------------------------------------- medicines


def product(kind, substances, **fields):
    info = {"product_type": [kind], "substance_name": substances, "brand_name": ["Test Brand"]}
    return {"openfda": info, "set_id": "abc", "effective_time": "20260102", "indications_and_usage": ["Uses relieves pain"], **fields}


@pytest.fixture
def service():
    return medicines.MedicineService(medicines.MedicineNames(), medicines.DrugDatabase(), medicines.PackReader())


@pytest.fixture
def labels(monkeypatch):
    """Stands in for openFDA and RxNorm; records what was asked of them."""
    asked, results = [], {}

    async def fetch(_, url, params):
        asked.append((url, params))
        query = params.get("search", "")
        return {"results": next((r for key, r in results.items() if key in query), [])}

    monkeypatch.setattr(medicines.DrugDatabase, "fetch", fetch)
    return asked, results


async def test_other_names_lead_to_the_same_label(client, labels):
    _, results = labels
    results['"acetaminophen"'] = [product("HUMAN OTC DRUG", ["ACETAMINOPHEN"], warnings=["Warnings Liver warning"])]
    body = (await client.get("/api/v1/medicines", params={"name": "Paracetamol 500 mg"})).json()
    assert body["ingredients"] == ["acetaminophen"]
    assert body["synonym"] is True
    assert body["label"]["over_the_counter"] is True
    assert {"title": "Warnings", "text": "Liver warning"} in body["label"]["parts"]


async def test_plain_product_of_a_brand_wins(labels, service):
    _, results = labels
    results["brand_name"] = [
        product("HUMAN OTC DRUG", ["ACETAMINOPHEN", "DIPHENHYDRAMINE"]),
        product("HUMAN OTC DRUG", ["ACETAMINOPHEN"]),
    ]
    assert await service.ingredients_of("Tylenol") == ["acetaminophen"]


async def test_labels_with_extra_ingredients_or_homeopathy_are_not_used(labels, service):
    _, results = labels
    results["ibuprofen"] = [
        product("HUMAN OTC DRUG", ["IBUPROFEN", "FAMOTIDINE"]),
        product("HUMAN OTC DRUG", ["IBUPROFEN"], purpose=["Homeopathic remedy"]),
    ]
    assert await service.label_for(["ibuprofen"]) is None


async def test_unknown_name_is_not_an_error(client, labels):
    body = (await client.get("/api/v1/medicines", params={"name": "qwertyzx"})).json()
    assert body["ingredients"] == []
    assert body["label"] is None


def test_reads_names_off_a_pack_with_a_misread_letter(service):
    lines = ["Metformin Hydrochioride", "Tablets IP 500 mg", "Store below 25 C. Keep out of reach of children."]
    assert service.names.found_in(lines)[0].startswith("metformin")
    assert service.names.found_in(["Store in a cool dry place"]) == []


async def test_photo_is_read_locally(client, labels):
    pytest.importorskip("rapidocr_onnxruntime")
    image = Image.new("RGB", (900, 300), "white")
    ImageDraw.Draw(image).text((40, 90), "IBUPROFEN 200 mg", font=ImageFont.load_default(84), fill="black")
    blob = io.BytesIO()
    image.save(blob, "PNG")
    response = await client.post("/api/v1/medicines/photo", files={"file": ("pack.png", blob.getvalue())})
    assert response.json()["names"] == ["ibuprofen"]
    assert labels[0] == []  # nothing left the server


async def test_not_a_photo(client):
    response = await client.post("/api/v1/medicines/photo", files={"file": ("x.png", b"nope")})
    assert response.status_code == 422


async def test_suggestions(client):
    assert (await client.get("/api/v1/medicines/names", params={"q": "parac"})).json()[0] == "paracetamol"
    assert "ibuprofen" in (await client.get("/api/v1/medicines/names", params={"q": "ibuprofin"})).json()


# ------------------------------------------------------------------------ logs


async def test_logs_never_hold_what_was_asked(client, labels, caplog):
    caplog.set_level("DEBUG", logger="openhealth")
    await client.post("/api/v1/chat", json={"messages": [{"role": "user", "text": "migraine symptoms"}]})
    await client.get("/api/v1/medicines", params={"name": "ibuprofen"})
    logged = " ".join(str(r.__dict__) for r in caplog.records if r.name.startswith("openhealth")).lower()
    assert "chat answered" in logged and "medicine looked up" in logged
    assert "migraine" not in logged and "ibuprofen" not in logged


async def test_two_medicines_show_what_their_labels_say_about_each_other(labels, service):
    _, results = labels
    warns = ["Bleeding is more likely with warfarin."]
    results['"ibuprofen"'] = [product("HUMAN PRESCRIPTION DRUG", ["IBUPROFEN"], drug_interactions=warns)]
    results['"warfarin"'] = [product("HUMAN PRESCRIPTION DRUG", ["WARFARIN"], warnings=["Can cause bleeding."])]
    found = await service.look_up("ibuprofen and warfarin")
    assert found.several == ["ibuprofen", "warfarin"]
    assert [(m.medicine, m.about) for m in found.mentions] == [("ibuprofen", "warfarin")]
    assert "Bleeding" in found.mentions[0].text


async def test_a_misspelled_medicine_is_suggested(labels, service):
    found = await service.look_up("ibuprofne")
    assert found.ingredients == [] and "ibuprofen" in found.close
