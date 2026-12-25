import pytest
from httpx import AsyncClient

from app.detectors.catalog import DEFINITIONS
from tests.conftest import HEALTHY, png, slices, wait_for_job, zipped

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
