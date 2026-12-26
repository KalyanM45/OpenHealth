import io
import json

import numpy as np
import pytest
from httpx import AsyncClient
from PIL import Image

from app.detectors.catalog import DEFINITIONS
from app.models.registry import LoadedModel
from app.vision.tracking import Detection
from tests.conftest import HEALTHY, png, slices, wait_for_job, with_corner, zipped

API = "/api/v1"


async def check_values(client: AsyncClient, **changes: float) -> dict:
    response = await client.post(f"{API}/analyses/tabular", json={"disease_id": "heart-disease", "values": HEALTHY | changes})
    assert response.status_code == 202, response.text
    return await wait_for_job(client, response.json()["job"]["id"])


async def test_health_and_catalog(client: AsyncClient) -> None:
    health = (await client.get(f"{API}/health")).json()
    assert health["status"] == "ok"
    assert health["models"]["heart-disease"] == "heart-v1" and health["models"]["diabetes"] is None
    catalog = (await client.get(f"{API}/catalog")).json()
    assert len(catalog["ready"]) == len(DEFINITIONS)
    assert (await client.get(f"{API}/diseases/nope")).status_code == 404


async def test_values_end_to_end(client: AsyncClient) -> None:
    job = await check_values(client, age=75)
    prediction = job["result"]["prediction"]
    assert not prediction["label"]["is_normal"]
    assert prediction["model_version"] == "heart-v1"
    assert job["result"]["insights"]["insight"]["next_steps"]


async def test_invalid_values_are_rejected_by_field(client: AsyncClient) -> None:
    response = await client.post(f"{API}/analyses/tabular", json={"disease_id": "heart-disease", "values": HEALTHY | {"sex": 9}})
    assert response.status_code == 422
    assert response.json()["error"]["details"]["errors"][0]["field"] == "sex"
    assert (await client.get(f"{API}/analyses")).json() == []


@pytest.mark.parametrize("as_zip", [True, False])
async def test_scan_end_to_end(client: AsyncClient, as_zip: bool) -> None:
    images = {f"{i}.png": png(s) for i, s in enumerate(slices())}
    upload = {"scan.zip": zipped(images)} if as_zip else images
    files = [("files", item) for item in upload.items()]
    response = await client.post(f"{API}/analyses/stack", data={"disease_id": "brain-tumor"}, files=files)
    assert response.status_code == 202, response.text
    job = await wait_for_job(client, response.json()["job"]["id"])
    [found] = job["result"]["prediction"]["tracks"]
    assert (found["first"], found["last"]) == (4, 8)
    frame = await client.get(f"{API}/analyses/{job['id']}/frames/4")
    assert frame.headers["content-type"] == "image/jpeg"
    assert (await client.get(f"{API}/analyses/{job['id']}/frames/99")).status_code == 404


async def test_sample_scan(client: AsyncClient) -> None:
    body = {"disease_id": "brain-tumor", "sample": "patient-1"}
    created = (await client.post(f"{API}/analyses/sample", json=body)).json()
    assert (await wait_for_job(client, created["job"]["id"]))["status"] == "succeeded"
    assert (await client.post(f"{API}/analyses/sample", json=body | {"sample": "../../x"})).status_code == 422


async def test_sample_preview_shows_square_frames_side_by_side(client: AsyncClient) -> None:
    preview = await client.get(f"{API}/diseases/brain-tumor/samples/patient-1")
    assert preview.headers["content-type"] == "image/jpeg"
    with Image.open(io.BytesIO(preview.content)) as sheet:
        assert sheet.height == 320
        assert sheet.width % 320 == 0 and sheet.width > 320
    assert (await client.get(f"{API}/diseases/brain-tumor/samples/nothing")).status_code == 404


async def test_upload_limit_and_wrong_input_type(client: AsyncClient) -> None:
    big = [("files", ("a.png", b"0" * (1024 * 1024 + 1)))]
    assert (await client.post(f"{API}/analyses/stack", data={"disease_id": "brain-tumor"}, files=big)).status_code == 413
    scan = [("files", ("a.png", png(slices()[0])))]
    assert (await client.post(f"{API}/analyses/stack", data={"disease_id": "heart-disease"}, files=scan)).status_code == 422


async def test_a_condition_without_a_model_fails_clearly(client: AsyncClient) -> None:
    spec = next(d for d in DEFINITIONS if d.id == "diabetes")
    values = {f.name: f.default for f in spec.features}
    response = await client.post(f"{API}/analyses/tabular", json={"disease_id": "diabetes", "values": values})
    job = response.json().get("job")
    message = (await wait_for_job(client, job["id"]))["error"]["message"] if job else response.json()["error"]["message"]
    assert "quality gates" in message


async def test_feedback_reaches_monitoring_and_delete_removes_it(client: AsyncClient) -> None:
    right = await check_values(client, age=75)
    wrong = await check_values(client, age=25)
    for job in (right, wrong):
        response = await client.post(f"{API}/analyses/{job['id']}/feedback", json={"diagnosis": "present"})
        assert response.json()["feedback"] == "present"
    health = next(m for m in (await client.get(f"{API}/monitoring")).json() if m["disease_id"] == "heart-disease")
    assert (health["analyses"], health["confirmed"], health["agreed"], health["flag_rate"]) == (2, 2, 1, 0.5)
    assert health["drift"] == [] and health["needed_for_drift"] == 98

    assert (await client.delete(f"{API}/analyses/{wrong['id']}")).status_code == 204
    assert (await client.get(f"{API}/analyses/{wrong['id']}")).status_code == 404
    health = next(m for m in (await client.get(f"{API}/monitoring")).json() if m["disease_id"] == "heart-disease")
    assert health["analyses"] == 1


async def test_drift_is_reported_once_there_is_enough_data(client: AsyncClient, monkeypatch) -> None:
    monkeypatch.setattr("app.monitoring.service.MIN_SAMPLE", 5)
    for _ in range(5):
        await check_values(client, age=79)
    health = next(m for m in (await client.get(f"{API}/monitoring")).json() if m["disease_id"] == "heart-disease")
    assert next(d for d in health["drift"] if d["label"] == "Age")["status"] == "shifted"


async def test_full_queue_leaves_no_job_behind(client: AsyncClient, monkeypatch) -> None:
    from app.core.exceptions import QueueFullError

    def full(task) -> None:
        raise QueueFullError("busy")

    monkeypatch.setattr(client.container.queue, "submit", full)
    response = await client.post(f"{API}/analyses/tabular", json={"disease_id": "heart-disease", "values": HEALTHY})
    assert response.status_code == 503
    assert (await client.get(f"{API}/analyses")).json() == []


async def test_metrics(client: AsyncClient) -> None:
    await check_values(client)
    text = (await client.get("/metrics")).text
    assert 'disease="heart-disease"' in text


# ------------------------------------------------------------------- photos and footage


class ColourModel:
    """Stands in for a detector that sees colour and tells two kinds of finding apart."""

    def __init__(self, serious: float) -> None:
        self.serious = serious
        self.shapes: list[tuple[int, ...]] = []

    def detect(self, frame: int, image: np.ndarray, min_score: float) -> list[Detection]:
        self.shapes.append(image.shape)
        return [Detection(frame, (0.2, 0.2, 0.5, 0.5), 0.8, (0.8 * (1 - self.serious), 0.8 * self.serious))]


def _install(client, disease_id: str, model: ColourModel, **extra) -> None:
    models = client.container.models
    manifest = {"version": "v1", "threshold": 0.4, "keep_threshold": 0.2, "reference": {}, **extra}
    folder = models.root / disease_id
    folder.mkdir()
    (folder / "champion.json").write_text(json.dumps({"version": "v1", "previous": None}))
    models._loaded[disease_id] = LoadedModel(disease_id, "v1", manifest, model)


@pytest.mark.parametrize(("serious", "key"), [(0.9, "malignant"), (0.1, "benign")])
async def test_a_lump_is_marked_and_named_by_what_it_resembles(client, serious, key):
    _install(client, "breast-lump", ColourModel(serious), serious_from=0.5)
    files = [("files", ("scan.png", png(with_corner(np.full((64, 80), 90, np.uint8)))))]
    created = await client.post("/api/v1/analyses/stack", data={"disease_id": "breast-lump"}, files=files)
    job = await wait_for_job(client, created.json()["job"]["id"])
    prediction = job["result"]["prediction"]
    assert prediction["label"]["key"] == key
    assert prediction["tracks"][0]["kind"] == prediction["label"]["name"]
    assert "doctor" in " ".join(job["result"]["insights"]["insight"]["next_steps"])


async def test_an_image_condition_takes_one_image(client):
    _install(client, "breast-lump", ColourModel(0.1), serious_from=0.5)
    files = [("files", (f"{i}.png", png(np.full((64, 64), 90, np.uint8)))) for i in range(2)]
    created = await client.post("/api/v1/analyses/stack", data={"disease_id": "breast-lump"}, files=files)
    assert created.status_code == 422


async def test_footage_keeps_its_colour_for_the_model_and_the_viewer(client):
    model = ColourModel(0.5)
    _install(client, "bowel-polyp", model, min_track=3)
    red = np.zeros((64, 64, 3), np.uint8)
    red[..., 0] = 220
    files = [("files", (f"{i}.png", png(with_corner(red)))) for i in range(4)]
    created = await client.post("/api/v1/analyses/stack", data={"disease_id": "bowel-polyp"}, files=files)
    job = await wait_for_job(client, created.json()["job"]["id"])
    assert model.shapes[0] == (64, 64, 3)
    assert len(job["result"]["prediction"]["tracks"]) == 1
    frame = await client.get(f"/api/v1/analyses/{job['id']}/frames/0")
    r, g, b = Image.open(io.BytesIO(frame.content)).getpixel((32, 32))
    assert r > 180 and g < 60 and b < 60


class StubSorter:
    """Three kinds. The top left corner speaks for whichever the test asks for."""

    def __init__(self, kind: int) -> None:
        self.kind = kind

    def maps(self, image):
        assert image.ndim == 2  # X-rays are read without colour
        maps = np.zeros((3, 7, 7), np.float32)
        maps[self.kind, 0, 0] = 200
        return maps


SORTS = {
    "kinds": [
        {"key": "normal", "name": "Clear lungs", "flagged": False},
        {"key": "virus", "name": "Viral pneumonia", "flagged": True},
        {"key": "bacteria", "name": "Bacterial pneumonia", "flagged": True},
    ],
    "calibration": {"scale": 1.0, "shift": [0.0, 0.0, 0.0]},
}


@pytest.mark.parametrize(("kind", "label"), [(0, "normal"), (1, "virus"), (2, "bacteria")])
async def test_a_sorted_picture_says_what_it_resembles_and_why(client: AsyncClient, kind: int, label: str) -> None:
    _install(client, "pneumonia", StubSorter(kind), **SORTS)
    files = [("files", ("xray.png", png(slices()[0])))]
    created = await client.post(f"{API}/analyses/stack", data={"disease_id": "pneumonia"}, files=files)
    prediction = (await wait_for_job(client, created.json()["job"]["id"]))["result"]["prediction"]
    assert prediction["label"]["key"] == label and prediction["label"]["is_normal"] == (kind == 0)
    assert prediction["kinds"][0]["name"] == SORTS["kinds"][kind]["name"] and prediction["kinds"][0]["share"] > 0.9
    assert sum(k["share"] for k in prediction["kinds"]) == pytest.approx(1, abs=0.001)
    assert prediction["heat"][0][0] == 1 and sum(map(sum, prediction["heat"])) == 1
    assert prediction["tracks"] == []
