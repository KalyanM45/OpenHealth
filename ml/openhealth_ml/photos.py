"""Collections of pictures that carry a label but no marked area: skin, chest, blood cells and knees.

    python -m openhealth_ml.photos skin

Writes every picture at the sizes the trainer may use, and a table that says who it belongs to and on which side of the split.
"""

import argparse
import hashlib
import io
import re
import shutil
import struct
import threading
import zipfile
from abc import ABC, abstractmethod
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import ClassVar

import numpy as np
import pandas as pd
import yaml
from app.core.exceptions import InvalidInputError
from app.core.logging import get_logger
from app.vision.frames import describe, load_frames
from app.vision.sorter import fit_square
from PIL import Image, ImageOps

from openhealth_ml.cli import run
from openhealth_ml.images import near_copies
from openhealth_ml.ingest import fetch

logger = get_logger("ml.photos")

DATA = Path("data")
SIZES = (128, 224, 320)
KAGGLE = "https://www.kaggle.com/api/v1/datasets/download"


@dataclass(frozen=True)
class Kind:
    key: str
    name: str
    flagged: bool


@dataclass(frozen=True)
class Photo:
    name: str
    kind: str
    person: str
    member: str  # path inside the archive
    side: str | None = None  # set when the makers of the data chose the test themselves


class Album(ABC):
    """Where the pictures of one condition come from and how to read their labels."""

    title: ClassVar[str]
    url: ClassVar[str]
    archive: ClassVar[tuple[str, str]]  # address, sha256
    kinds: ClassVar[tuple[Kind, ...]]
    population: ClassVar[str]
    caveats: ClassVar[tuple[str, ...]]
    person: ClassVar[str] = "people"  # what one group of pictures stands for
    color: ClassVar[bool] = False
    turns: ClassVar[str] = "none"  # how a picture may be turned and still be possible: none, mirror or any
    look_for_copies: ClassVar[bool] = False  # whether nearly identical pictures should be found and kept together

    def __init__(self, disease_id: str) -> None:
        self.raw = DATA / "raw" / f"{disease_id}.zip"

    def open(self) -> zipfile.ZipFile:
        fetch(*self.archive, self.raw)
        return zipfile.ZipFile(self.raw)

    def load(self, archive: zipfile.ZipFile, member: str) -> bytes:
        return archive.read(member)

    @abstractmethod
    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]: ...


class Skin(Album):
    title = "HAM10000 (Tschandl et al. 2018)"
    url = "https://doi.org/10.7910/DVN/DBW86T"
    archive = (f"{KAGGLE}/kmader/skin-cancer-mnist-ham10000", "9c3fffba9a8522470472d13216cf2d4df7f3634880e5ff4ba6f0ba52daf5ebad")
    kinds = (
        Kind("nv", "Mole", False),
        Kind("bkl", "Harmless age spot or keratosis", False),
        Kind("df", "Dermatofibroma", False),
        Kind("vasc", "Blood vessel mark", False),
        Kind("akiec", "Actinic keratosis or Bowen's disease", True),
        Kind("bcc", "Basal cell carcinoma", True),
        Kind("mel", "Melanoma", True),
    )
    population = "10,015 dermatoscope photos of 7,470 skin spots, from clinics in Austria and Australia"
    caveats = (
        "Nearly all photos show light skin. It has not been tested on dark skin and may miss cancers there.",
        "It learned from photos taken through a dermatoscope. An ordinary phone photo looks different and will give worse results.",
        "Photos of the same spot are kept together, but the data does not say which spots belong to one person.",
        "It knows seven kinds of spots. Rashes, warts, infections and rare cancers will be put into one of the seven.",
    )
    person = "skin spots"
    color = True
    turns = "any"

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        where = {PurePosixPath(n).stem: n for n in sorted(archive.namelist()) if n.lower().endswith(".jpg")}
        with archive.open("HAM10000_metadata.csv") as fh:
            table = pd.read_csv(fh)
        for row in table.itertuples():
            yield Photo(row.image_id, row.dx, row.lesion_id, where[row.image_id])


class Pneumonia(Album):
    title = "Chest X-Ray Images (Kermany et al. 2018)"
    url = "https://data.mendeley.com/datasets/rscbjbr9sj/2"
    archive = (f"{KAGGLE}/paultimothymooney/chest-xray-pneumonia", "f569fe885b0f921e836f3d6bcc8d7b3442f5e0ca4db4533d06b8cf25d2114ea1")
    kinds = (
        Kind("normal", "Clear lungs", False),
        Kind("virus", "Viral pneumonia", True),
        Kind("bacteria", "Bacterial pneumonia", True),
    )
    population = "chest X-rays of children aged one to five at one hospital in Guangzhou, China"
    caveats = (
        "Every X-ray is of a child under six. It has not been tested on adults.",
        "The healthy children were chosen for the data, so other lung problems are missing and may be misread.",
    )

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            if not (n.startswith("chest_xray/") and n.endswith(".jpeg")) or "__MACOSX" in n or n.count("/") != 3:
                continue
            _, side, folder, file = n.split("/")
            person = re.match(r"person\d+|(?:NORMAL2-)?IM-\d+", file)
            if person is None:
                continue
            kind = "normal" if folder == "NORMAL" else "bacteria" if "bacteria" in file else "virus"
            # The makers' own test stays the test. Numbers restart between their folders, so the folder is part of the name.
            yield Photo(f"{side}-{PurePosixPath(n).stem}", kind, f"{side}-{person[0]}", n, "test" if side == "test" else None)


class Malaria(Album):
    title = "NIH malaria cell images (Rajaraman et al. 2018)"
    url = "https://lhncbc.nlm.nih.gov/LHC-research/LHC-projects/image-processing/malaria-datasheet.html"
    archive = (
        "https://data.lhncbc.nlm.nih.gov/public/Malaria/cell_images.zip",
        "0a949556b2414159b5100192609805376654c4266d8d187be9b1922fad43c668",
    )
    kinds = (Kind("clear", "Healthy red blood cell", False), Kind("parasite", "Cell with a malaria parasite", True))
    population = "27,558 stained red blood cells from about 200 people at one hospital in Chittagong, Bangladesh"
    caveats = (
        "It reads one cut-out cell at a time. A diagnosis needs hundreds of cells from the same blood smear.",
        "All parasites are of one species, Plasmodium falciparum. Others may be missed.",
        "All slides were stained and photographed the same way. Other laboratories' slides may look different to it.",
    )
    color = True
    turns = "any"

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            if n.endswith(".png"):
                path = PurePosixPath(n)
                kind = "parasite" if path.parent.name == "Parasitized" else "clear"
                yield Photo(f"{kind}-{path.stem}", kind, re.split(r"_IMG|thin", path.stem, flags=re.IGNORECASE)[0], n)


class KneeArthritis(Album):
    title = "Knee osteoarthritis severity grading (Chen 2018), from the Osteoarthritis Initiative"
    url = "https://data.mendeley.com/datasets/56rmx5bjcr/1"
    archive = (
        f"{KAGGLE}/shashwatwork/knee-osteoarthritis-dataset-with-severity",
        "9224efa3346c05b8cf5092cc82d847aadfb457c84dedbc3179fcf7aa7f740421",
    )
    kinds = (
        Kind("grade_0", "No arthritis", False),
        Kind("grade_1", "Doubtful signs", False),
        Kind("grade_2", "Mild arthritis", True),
        Kind("grade_3", "Moderate arthritis", True),
        Kind("grade_4", "Severe arthritis", True),
    )
    population = "knee X-rays from a US study of people aged 45 to 79 who had arthritis or a raised risk of it"
    caveats = (
        "Doctors often disagree on the lower grades, above all on 'doubtful'. So does the model.",
        "It needs a cut-out of one knee from a standing X-ray. A picture of both knees will not work.",
        "An X-ray does not show how much a knee hurts.",
    )
    turns = "mirror"

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            path = PurePosixPath(n)
            # `auto_test` holds the test knees again, cut out by a program.
            if path.suffix == ".png" and path.parts[-3] in ("train", "val", "test") and (found := re.match(r"\d+", path.stem)):
                yield Photo(path.stem, f"grade_{path.parent.name}", found[0], n)


class Retina(Album):
    title = "APTOS 2019 Blindness Detection, resized to 224 pixels"
    url = "https://www.kaggle.com/c/aptos2019-blindness-detection"
    archive = (
        f"{KAGGLE}/sovitrath/diabetic-retinopathy-224x224-2019-data",
        "8a6c20b4b645efa026e1695511e5eadf8a8bf0dd5bbf5d906f35b53919020ce3",
    )
    folders: ClassVar[dict[str, str]] = {
        "No_DR": "none", "Mild": "mild", "Moderate": "moderate", "Severe": "severe", "Proliferate_DR": "proliferative",
    }  # fmt: skip
    kinds = (
        Kind("none", "No damage", False),
        Kind("mild", "Mild damage", True),
        Kind("moderate", "Moderate damage", True),
        Kind("severe", "Severe damage", True),
        Kind("proliferative", "New blood vessels", True),
    )
    population = "retinal photographs of people with diabetes, taken by Aravind Eye Hospital in rural India"
    caveats = (
        "The data does not say which photos belong to one person, so both eyes of someone can sit in training and test.",
        "It looks for damage by diabetes only. Glaucoma, cataract and other eye diseases are not covered.",
        "Doctors often disagree by one grade, and so does the model.",
    )
    person = "photos"
    color = True
    turns = "any"

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            path = PurePosixPath(n)
            if path.suffix == ".png":
                yield Photo(path.stem, self.folders[path.parent.name], path.stem, n)


class Leukaemia(Album):
    title = "C-NMC 2019 (Gupta et al.)"
    url = "https://doi.org/10.7937/tcia.2019.dc64i46r"
    archive = (f"{KAGGLE}/andrewmvd/leukemia-classification", "19e237f8064d502c46e0b0b3ba5c29596c336f61bee5d38dbe58192299ec2412")
    kinds = (Kind("healthy", "Healthy white blood cell", False), Kind("blast", "Leukaemia cell", True))
    population = "10,661 white blood cells of 73 people from one hospital in New Delhi, India"
    caveats = (
        "It reads one cut-out cell at a time. A diagnosis needs many cells, a doctor and further tests.",
        "All cells were stained and photographed in one laboratory. Other laboratories' pictures may look different to it.",
        "It knows acute lymphoblastic leukaemia only, the most common cancer in children.",
    )
    color = True
    turns = "any"

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            if "training_data" in n and (m := re.match(r"UID_(H?\d+)_\d+_\d+_(all|hem)", PurePosixPath(n).stem)):
                yield Photo(PurePosixPath(n).stem, "blast" if m[2] == "all" else "healthy", m[1], n)


class Mpox(Album):
    title = "Monkeypox Skin Lesion Dataset (Ali et al. 2022)"
    url = "https://arxiv.org/abs/2207.03342"
    archive = (f"{KAGGLE}/nafin59/monkeypox-skin-lesion-dataset", "e061dd0815a5bf4e194f310735690fde4b4cbb2284cbc821698244e02edb16b5")
    kinds = (Kind("other", "Chickenpox or measles", False), Kind("mpox", "Mpox", True))
    population = "227 photos of rashes of 161 people, collected from news sites and medical web pages"
    caveats = (
        "227 photos are very few. Its result on the test photos is a rough estimate.",
        "It has only seen mpox, chickenpox and measles. Every other rash, and healthy skin, will be put into one of the two groups.",
        "The photos come from the web, and nobody checked the diagnoses with a laboratory test.",
    )
    color = True
    turns = "any"

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            # The data also holds enlarged copies of the same photos. They would sit in training and test at once.
            if n.startswith("Original Images/") and n.endswith(".jpg"):
                stem = PurePosixPath(n).stem
                yield Photo(stem, "other" if stem.startswith("NM") else "mpox", stem.split("_")[0], n)


class FootUlcer(Album):
    title = "Diabetic Foot Ulcer patches (Alzubaidi et al. 2020)"
    url = "https://doi.org/10.1007/s11042-019-07820-w"
    archive = (f"{KAGGLE}/laithjj/diabetic-foot-ulcer-dfu", "a93325f17a84b108e28bdeae0de413b6798dd9968af3697c43beafa845bb5f87")
    kinds = (Kind("healthy", "Healthy skin", False), Kind("ulcer", "Foot ulcer", True))
    population = "713 different cut-outs of foot photos from a hospital in Nasiriyah, Iraq"
    caveats = (
        "The data does not say which cut-outs come from one foot, so parts of the same foot can sit in training and test.",
        "It only tells an open wound from healthy skin. It says nothing about infection or blood flow.",
        "A photo of a whole foot will not work well. It needs a close view of one spot.",
    )
    person = "cut-outs"
    color = True
    turns = "any"

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            path = PurePosixPath(n)
            if "/Patches/" in n and path.suffix.lower() in (".jpg", ".png"):
                kind = "ulcer" if path.parent.name.startswith("Abnormal") else "healthy"
                yield Photo(f"{kind}-{path.stem}", kind, f"{kind}-{path.stem}", n)


class Nails(Album):
    title = "Nail Disease Detection Dataset"
    url = "https://www.kaggle.com/datasets/nikhilgurav21/nail-disease-detection-dataset"
    archive = (
        f"{KAGGLE}/nikhilgurav21/nail-disease-detection-dataset",
        "46456cc4341a00724f0f1e2d57def42a4b921f4b627af75d15321c5da98ac21d",
    )
    folders: ClassVar[dict[str, str]] = {
        "Healthy_Nail": "healthy", "pitting": "pitting", "Onychogryphosis": "ram_horn", "clubbing": "clubbing",
        "blue_finger": "blue", "Acral_Lentiginous_Melanoma": "melanoma",
    }  # fmt: skip
    kinds = (
        Kind("healthy", "Healthy nail", False),
        Kind("pitting", "Pitting", True),
        Kind("ram_horn", "Ram's horn nail", True),
        Kind("clubbing", "Clubbing", True),
        Kind("blue", "Blue finger", True),
        Kind("melanoma", "Melanoma under the nail", True),
    )
    population = "photos of nails collected from the web"
    caveats = (
        "The photos come from the web, and nobody confirmed the diagnoses.",
        "It knows five diseases. Fungus, the most common one, is not among them.",
        "Healthy nails are the smallest group in the data, so healthy nails are flagged too often.",
    )
    person = "photos"
    color = True
    turns = "any"

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            path = PurePosixPath(n)
            if path.suffix == ".jpg" and path.parent.name in self.folders:
                kind = self.folders[path.parent.name]
                # "h104_png.rf.a9d8.jpg": everything after ".rf." names a changed copy of the same photo.
                first = path.stem.split(".rf.")[0]
                yield Photo(f"{kind}-{path.stem}", kind, f"{kind}-{first}", n)


class SickleCell(Album):
    title = "Sickle Cell Disease Dataset (Tushabe et al. 2024)"
    url = "https://www.kaggle.com/datasets/florencetushabe/sickle-cell-disease-dataset"
    archive = (
        f"{KAGGLE}/florencetushabe/sickle-cell-disease-dataset",
        "60741ca646c0c0f0945038ea1a199fcadaa7e43091905099b170066d758fe46c",
    )
    kinds = (Kind("clear", "No sickle cells", False), Kind("sickle", "Sickle cells", True))
    population = "569 blood smears seen through a microscope, from hospitals in eastern Uganda"
    caveats = (
        "The slides of ill people were stained in more ways than the others, and the model may have learned some of that.",
        "It cannot tell sickle cell disease from the harmless trait, in which a few cells can look the same.",
        "The data does not say which slides come from one person.",
    )
    person = "slides"
    color = True
    turns = "any"
    look_for_copies = True

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            path = PurePosixPath(n)
            # "Labelled" holds the same slides again, with arrows drawn on the ill cells.
            if path.suffix.lower() == ".jpg" and path.parent.name in ("Unlabelled", "Clear"):
                kind = "clear" if path.parent.name == "Clear" else "sickle"
                yield Photo(f"{kind}-{path.stem}", kind, f"{kind}-{path.stem}", n)


class EarInfection(Album):
    title = "Eardrum Dataset (Basaran et al. 2020)"
    url = "https://doi.org/10.1016/j.bspc.2019.101734"
    archive = (
        f"{KAGGLE}/erdalbasaran/eardrum-dataset-otitis-media",
        "fdd7013761e77e9806c816739480244c64783c81564fda5689c97ee2a51e1066",
    )
    folders: ClassVar[dict[str, str]] = {
        "Normal": "normal", "Earwax": "wax", "tympanoskleros": "scars", "Aom": "acute", "Chornic": "chronic", "OtitExterna": "outer",
    }  # fmt: skip
    kinds = (
        Kind("normal", "Healthy eardrum", False),
        Kind("wax", "Earwax", False),
        Kind("scars", "Old scars on the eardrum", False),
        Kind("acute", "Middle ear infection", True),
        Kind("chronic", "Long-lasting middle ear infection", True),
        Kind("outer", "Outer ear infection", True),
    )
    population = "925 otoscope photos of patients at one hospital in Ankara, Turkey"
    caveats = (
        "The data does not say which photos come from one person. Both ears of someone can sit in training and test.",
        "Outer ear infections and scars are rare in the data, so the exact kind is less certain than the main result.",
        "It needs a photo taken with an otoscope. A phone at the ear does not reach the eardrum.",
    )
    person = "photos"
    color = True
    turns = "any"
    look_for_copies = True

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            path = PurePosixPath(n)
            if path.suffix == ".tiff" and path.parent.name in self.folders:
                kind = self.folders[path.parent.name]
                yield Photo(path.stem, kind, path.stem, n)


class SoreThroat(Album):
    title = "Pharyngitis images (Yoo et al. 2020)"
    url = "https://doi.org/10.1016/j.compbiomed.2020.103980"
    archive = (f"{KAGGLE}/bebeaa/pharyngitis-images-dataset", "d11036e2dc7c08b955494a85d7fcb4d65a96a0d0f44b13555c32e283b26c4fb6")
    kinds = (Kind("clear", "Healthy throat", False), Kind("sore", "Inflamed throat", True))
    population = "about 350 photos of throats, collected from the web and checked by doctors"
    caveats = (
        "About 350 photos are very few. Its result on the test photos is a rough estimate.",
        "It cannot tell a virus from bacteria. Only a swab can.",
        "The photos come from the web and show clear cases. Mild redness is harder.",
    )
    person = "photos"
    color = True
    turns = "mirror"
    look_for_copies = True

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            path = PurePosixPath(n)
            if path.suffix.lower() in (".jpg", ".jpeg"):
                kind = "clear" if path.stem.startswith("no_") else "sore"
                name = re.sub(r"\W+", "-", f"{path.parent.name}-{path.name}").strip("-")
                yield Photo(name, kind, name, n)


class Cervical(Album):
    title = "SIPaKMeD (Plissiti et al. 2018)"
    url = "https://doi.org/10.1109/ICIP.2018.8451588"
    archive = (f"{KAGGLE}/srijanshovit/sipakmed-cropped-5-class", "dd8cdaf7c47111fa5169631f8626bc28cd8ce974607452366073bdfeba4a3512")
    folders: ClassVar[dict[str, str]] = {
        "Superficial-Intermediate": "surface", "Parabasal": "young", "Metaplastic": "changing", "Koliocytotic": "virus",
        "Dyskeratotic": "abnormal",
    }  # fmt: skip
    kinds = (
        Kind("surface", "Surface cell", False),
        Kind("young", "Young cell", False),
        Kind("changing", "Metaplastic cell, harmless", False),
        Kind("virus", "Cell changed by HPV", True),
        Kind("abnormal", "Abnormal cell", True),
    )
    population = "4,049 cells cut out of 966 microscope pictures of Pap smears"
    caveats = (
        "It reads one cut-out cell at a time. A Pap smear holds thousands of them.",
        "Cells from one microscope picture are kept together, but the data does not say which pictures come from one woman.",
        "The cells are small pictures of 66 pixels. Sharper ones look different to it.",
        "With the colours of all cells made alike, it still finds the abnormal ones but clears 86% of the healthy ones "
        "instead of 99%. Slides stained in another laboratory may do the same.",
    )
    person = "microscope pictures"
    color = True
    turns = "any"

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            path = PurePosixPath(n)
            if path.suffix == ".jpg" and path.parent.name in self.folders:
                kind = self.folders[path.parent.name]
                yield Photo(f"{kind}-{path.stem}", kind, f"{kind}-{path.stem.split('_')[0]}", n)


class ThyroidNodule(Album):
    title = "TN5000 (Zhang et al. 2025)"
    url = "https://doi.org/10.1038/s41597-025-05757-4"
    archive = (f"{KAGGLE}/mdajwadhossain/tn5000-classification", "ec7a56d08f9ac8231db66fa3e08208f59a813a19f55d2154402621b76a5dabf1")
    kinds = (Kind("benign", "Harmless nodule", False), Kind("malignant", "Cancerous nodule", True))
    population = "5,000 ultrasound pictures of thyroid nodules from one hospital in Beijing, each checked with a biopsy"
    caveats = (
        "Every picture shows a nodule that a doctor wanted a biopsy of. Seven in ten were cancer, far more than among all nodules.",
        "It cannot tell whether there is a nodule at all.",
        "The data does not say which pictures come from one person.",
    )
    person = "pictures"
    turns = "mirror"

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            path = PurePosixPath(n)
            if path.suffix == ".jpg":
                # The makers' own test stays the test.
                yield Photo(path.stem, path.parent.name, path.stem, n, "test" if path.parts[-3] == "test" else None)


class Tuberculosis(Album):
    title = "Shenzhen chest X-ray set (Jaeger et al. 2014)"
    url = "https://doi.org/10.3978/j.issn.2223-4292.2014.11.20"
    archive = (
        f"{KAGGLE}/raddar/tuberculosis-chest-xrays-shenzhen",
        "da2bb8f624816819bb6e9738471a16ba6949861b57e53b08ac84dd9d14a9665d",
    )
    kinds = (Kind("clear", "No tuberculosis", False), Kind("tuberculosis", "Tuberculosis", True))
    population = "662 people X-rayed at one hospital in Shenzhen, China, half of them with tuberculosis of the lungs"
    caveats = (
        "It was tested on 132 people from the same hospital. X-rays from elsewhere may look different to it.",
        "Those without tuberculosis had clear lungs. Pneumonia, cancer and old scars may be mistaken for it.",
        "An X-ray cannot prove tuberculosis. A sample of spit can.",
    )

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        for n in sorted(archive.namelist()):
            if n.endswith(".png"):
                stem = PurePosixPath(n).stem  # the last digit is the label
                yield Photo(stem, "tuberculosis" if stem.endswith("_1") else "clear", stem, n)


class KidneyStone(Album):
    title = "CT Kidney Dataset (Islam et al. 2022)"
    url = "https://doi.org/10.1038/s41598-022-15634-4"
    archive = (
        f"{KAGGLE}/nazmul0087/ct-kidney-dataset-normal-cyst-tumor-and-stone",
        "9159ca4ddd2618c928fed1e7a21f6d75f14537dd6f0decf47d8fb60ba7ad694d",
    )
    kinds = (
        Kind("normal", "Healthy kidneys", False),
        Kind("cyst", "Cyst", True),
        Kind("stone", "Kidney stone", True),
        Kind("tumor", "Tumour", True),
    )
    population = "12,446 CT slices from several hospitals in Dhaka, Bangladesh"
    caveats = (
        "The data does not name patients. Neighbouring slices were kept together, but some people may still be on both sides.",
        "It reads single slices. A small stone on another slice is missed.",
        "Published results near 100% come from splitting neighbouring slices at random.",
    )
    person = "blocks of neighbouring slices"
    BLOCK = 80

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        """Slices were numbered scan by scan. A block ends where the picture jumps, once it holds enough slices."""
        folders: dict[str, list[tuple[int, str]]] = {}
        for n in archive.namelist():
            path = PurePosixPath(n)
            if path.suffix == ".jpg" and (found := re.search(r"\((\d+)\)", path.stem)):
                folders.setdefault(path.parent.name.lower(), []).append((int(found[1]), n))
        for kind, numbered in sorted(folders.items()):
            numbered.sort()
            small = []
            for _, n in numbered:
                picture = Image.open(io.BytesIO(archive.read(n))).convert("L").resize((24, 24))
                values = np.asarray(picture, np.float32).ravel()
                small.append((values - values.mean()) / (values.std() + 1e-6))
            alike = np.stack(small) @ np.stack(small).T / 576
            block, size, blocks = 0, 0, []
            for i in range(len(numbered)):
                if i and size >= self.BLOCK and alike[i, i - 1] < 0.85:
                    block, size = block + 1, 0
                blocks.append(block)
                size += 1
            # The same scan can turn up again further on. Blocks that share nearly identical slices become one.
            group = np.array(blocks)
            for a, b in zip(*np.nonzero(np.triu(alike, 1) > 0.99), strict=True):
                if group[a] != group[b]:
                    group[group == group[b]] = group[a]
            for (number, n), g in zip(numbered, group.tolist(), strict=True):
                yield Photo(f"{kind}-{number}", kind, f"{kind}-{g}", n)


def bare_png(blob: bytes) -> bytes:
    """A PNG without its notes and colour profile. The outlines of one dataset carry a damaged profile that stops the reader."""
    out, at = [blob[:8]], 8
    while at < len(blob):
        size, name = struct.unpack(">I4s", blob[at : at + 8])
        if name in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"):
            out.append(blob[at : at + 12 + size])
        at += 12 + size
    return b"".join(out)


class Anaemia(Album):
    title = "Eyes-Defy-Anemia (Dimauro et al. 2022)"
    url = "https://doi.org/10.21227/t5s2-4j73"
    archive = (f"{KAGGLE}/harshwardhanfartale/eyes-defy-anemia", "4636959aa2ae17c50a1e97fe5e7271d76bd4e9a328bb0d6133a453d96b95ab3e")
    kinds = (Kind("fine", "Enough haemoglobin", False), Kind("anaemia", "Low haemoglobin", True))
    population = "about 215 people in Italy and India, photographed with a phone next to a blood test"
    caveats = (
        "About 215 people are very few. Its result on the test photos is a rough estimate.",
        "The light and the camera change how red an eyelid looks.",
        "Anaemia here means less than 13 g/dl of haemoglobin for men and less than 12 for women, as the WHO defines it.",
    )
    color = True
    turns = "mirror"

    def photos(self, archive: zipfile.ZipFile) -> Iterator[Photo]:
        names = set(archive.namelist())
        for country in ("India", "Italy"):
            with archive.open(f"dataset anemia/{country}/{country}.xlsx") as fh:
                table = pd.read_excel(io.BytesIO(fh.read()))
            for row in table.itertuples():
                limit = {"M": 13.0, "F": 12.0}.get(str(row.Gender).strip().upper()[:1])
                level = pd.to_numeric(str(row.Hgb).replace(",", "."), errors="coerce")
                if limit is None or np.isnan(level):
                    continue
                folder = f"dataset anemia/{country}/{int(row.Number)}/"
                photo = next((n for n in sorted(names) if n.startswith(folder) and n.lower().endswith(".jpg")), None)
                person = f"{country}-{int(row.Number)}"
                if photo and self._lid(photo) in names:
                    yield Photo(person, "anaemia" if level < limit else "fine", person, photo)

    @staticmethod
    def _lid(photo: str) -> str:
        return f"{photo.rsplit('.', 1)[0]}_palpebral.png"

    def load(self, archive: zipfile.ZipFile, member: str) -> bytes:
        """The inner lower eyelid, cut out along the outline that the makers of the data drew."""
        try:
            photo = ImageOps.exif_transpose(Image.open(io.BytesIO(archive.read(member)))).convert("RGB")
            lid = Image.open(io.BytesIO(bare_png(archive.read(self._lid(member))))).convert("RGBA")
        except OSError:  # one file is damaged
            return b""
        solid = np.asarray(lid)
        shown = (solid[..., 3] > 0) & (solid[..., :3].sum(axis=-1) > 30) & (solid[..., :3].sum(axis=-1) < 750)
        rows, columns = np.flatnonzero(shown.any(axis=1)), np.flatnonzero(shown.any(axis=0))
        scale = photo.width / lid.width
        # The outline is drawn on a smaller copy of the photo.
        if not len(rows) or abs(photo.height / lid.height - scale) > 0.02 * scale:
            return b""
        edge = (columns[-1] - columns[0]) // 12
        box = (columns[0] - edge, rows[0] - edge, columns[-1] + edge, rows[-1] + edge)
        out = io.BytesIO()
        photo.crop(tuple(int(v * scale) for v in box)).save(out, "PNG")
        return out.getvalue()


ALBUMS: dict[str, type[Album]] = {
    "pneumonia": Pneumonia,
    "malaria": Malaria,
    "skin": Skin,
    "knee-arthritis": KneeArthritis,
    "retina": Retina,
    "leukaemia": Leukaemia,
    "mpox": Mpox,
    "foot-ulcer": FootUlcer,
    "nails": Nails,
    "sickle-cell": SickleCell,
    "ear-infection": EarInfection,
    "sore-throat": SoreThroat,
    "cervical": Cervical,
    "thyroid-nodule": ThyroidNodule,
    "tuberculosis": Tuberculosis,
    "kidney-stone": KidneyStone,
    "anaemia": Anaemia,
}


def split_people(table: pd.DataFrame, order: list[str], seed: int, test: float = 0.2, val: float = 0.15) -> pd.Series:
    """Everyone on one side only, with the same share of every kind. Someone with several kinds counts under the rarest."""
    counts = table["kind"].value_counts()
    rank = {k: (counts.get(k, 0), order.index(k)) for k in order}
    rng = np.random.default_rng(seed)
    side = {}
    main = table[table["side"].isna()].groupby("person")["kind"].agg(lambda k: min(k, key=rank.get))
    given = table["side"].eq("test").any()
    for kind in sorted(main.unique()):
        people = rng.permutation(sorted(main.index[main == kind])).tolist()
        n_test = 0 if given else round(len(people) * test)
        n_val = round(len(people) * val)
        side |= {p: "test" if i < n_test else "val" if i < n_test + n_val else "train" for i, p in enumerate(people)}
    return table["side"].fillna(table["person"].map(side))


def prepare(disease_id: str, seed: int) -> pd.DataFrame:
    album = ALBUMS[disease_id](disease_id)
    out = DATA / "photos" / disease_id
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    lock = threading.Lock()
    with album.open() as archive:
        photos = list(album.photos(archive))

        def read(photo: Photo) -> tuple[str, np.ndarray, dict] | None:
            with lock:
                data = album.load(archive, photo.member)
            if not data:
                return None
            try:
                stack = load_frames([(photo.member, data)], 1, color=album.color)
            except InvalidInputError:
                return None
            w, h = stack.size
            return hashlib.md5(data, usedforsecurity=False).hexdigest(), stack.frames[0], {"width": w, "height": h, **describe(stack)}

        sample = [read(p) for p in photos[:: max(1, len(photos) // 100)]]
        side = float(np.median([min(s[2]["width"], s[2]["height"]) for s in sample if s]))
        sizes = [s for s in SIZES if s <= side * 1.15] or list(SIZES[:1])
        depth = 3 if album.color else 1
        stores = {s: np.lib.format.open_memmap(out / f"{s}.npy", "w+", np.uint8, (len(photos), s, s, depth)) for s in sizes}

        def store(job: tuple[int, Photo]) -> dict | None:
            at, photo = job
            if (found := read(photo)) is None:
                return None
            digest, frame, facts = found
            for s, target in stores.items():
                target[at] = fit_square(frame, s).reshape(s, s, depth)
            return {"at": at, "name": photo.name, "kind": photo.kind, "person": photo.person, "side": photo.side,
                    "member": photo.member, "digest": digest, **facts}  # fmt: skip

        with ThreadPoolExecutor(4) as pool:
            rows = [r for r in pool.map(store, enumerate(photos)) if r]
        for target in stores.values():
            target.flush()

    table = pd.DataFrame(rows)
    # Exact copies: drop all when their labels disagree, otherwise keep one, on the test side if there is one there.
    clash = table.groupby("digest")["kind"].transform("nunique") > 1
    kept = table[~clash].sort_values("side", na_position="last", kind="stable").drop_duplicates("digest").sort_values("at")
    if album.look_for_copies:
        frames = np.load(out / f"{sizes[0]}.npy", mmap_mode="r")
        groups = near_copies([Image.fromarray(np.asarray(frames[i]).squeeze()) for i in kept["at"]], 16)
        kept = kept.assign(person=[f"look-{g}" for g in groups])
        kept = kept[kept.groupby("person")["kind"].transform("nunique") == 1]
    kept = kept.assign(side=split_people(kept, [k.key for k in album.kinds], seed)).drop(columns="digest")
    kept.to_csv(out / "table.csv", index=False, lineterminator="\n")
    logger.info("Pictures ready", extra={"found": len(photos), "kept": len(kept), "sizes": sizes, "people": kept["person"].nunique()})
    for name, part in kept.groupby("side"):
        logger.info("Split %s", name, extra={**part["kind"].value_counts().to_dict(), "people": part["person"].nunique()})
    return kept


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disease", choices=ALBUMS)
    args = parser.parse_args()
    prepare(args.disease, yaml.safe_load(Path("params.yaml").read_text())["seed"])


if __name__ == "__main__":
    run(main)
