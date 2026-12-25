"""Builds the small data files the tools search. Run it again to refresh them; results are committed.

    python scripts/build_data.py

Sources: MedlinePlus health topics (National Library of Medicine), USDA FoodData Central SR Legacy, RxNorm.
"""

import csv
import gzip
import html
import io
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "app" / "tools" / "data"
CACHE = Path(__file__).resolve().parents[2] / "ml" / "data" / "raw"
USDA = "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip"


def download(url: str, name: str | None = None) -> bytes:
    cached = CACHE / name if name else None
    if cached and cached.exists():
        return cached.read_bytes()
    with urllib.request.urlopen(url, timeout=120) as response:
        data = response.read()
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(data)
    return data


def write(name: str, value: object) -> None:
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
    # mtime=0 keeps the file identical when nothing changed.
    (OUT / name).write_bytes(gzip.compress(raw, 9, mtime=0))
    print(name, len(value), "entries", (OUT / name).stat().st_size // 1024, "kB")


# --------------------------------------------------------------- health topics


def plain(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


def blocks(summary: str) -> list[dict]:
    """Splits a summary into sections: a heading (a question on most pages) with its paragraphs and lists."""
    sections = [{"heading": "", "body": []}]
    for tag, _, inner in re.findall(r"<(h\d|p|ul|ol)\b([^>]*)>(.*?)</\1>", summary, re.S):
        if tag.startswith("h"):
            sections.append({"heading": plain(inner), "body": []})
        elif tag == "p":
            text = plain(inner)
            if text and not re.match(r"^(NIH|Centers for|Food and Drug|Department of|Agency for|U\.S\.)[^.]*$", text):
                sections[-1]["body"].append(text)
        else:
            sections[-1]["body"].append([plain(i) for i in re.findall(r"<li\b[^>]*>(.*?)(?=<li\b|</li>|$)", inner, re.S) if plain(i)])
    return [s for s in sections if s["body"]]


def topics() -> None:
    index = download("https://medlineplus.gov/xml.html").decode()
    url = re.search(r"https://medlineplus\.gov/xml/mplus_topics_compressed_[\d-]+\.zip", index)[0]
    with zipfile.ZipFile(io.BytesIO(download(url, "medlineplus.zip"))) as archive:
        root = ET.fromstring(archive.read(archive.namelist()[0]))
    found = []
    for t in root.iter("health-topic"):
        if t.get("language") != "English":
            continue
        summary = blocks(t.findtext("full-summary") or "")
        if summary:
            found.append(
                {
                    "title": t.get("title"),
                    "url": t.get("url"),
                    "also": sorted({e.text for e in [*t.iter("also-called"), *t.iter("see-reference")] if e.text}),
                    "groups": [g.text for g in t.iter("group")],
                    "related": [r.text for r in t.iter("related-topic")][:8],
                    "sections": summary,
                }
            )
    write("topics.json.gz", found)


# ----------------------------------------------------------------------- foods

# USDA nutrient number -> our name, all per 100 g
NUTRIENTS = {
    "1008": "energy", "1003": "protein", "1258": "saturated", "2000": "sugar", "1079": "fibre", "1093": "sodium",
    "1092": "potassium", "1091": "phosphorus", "1089": "iron", "1162": "vitamin_c", "1177": "folate", "1087": "calcium",
    "1253": "cholesterol", "1005": "carbohydrate", "1004": "fat",
}  # fmt: skip

# Everyday foods by group: shown name -> what its USDA description starts with. The shortest match is used.
FOODS = {
    "Vegetables": {
        "Spinach, cooked": "Spinach, cooked, boiled, drained, without salt", "Broccoli": "Broccoli, cooked, boiled, drained, without salt",
        "Cauliflower": "Cauliflower, cooked, boiled, drained, without salt", "Cabbage": "Cabbage, cooked, boiled, drained, without salt",
        "Carrots": "Carrots, raw", "Tomatoes": "Tomatoes, red, ripe, raw, year round average", "Tomato paste": "Tomato products, canned, paste, without salt",
        "Onions": "Onions, raw", "Cucumber": "Cucumber, with peel, raw", "Okra": "Okra, cooked, boiled, drained, without salt",
        "Aubergine": "Eggplant, cooked, boiled, drained, without salt", "Bell pepper": "Peppers, sweet, red, raw",
        "Green beans": "Beans, snap, green, cooked, boiled, drained, without salt", "Peas": "Peas, green, cooked, boiled, drained, without salt",
        "Potato, boiled": "Potatoes, boiled, cooked without skin, flesh, without salt", "Potato, baked with skin": "Potatoes, baked, flesh and skin, without salt",
        "Sweet potato": "Sweet potato, cooked, baked in skin, flesh, without salt", "Pumpkin": "Pumpkin, cooked, boiled, drained, without salt",
        "Beetroot": "Beets, cooked, boiled, drained", "Mushrooms": "Mushrooms, white, raw", "Kale": "Kale, raw", "Lettuce": "Lettuce, cos or romaine, raw",
        "Bitter gourd": "Balsam-pear (bitter gourd), pods, cooked, boiled, drained, without salt", "Drumstick pods": "Drumstick pods, cooked, boiled, drained, without salt",
        "Bottle gourd": "Gourd, white-flowered (calabash), cooked, boiled, drained, without salt", "Sweetcorn": "Corn, sweet, yellow, cooked, boiled, drained, without salt",
        "Pickled cucumber": "Pickles, cucumber, dill",
    },
    "Fruit": {
        "Apple": "Apples, raw, with skin", "Banana": "Bananas, raw", "Orange": "Oranges, raw, all commercial varieties", "Mango": "Mangos, raw",
        "Papaya": "Papayas, raw", "Guava": "Guavas, common, raw", "Grapes": "Grapes, red or green", "Strawberries": "Strawberries, raw",
        "Blueberries": "Blueberries, raw", "Watermelon": "Watermelon, raw", "Pineapple": "Pineapple, raw, all varieties", "Pomegranate": "Pomegranates, raw",
        "Pear": "Pears, raw", "Kiwi": "Kiwifruit, green, raw", "Avocado": "Avocados, raw, all commercial varieties", "Lemon": "Lemons, raw, without peel",
        "Dates": "Dates, medjool", "Raisins": "Raisins, dark, seedless", "Dried apricots": "Apricots, dried, sulfured, uncooked",
        "Orange juice": "Orange juice, raw", "Coconut water": "Nuts, coconut water",
    },
    "Beans and lentils": {
        "Lentils": "Lentils, mature seeds, cooked, boiled, without salt", "Chickpeas": "Chickpeas (garbanzo beans, bengal gram), mature seeds, cooked, boiled, without salt",
        "Kidney beans": "Beans, kidney, all types, mature seeds, cooked, boiled, without salt", "Black beans": "Beans, black, mature seeds, cooked, boiled, without salt",
        "Mung beans": "Mung beans, mature seeds, cooked, boiled, without salt", "Pigeon peas (toor dal)": "Pigeon peas (red gram), mature seeds, cooked, boiled, without salt",
        "Soya beans": "Soybeans, mature cooked, boiled, without salt", "Tofu": "Tofu, raw, firm, prepared with calcium sulfate", "Hummus": "Hummus, commercial",
    },
    "Grains": {
        "Brown rice": "Rice, brown, long-grain, cooked", "White rice": "Rice, white, long-grain, regular, unenriched, cooked without salt",
        "Oats, dry": "Oats", "Quinoa": "Quinoa, cooked", "Wholewheat pasta": "Pasta, whole-wheat, cooked", "Wholemeal bread": "Bread, whole-wheat, commercially prepared",
        "White bread": "Bread, white, commercially prepared (includes", "Chapati": "Bread, chapati or roti, plain, commercially prepared", "Barley": "Barley, pearled, cooked",
        "Millet": "Millet, cooked", "Instant noodles": "Soup, ramen noodle, any flavor, dry",
    },
    "Nuts and seeds": {
        "Almonds": "Nuts, almonds", "Walnuts": "Nuts, walnuts, english", "Cashews": "Nuts, cashew nuts, raw", "Peanuts": "Peanuts, all types, raw",
        "Pistachios": "Nuts, pistachio nuts, raw", "Pumpkin seeds": "Seeds, pumpkin and squash seed kernels, dried", "Chia seeds": "Seeds, chia seeds, dried",
        "Flaxseed": "Seeds, flaxseed", "Sesame seeds": "Seeds, sesame seeds, whole, dried", "Salted peanuts": "Peanuts, all types, dry-roasted, with salt",
    },
    "Fish, meat and eggs": {
        "Salmon": "Fish, salmon, Atlantic, farmed, cooked, dry heat", "Sardines, tinned": "Fish, sardine, Atlantic, canned in oil, drained solids with bone",
        "Mackerel": "Fish, mackerel, Atlantic, cooked, dry heat", "Tuna, tinned in water": "Fish, tuna, light, canned in water, drained solids", "Prawns": "Crustaceans, shrimp, cooked",
        "Cod": "Fish, cod, Atlantic, cooked, dry heat", "Chicken breast": "Chicken, broilers or fryers, breast, meat only, cooked, roasted",
        "Chicken liver": "Chicken, liver, all classes, cooked, simmered", "Lean beef": "Beef, ground, 95% lean meat / 5% fat, patty, cooked, broiled",
        "Fatty beef mince": "Beef, ground, 70% lean meat / 30% fat, patty, cooked, broiled", "Lamb": "Lamb, ground, cooked, broiled",
        "Bacon": "Pork, cured, bacon, cooked, baked", "Sausage": "Sausage, Italian, pork, mild, cooked, pan-fried", "Ham": "Ham, sliced, regular", "Salami": "Salami, cooked, beef",
        "Eggs": "Egg, whole, cooked, hard-boiled",
    },
    "Dairy": {
        "Milk, skimmed": "Milk, nonfat, fluid, with added vitamin A and vitamin D", "Milk, whole": "Milk, whole, 3.25% milkfat, with added vitamin D",
        "Yoghurt, plain": "Yogurt, plain, low fat", "Greek yoghurt": "Yogurt, Greek, plain, nonfat", "Cottage cheese": "Cheese, cottage, lowfat, 1% milkfat",
        "Cheddar": "Cheese, cheddar (Includes", "Processed cheese": "Cheese, pasteurized process, American, fortified with vitamin D", "Butter": "Butter, salted", "Ghee": "Butter, Clarified butter (ghee)",
        "Ice cream": "Ice creams, vanilla",
    },
    "Drinks, sweets and snacks": {
        "Cola": "Beverages, carbonated, cola, regular", "Honey": "Honey", "Milk chocolate": "Candies, milk chocolate", "Dark chocolate": "Chocolate, dark, 70-85% cacao solids",
        "Crisps": "Snacks, potato chips, plain, salted", "Popcorn, plain": "Snacks, popcorn, air-popped", "Pizza": "Pizza, cheese topping, regular crust, frozen, cooked",
        "French fries": "Fast foods, potato, french fried in vegetable oil", "Doughnut": "Doughnuts, yeast-leavened, glazed", "Soy sauce": "Soy sauce made from soy and wheat",
        "Olive oil": "Oil, olive, salad or cooking", "Coconut oil": "Oil, coconut", "Jam": "Jams and preserves",
    },
}  # fmt: skip


def foods() -> None:
    folder = "FoodData_Central_sr_legacy_food_csv_2018-04/"
    with zipfile.ZipFile(io.BytesIO(download(USDA, "usda-sr-legacy.zip"))) as archive:
        described = {
            r["description"]: r["fdc_id"] for r in csv.DictReader(io.TextIOWrapper(archive.open(folder + "food.csv"), "utf8"))
        }
        wanted: dict[str, tuple[str, str]] = {}
        for group, items in FOODS.items():
            for name, start in items.items():
                matches = sorted((d for d in described if d.lower().startswith(start.lower())), key=len)
                if not matches:
                    raise SystemExit(f"No USDA food starts with: {start}")
                wanted[described[matches[0]]] = (name, group)
        amounts: dict[str, dict[str, float]] = {i: {} for i in wanted}
        for r in csv.DictReader(io.TextIOWrapper(archive.open(folder + "food_nutrient.csv"), "utf8")):
            if r["fdc_id"] in wanted and r["nutrient_id"] in NUTRIENTS:
                amounts[r["fdc_id"]][NUTRIENTS[r["nutrient_id"]]] = round(float(r["amount"]), 2)
    write("foods.json.gz", [{"name": n, "group": g, "fdc_id": int(i), "per100": amounts[i]} for i, (n, g) in wanted.items()])


# ------------------------------------------------------------------ medicines


def medicines() -> None:
    """Names only: labels are looked up live so that they are always current."""
    names: dict[str, str] = {}
    for kind in ("BN", "IN"):
        data = json.loads(download(f"https://rxnav.nlm.nih.gov/REST/allconcepts.json?tty={kind}"))
        for c in data["minConceptGroup"]["minConcept"]:
            name = c["name"].strip()
            if 4 <= len(name) <= 40 and re.fullmatch(r"[A-Za-z][A-Za-z0-9 \-']+", name):
                names[name.lower()] = kind
    write("medicines.json.gz", names)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    topics()
    foods()
    medicines()
