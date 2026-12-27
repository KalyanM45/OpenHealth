"""Scans stored as slices with numbered outlines."""

import io
import zipfile
from dataclasses import replace

import numpy as np
from PIL import Image

from openhealth_ml.vision import STACKS


def png(values: np.ndarray) -> bytes:
    out = io.BytesIO()
    Image.fromarray(values.astype(np.uint8)).save(out, "PNG")
    return out.getvalue()


def test_only_people_with_outlines_are_used_and_only_the_tumour_counts() -> None:
    source = replace(STACKS["kidney-tumour"], most=5, least=4, clear=frozenset({"00000"}))
    kidney, tumour = np.zeros((8, 8)), np.zeros((8, 8))
    kidney[4:8, 2:6] = 254  # alone in its slice, a kidney is as bright as a tumour is next to one
    tumour[4:8, 2:6] = 127
    tumour[2:4, 2:4] = 254
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w") as archive:
        for case, outline in (("00000", kidney), ("00001", tumour), ("00002", None), ("00003", kidney)):
            for k in range(20):
                name = f"case_{case}_slice_{k:03d}.png"
                archive.writestr(f"kits19_png/case_{case}/imaging/{name}", png(np.full((8, 8), k)))
                if outline is not None:
                    archive.writestr(f"kits19_png/case_{case}/segmentation/{name}", png(outline))
    with zipfile.ZipFile(memory) as archive:
        scans = source.scans(archive, 0)
        assert {p: s.ill for p, s in scans.items()} == {"00000": False, "00001": True}
        slices = list(scans["00001"].slices())
    assert len(slices) == 5
    assert [int(image[0, 0]) for image, _ in slices] == sorted({int(image[0, 0]) for image, _ in slices})
    assert slices[0][1].sum() == 4 * 255


def test_slivers_and_marks_on_healthy_people_are_dropped() -> None:
    source = replace(STACKS["liver-tumour"], most=3, least=9, clear=frozenset({"1"}))
    sliver, tumour = np.zeros((40, 40)), np.zeros((40, 40))
    sliver[5, 2:35] = 2
    tumour[10:20, 5:12] = 2
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w") as archive:
        for person, outline in ((1, tumour), (2, sliver), (3, tumour)):
            for k in range(3):
                name = f"volume-{person}_slice_{k}.jpg"
                archive.writestr(f"train_images/train_images/{name}", png(np.zeros((40, 40))))
                archive.writestr(f"train_masks/train_masks/{name}", png(outline))
    with zipfile.ZipFile(memory) as archive:
        scans = source.scans(archive, 0)
        assert {p: s.ill for p, s in scans.items()} == {"1": False, "3": True}
        assert not any(mask.any() for _, mask in scans["1"].slices())
        # The slices are turned upright, and their outlines with them.
        mask = next(iter(scans["3"].slices()))[1]
        assert mask[5:12, 10:20].all() and mask.sum() == 70 * 255
