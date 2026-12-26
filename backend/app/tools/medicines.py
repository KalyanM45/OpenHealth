"""Looks a medicine up by name, or by a photo of its pack, and shows its official label.

The photo is read on this server and is never sent anywhere or kept. Only the medicine's name goes out, to openFDA
and RxNorm, to find what is in it and its label.
"""

import asyncio
import io
import itertools
import re
import time
from functools import cached_property
from typing import Any

import httpx
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel
from rapidfuzz import fuzz, process

from app.core.exceptions import InvalidInputError, OpenHealthError, PayloadTooLargeError
from app.core.logging import get_logger
from app.tools.data import load

logger = get_logger("tools.medicines")

RXNORM = "https://rxnav.nlm.nih.gov/REST"
OPENFDA = "https://api.fda.gov/drug/label.json"
MAX_PHOTO = 15 * 1024 * 1024
CACHE_SECONDS = 24 * 3600

#: The same substance, as it is named outside the United States.
SYNONYMS = {
    "paracetamol": "acetaminophen", "salbutamol": "albuterol", "adrenaline": "epinephrine", "frusemide": "furosemide",
    "glibenclamide": "glyburide", "pethidine": "meperidine", "rifampicin": "rifampin", "aciclovir": "acyclovir",
    "ciclosporin": "cyclosporine", "lignocaine": "lidocaine", "amoxycillin": "amoxicillin", "cetrizine": "cetirizine",
}  # fmt: skip

#: Brands from elsewhere that US databases do not know, or give another meaning.
BRANDS = {
    "dolo": ["acetaminophen"], "crocin": ["acetaminophen"], "calpol": ["acetaminophen"], "panadol": ["acetaminophen"],
    "combiflam": ["acetaminophen", "ibuprofen"], "brufen": ["ibuprofen"], "nurofen": ["ibuprofen"], "ecosprin": ["aspirin"],
    "disprin": ["aspirin"], "asthalin": ["albuterol"], "ventolin": ["albuterol"], "glycomet": ["metformin"],
    "telma": ["telmisartan"], "azithral": ["azithromycin"],
}  # fmt: skip
ALSO = BRANDS | {name: [us] for name, us in SYNONYMS.items()}

#: Label parts worth showing, in the order they matter. Over-the-counter and prescription labels use different ones.
PARTS = [
    ("Serious warning", ["boxed_warning"]),
    ("What it is for", ["indications_and_usage", "purpose"]),
    ("Do not take it if", ["do_not_use", "contraindications"]),
    ("Check with a doctor or pharmacist first if", ["ask_doctor", "ask_doctor_or_pharmacist"]),
    ("Taking other medicines", ["drug_interactions"]),
    ("How it is taken", ["dosage_and_administration"]),
    ("Warnings", ["warnings", "warnings_and_cautions"]),
    ("While taking it", ["when_using"]),
    ("Stop and get help if", ["stop_use"]),
    ("Side effects", ["adverse_reactions"]),
    ("Pregnancy and breastfeeding", ["pregnancy_or_breast_feeding", "pregnancy"]),
    ("Taking too much", ["overdosage", "keep_out_of_reach_of_children"]),
    ("Storing it", ["storage_and_handling"]),
]


class LookupFailedError(OpenHealthError):
    status_code = 502
    code = "lookup_failed"


class NotReadableError(OpenHealthError):
    status_code = 503
    code = "photo_reading_unavailable"


class Part(BaseModel):
    title: str
    text: str


class Label(BaseModel):
    product: str
    maker: str | None
    #: True when it can be bought without a prescription in the United States.
    over_the_counter: bool
    updated: str
    url: str
    parts: list[Part]


class Mention(BaseModel):
    """What the label of one medicine says about another."""

    medicine: str
    about: str
    text: str


class Medicine(BaseModel):
    asked: str
    #: Asked for by the name used outside the United States, rather than by a brand.
    synonym: bool = False
    #: Active ingredients, as RxNorm names them.
    ingredients: list[str]
    label: Label | None
    #: Names like the one typed, when nothing was found under it.
    close: list[str] = []
    #: Several medicines typed at once, that are not sold as one product.
    several: list[str] = []
    mentions: list[Mention] = []


class PhotoReading(BaseModel):
    #: Medicine names found in the text, best first.
    names: list[str]
    text: list[str]


#: Ordinary words on packs that are also, or nearly, product names.
NOT_NAMES = set("tablet tablets capsule capsules each contains film coated store below keep children medicine prescription only relief pain "
                "extra strength dose dosage pack india limited pharma health care oral suspension syrup cream daily adult adults fast "
                "acting active ingredient release before after with from warning exp batch date price inclusive taxes schedule drug "
                "registered medical practitioner sold retail protect light moisture original formula advanced maximum cold cough night "
                "stomach blood sugar fever power gold plus forte total complete natural skin water sodium calcium zinc iron".split())  # fmt: skip


class MedicineNames:
    """Every medicine name we know, and which of them are generic rather than brands."""

    def __init__(self, products: dict[str, str] | None = None) -> None:
        self._products = load("medicines") if products is None else products
        self._all = sorted({*self._products, *ALSO})

    def is_generic(self, name: str) -> bool:
        return self._products.get(name) == "IN"

    def suggest(self, typed: str) -> list[str]:
        text = typed.lower().strip()
        starts = [n for n in self._all if n.startswith(text)]
        if starts:
            return sorted(starts, key=lambda n: (n not in ALSO, not self.is_generic(n), len(n), n))[:7]
        return [n for n, _, _ in process.extract(text, self._all, scorer=fuzz.ratio, limit=4, score_cutoff=78)]

    def like(self, typed: str) -> list[str]:
        """Names one could have meant. Nothing when the name itself is on the list."""
        text = re.sub(r"[^a-z\- ]+", " ", typed.lower()).strip()
        if text in self._all:
            return []
        near = process.extract(text, self._all, scorer=fuzz.ratio, limit=8, score_cutoff=80)
        return sorted((n for n, _, _ in near), key=lambda n: (not (self.is_generic(n) or n in ALSO), -fuzz.ratio(text, n)))[:3]

    def found_in(self, lines: list[str]) -> list[str]:
        """Medicine names in the text of a pack, best first, allowing for a misread letter."""
        known, found = set(self._all), {}
        for position, line in enumerate(lines):
            tokens = [t for t in re.findall(r"[a-z][a-z\-]{3,}", line.lower()) if t not in NOT_NAMES]
            pairs = [f"{a} {b}" for a, b in itertools.pairwise(tokens)]
            for t in pairs + tokens:
                if t in known:
                    score = 100.0
                elif len(t) >= 6 and (near := process.extractOne(t, self._all, scorer=fuzz.ratio, score_cutoff=88)):
                    t, score = near[0], near[1]
                else:
                    continue
                # Generic names are safer to look up than brands, which differ between countries.
                generic = self.is_generic(t) or t in ALSO
                found[t] = max(found.get(t, 0), score + 12 * generic + min(len(t), 12) - position * 0.2)
        ranked = sorted(found, key=lambda n: -found[n])
        return [n for n in ranked if not any(n != other and n in other.split() for other in ranked)][:5]


class DrugDatabase:
    """openFDA and RxNorm over HTTP. Answers are remembered for a day."""

    def __init__(self) -> None:
        self._cache: dict[str, tuple[float, Any]] = {}

    async def fetch(self, url: str, params: dict[str, str]) -> dict:
        """GET as JSON, remembered for a day. "Nothing found" comes back as an empty dict."""
        key = f"{url}?{sorted(params.items())}"
        if key in self._cache and time.monotonic() - self._cache[key][0] < CACHE_SECONDS:
            return self._cache[key][1]
        try:
            # Both services drop the odd connection, so try again before giving up.
            async with httpx.AsyncClient(timeout=8, transport=httpx.AsyncHTTPTransport(retries=2)) as client:
                response = await client.get(url, params=params)
            data = {} if response.status_code == 404 else response.raise_for_status().json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Lookup failed", extra={"service": httpx.URL(url).host, "error": type(exc).__name__})
            raise LookupFailedError("The medicine database is not answering. Try again in a minute.") from exc
        if len(self._cache) > 500:
            self._cache.clear()
        self._cache[key] = (time.monotonic(), data)
        return data


def _about(label: Label, names: list[str]) -> str:
    """What a label says from where it first names one of these medicines, up to the end of a sentence."""
    wanted = re.compile("|".join(rf"\b{re.escape(n)}\b" for n in names), re.IGNORECASE)
    for part in label.parts:
        if part.title in ("What it is for", "Side effects"):
            continue
        sentences = [s.strip(" •") for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])|\s•\s", part.text)]
        if (at := next((i for i, s in enumerate(sentences) if wanted.search(s)), None)) is None:
            continue
        # The first sentence alone can mislead: "Studies showed no effect" is often followed by "However".
        said = ""
        for sentence in sentences[at : at + 4]:
            if said and len(said) + len(sentence) > 600:
                break
            said = f"{said} {sentence}".strip()
        return said if len(said) <= 700 else said[:700].rsplit(" ", 1)[0] + " …"
    return ""


class PackReader:
    """Reads the text on a photo of a pack, on this server."""

    @cached_property
    def _engine(self) -> Any:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError as exc:
            logger.warning("RapidOCR is not installed, so photos cannot be read")
            raise NotReadableError("Reading photos is not set up on this server. Type the name instead.") from exc
        return RapidOCR()

    def read(self, blob: bytes) -> list[str]:
        try:
            image = ImageOps.exif_transpose(Image.open(io.BytesIO(blob))).convert("RGB")
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise InvalidInputError("That file is not a photo we can open. Use a JPG or PNG.") from exc
        image.thumbnail((1600, 1600))
        result, _ = self._engine(np.asarray(image)[:, :, ::-1])
        return [text for _, text, score in result or [] if float(score) > 0.5]


class MedicineService:
    """Works out what is in a medicine and finds its official label."""

    def __init__(self, names: MedicineNames, database: DrugDatabase, reader: PackReader) -> None:
        self.names = names
        self.database = database
        self.reader = reader

    async def look_up(self, name: str) -> Medicine:
        asked = [part.strip() for part in re.split(r"\s*(?:,|;|&|\+|/|\band\b|\bwith\b)\s*", name.lower()) if len(part.strip()) > 2]
        if len(asked) > 1:
            return await self._together(name, asked[:4])
        try:
            ingredients = await self.ingredients_of(name)
        except LookupFailedError:
            # A misspelled name is only looked up online because it is not on our own list.
            if close := self.names.like(name):
                return Medicine(asked=name, ingredients=[], label=None, close=close)
            raise
        if not ingredients:
            return Medicine(asked=name, ingredients=[], label=None, close=self.names.like(name))
        label = await self.label_for(ingredients) if ingredients else None
        # What someone takes is private, so the name is never logged.
        logger.info("Medicine looked up", extra={"recognised": bool(ingredients), "label": label is not None})
        synonym = any(w in SYNONYMS for w in name.lower().split())
        return Medicine(asked=name, synonym=synonym, ingredients=ingredients, label=label)

    async def _together(self, name: str, asked: list[str]) -> Medicine:
        """Several medicines: one product when they are sold as one, otherwise what their labels say about each other."""
        found = await asyncio.gather(*(self.ingredients_of(a) for a in asked))
        if missing := [a for a, i in zip(asked, found, strict=True) if not i]:
            return Medicine(asked=missing[0], ingredients=[], label=None, close=self.names.like(missing[0]))
        ingredients = list(dict.fromkeys(i for each in found for i in each))
        logger.info("Medicines looked up together", extra={"count": len(ingredients)})
        if both := await self.label_for(ingredients):
            return Medicine(asked=name, ingredients=ingredients, label=both)
        labels = await asyncio.gather(*(self.label_for(i, prescription=True) for i in found))
        mentions = [
            Mention(medicine=a, about=b, text=text)
            for a, label in zip(asked, labels, strict=True)
            for b, others in zip(asked, found, strict=True)
            if a != b and label and (text := _about(label, [b, *others]))
        ]
        return Medicine(asked=name, ingredients=ingredients, label=None, several=asked, mentions=mentions)

    async def read_photo(self, blob: bytes) -> PhotoReading:
        if len(blob) > MAX_PHOTO:
            raise PayloadTooLargeError("That photo is larger than 15 MB")
        lines = await asyncio.to_thread(self.reader.read, blob)
        names = self.names.found_in(lines)
        logger.info("Pack photo read", extra={"lines": len(lines), "names": len(names)})
        return PhotoReading(names=names, text=lines)

    async def ingredients_of(self, name: str) -> list[str]:
        clean = re.sub(r"\b\d+(\.\d+)?\s*(mg|mcg|g|ml|iu|%)?\b", " ", name.lower())
        clean = re.sub(r"[^a-z\- /+]", " ", clean).strip()
        first = clean.split(" ")[0] if clean else ""
        for known in (clean, first):
            if known in ALSO:
                return ALSO[known]
            if self.names.is_generic(known):
                return [known]
        if len(first) < 3:
            return []
        branded = await self.database.fetch(OPENFDA, {"search": f'openfda.brand_name:"{clean}"', "limit": "20"})
        products = [r["openfda"] for r in branded.get("results", []) if r.get("openfda", {}).get("substance_name")]
        if products:
            # "Tylenol" should mean plain Tylenol, not Tylenol PM.
            plain = min(products, key=lambda p: (len(p["substance_name"]), len(p["brand_name"][0])))
            return sorted(s.lower() for s in plain["substance_name"])
        found = await self.database.fetch(f"{RXNORM}/approximateTerm.json", {"term": clean, "maxEntries": "4"})
        for candidate in (found.get("approximateGroup") or {}).get("candidate") or []:
            # RxNorm always offers something, so check that it is really what was typed.
            label = (candidate.get("name") or "").lower()
            if label and fuzz.partial_ratio(first, label) < 80:
                continue
            related = await self.database.fetch(f"{RXNORM}/rxcui/{candidate['rxcui']}/related.json", {"tty": "IN"})
            for group in (related.get("relatedGroup") or {}).get("conceptGroup") or []:
                names = [c["name"].lower() for c in group.get("conceptProperties") or []]
                if names:
                    return sorted(dict.fromkeys(names))
        return []

    async def label_for(self, ingredients: list[str], *, prescription: bool = False) -> Label | None:
        """The label of a product with exactly these ingredients, in the plainest wording there is.

        `prescription` prefers the longer label for doctors, which names more of the medicines that do not go together.
        """
        every = " AND ".join(f'openfda.substance_name:"{i}"' for i in ingredients)
        options: list[dict] = []
        kinds = ["HUMAN OTC DRUG", "HUMAN PRESCRIPTION DRUG"]
        for kind in reversed(kinds) if prescription else kinds:
            found = await self.database.fetch(OPENFDA, {"search": f'{every} AND openfda.product_type:"{kind}"', "limit": "25"})
            options += found.get("results", [])
            exact = [r for r in options if len(r.get("openfda", {}).get("substance_name", [])) == len(ingredients)]
            # Homeopathic products share ingredient names but not strengths or evidence.
            exact = [r for r in exact if "homeopath" not in str(r).lower()]
            if exact:
                return self._label(max(exact, key=lambda r: ("indications_and_usage" in r, r.get("effective_time", ""))))
        return None

    @classmethod
    def _label(cls, result: dict) -> Label:
        info = result.get("openfda", {})
        parts = []
        for title, keys in PARTS:
            text = " • ".join(cls._tidy(t) for k in keys for t in result.get(k, []))
            if text and not any(p.text == text for p in parts):
                parts.append(Part(title=title, text=text))
        day = result.get("effective_time", "")
        return Label(
            product=(info.get("brand_name") or info.get("generic_name") or ["Unnamed product"])[0],
            maker=(info.get("manufacturer_name") or [None])[0],
            over_the_counter="OTC" in " ".join(info.get("product_type", [])),
            updated=f"{day[:4]}-{day[4:6]}-{day[6:8]}" if len(day) == 8 else "",
            url=f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={result.get('set_id', '')}",
            parts=parts,
        )

    @staticmethod
    def _tidy(text: str) -> str:
        # Printed bullets, which arrive as odd symbols.
        text = re.sub(r"\s*[\u25a0\u25aa\u25cf\u2022\uf0b7\ufffd\ue000-\uf8ff]+\s*", " • ", text)
        text = re.sub(r"\s+", " ", text).strip()
        # Headings of the printed box that end up in the middle of a sentence.
        text = re.sub(r"(?<=[a-z.]) Purposes?\b[:\s]*", " • ", text)
        # Drop the printed heading, such as "1 INDICATIONS AND USAGE" or "Warnings".
        text = re.sub(r"^(\d+(\.\d+)?\s+)?[A-Z][A-Z ,&/\-]{8,}(?=\s[A-Z0-9(•])\s*", "", text)
        return re.sub(r"^(Uses?|Warnings?|Directions|Other information|Purposes?)\b[:\s]*", "", text)
