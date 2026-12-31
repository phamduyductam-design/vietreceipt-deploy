"""Exercise the same gateway as the deployed app, without the model or cloud."""

import importlib
import secrets

import pytest
from fastapi import UploadFile
from fastapi.testclient import TestClient


@pytest.fixture
def setup(monkeypatch):
    origin = "https://vietreceipt-deploy.vercel.app"
    token = secrets.token_urlsafe(24)
    monkeypatch.setenv("WEB_ORIGIN", origin)
    monkeypatch.setenv("OCR_ACCESS_CODE", token)
    import gateway

    async def predict(file: UploadFile):
        return {"length": len(await file.read())}

    client = TestClient(importlib.reload(gateway).create_app(predict))
    return client, origin, {"Origin": origin, "Authorization": "Bearer " + token}


def test_public_endpoints(setup):
    client, origin, headers = setup
    assert client.get("/health").json() == {"ready": True}
    for path in ("/docs", "/openapi.json"):
        assert client.get(path).status_code == 404
    result = client.post(
        "/predict", files={"file": ("demo.jpg", b"data")}, headers=headers
    )
    assert result.json() == {"length": 4}
    assert result.headers["access-control-allow-origin"] == origin
    assert result.headers["cache-control"] == "no-store"


def test_health_revision(setup, monkeypatch):
    client, _, _ = setup
    monkeypatch.setenv("VIETRECEIPT_REVISION", "a" * 40)
    assert client.get("/health").json() == {"ready": True, "revision": "a" * 40}
    monkeypatch.setenv("VIETRECEIPT_REVISION", "not-a-commit")
    assert client.get("/health").json() == {"ready": True}


def test_access(setup):
    client, origin, headers = setup
    for token in ("", "Bearer wrong"):
        resp = client.post(
            "/predict", headers={"Origin": origin, "Authorization": token}
        )
        assert resp.status_code == 401
        assert resp.headers["access-control-allow-origin"] == origin
    for length in ("-1", "102400000", "x"):
        resp = client.post("/predict", headers={**headers, "content-length": length})
        assert resp.status_code == 413


def test_cors(setup):
    client, origin, _ = setup
    for site, expected in ((origin, 200), (origin + ".example.org", 400)):
        resp = client.options(
            "/predict",
            headers={
                "Origin": site,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        assert resp.status_code == expected


def test_batch_returns_error_per_image(monkeypatch):
    from fastapi import HTTPException
    monkeypatch.setenv("WEB_ORIGIN", "http://localhost:8080")
    token = secrets.token_urlsafe(24)
    monkeypatch.setenv("OCR_ACCESS_CODE", token)
    import gateway

    async def predict(file: UploadFile):
        if file.filename == "bad.jpg":
            raise HTTPException(422, "Invalid image")
        return {"length": len(await file.read())}

    client = TestClient(importlib.reload(gateway).create_app(predict))
    res = client.post("/predict-batch", files=[("files", ("bad.jpg", b"!")), ("files", ("ok.jpg", b"ok"))],
                      headers={"Authorization": "Bearer " + token})
    assert res.json()["results"] == [{"filename": "bad.jpg", "status": 422},
                                     {"filename": "ok.jpg", "status": 200, "result": {"length": 2}}]
