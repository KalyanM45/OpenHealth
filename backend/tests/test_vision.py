import io

import cv2
import numpy as np
import pytest
from PIL import Image

from app.core.exceptions import InvalidInputError
from app.vision.frames import load_frames
from app.vision.tracking import Detection, iou, track
from tests.conftest import png, slices, zipped

BOX = (0.2, 0.2, 0.4, 0.4)
FAR = (0.7, 0.7, 0.9, 0.9)


def run(*frames: list[tuple[tuple, float]]):
    detections = [[Detection(i, box, score) for box, score in frame] for i, frame in enumerate(frames)]
    return track(detections, start_score=0.5, keep_score=0.2)


def test_iou() -> None:
    assert iou(BOX, BOX) == pytest.approx(1)
    assert iou(BOX, FAR) == 0
    assert iou((0, 0, 0.2, 0.2), (0.1, 0, 0.3, 0.2)) == pytest.approx(1 / 3)


def test_one_lesion_is_one_track() -> None:
    tracks = run([(BOX, 0.9)], [(BOX, 0.8)], [(BOX, 0.7)])
    assert [len(t.detections) for t in tracks] == [3]


def test_two_lesions_stay_apart_and_strongest_is_first() -> None:
    tracks = run([(BOX, 0.6), (FAR, 0.9)], [(FAR, 0.9), (BOX, 0.6)])
    assert [(t.id, t.last.box) for t in tracks] == [(1, FAR), (2, BOX)]


def test_weak_boxes_extend_a_track_but_never_start_one() -> None:
    assert run([(BOX, 0.3)], [(BOX, 0.3)], [(BOX, 0.3)]) == []
    assert [len(t.detections) for t in run([(BOX, 0.9)], [(BOX, 0.3)])] == [2]


def test_short_gaps_are_bridged_and_long_ones_split() -> None:
    hit, miss = [(BOX, 0.9)], []
    assert len(run(hit, hit, miss, miss, hit, hit)) == 1
    assert len(run(hit, hit, miss, miss, miss, hit, hit)) == 2


def test_a_single_frame_blip_is_dropped_unless_there_is_only_one_frame() -> None:
    assert run([(BOX, 0.9)], [], []) == []
    assert len(run([(BOX, 0.9)])) == 1


def test_slices_are_put_in_natural_order() -> None:
    files = [(f"s_{i}.png", png(np.full((40, 40), i, np.uint8))) for i in (10, 2, 1)]
    assert [f[0, 0] for f in load_frames(files, 300).frames] == [1, 2, 10]


def test_zip_ignores_other_files() -> None:
    stack = load_frames([("a.zip", zipped({"1.png": png(slices()[0]), "notes.txt": b"x", "__MACOSX/1.png": b"x"}))], 300)
    assert len(stack.frames) == 1


def test_multipage_tiff_and_16_bit() -> None:
    pages = [Image.fromarray((np.arange(1600, dtype=np.uint16) * 40).reshape(40, 40)) for _ in range(3)]
    buffer = io.BytesIO()
    pages[0].save(buffer, format="TIFF", save_all=True, append_images=pages[1:])
    frames = load_frames([("scan.tif", buffer.getvalue())], 300).frames
    assert len(frames) == 3
    assert frames[0].dtype == np.uint8 and frames[0].max() == 255


def test_long_videos_are_sampled(tmp_path) -> None:
    path = tmp_path / "v.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (64, 64), True)
    for _ in range(30):
        writer.write(np.zeros((64, 64, 3), np.uint8))
    writer.release()
    stack = load_frames([("v.avi", path.read_bytes())], 10)
    assert (len(stack.frames), stack.step) == (10, 3)


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ([], "No files"),
        ([("a.png", b"not an image")], "not a readable image"),
        ([("a.zip", b"nope")], "damaged"),
        ([("a.mp4", b"nope")], "could not be decoded"),
        ([("a.txt", b"hi")], "No images found"),
        ([("a.png", png(np.zeros((8, 8), np.uint8)))], "smaller than 32"),
        ([("a.png", png(np.zeros((40, 40), np.uint8))), ("b.png", png(np.zeros((50, 50), np.uint8)))], "different sizes"),
    ],
)
def test_bad_uploads_are_explained(files, message) -> None:
    with pytest.raises(InvalidInputError, match=message):
        load_frames(files, 300)
