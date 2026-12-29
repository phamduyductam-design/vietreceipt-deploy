import importlib
import os
from io import BytesIO
from uuid import uuid4

import psycopg
from fastapi import UploadFile
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from psycopg import sql
from psycopg.conninfo import make_conninfo
import pytest

from src.receipt_api import configured_store
from src.schema import empty
from src.validation import validate
from src.web_result import response


@pytest.fixture
def history(monkeypatch):
    dsn = os.getenv("TEST_VIETRECEIPT_DATABASE_URL")
    if not dsn:
        pytest.skip("Set TEST_VIETRECEIPT_DATABASE_URL to run the PostgreSQL integration tests")
    schema = "receipt_test_" + uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    monkeypatch.setenv("VIETRECEIPT_DATABASE_URL", make_conninfo(dsn, options=f"-c search_path={schema}"))
    monkeypatch.setenv("OCR_ACCESS_CODE", uuid4().hex)
    monkeypatch.setenv("WEB_ORIGIN", "http://127.0.0.1:8080")
    configured_store.cache_clear()
    import gateway

    def predict(file: UploadFile):
        result = empty()
        result.update(image_name=file.filename, status="success", footer_status="READ")
        result["footer"].update(subtotal=100000, vat=8000, tax_rate=8, total_amount=108000)
        result["validation"] = validate([], result["footer"])
        return response(result)

    headers = {"Authorization": "Bearer " + os.environ["OCR_ACCESS_CODE"], "Origin": "http://127.0.0.1:8080"}
    try:
        with TestClient(importlib.reload(gateway).create_app(predict)) as client:
            yield client, headers
    finally:
        configured_store.cache_clear()
        with psycopg.connect(dsn, autocommit=True) as db:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def test_predict_list_review_export_with_version_history(history):
    client, headers = history
    prediction = client.post("/predict", files={"file": ("demo.jpg", b"demo")}, headers=headers)
    assert prediction.status_code == 200
    response_data = prediction.json()
    assert response_data["receipt"]["footer"]["total_amount"] == 108000
    assert response_data["xlsx"]
    saved = response_data["saved_receipt"]
    path = f'/receipts/{saved["id"]}'
    assert saved["revision"] == 1
    assert client.get("/receipts").status_code == 401
    summary = client.get("/receipts", headers=headers).json()["receipts"]
    assert summary[0]["id"] == saved["id"]
    assert summary[0]["total_amount"] == 108000

    payload = {
        "revision": 1,
        "header": {"seller_name": "Cửa hàng A", "seller_tax_id": "0101234567"},
        "items": [{"index": 1, "quantity": 2, "unit_price": 50000, "amount": 100000}],
        "footer": {"total_amount": 100000, "vat": 0, "tax_rate": 0},
    }
    updated = client.patch(path, json=payload, headers=headers)
    assert updated.status_code == 200, updated.json()
    latest = updated.json()
    assert latest["revision"] == 2
    assert latest["receipt"]["header"]["seller_tax_id"] == "0101234567"
    assert latest["receipt"]["footer"]["tax_amount"] == 0
    assert latest["receipt"]["validation"]["checks"][0]["valid"] is True

    old = client.get(path + "?revision=1", headers=headers).json()
    assert old["receipt"]["footer"]["total_amount"] == 108000
    stale = client.patch(path, json=payload, headers=headers)
    assert stale.status_code == 409
    assert stale.json()["detail"]["current_revision"] == 2
    configured_store.cache_clear()
    assert client.get(path, headers=headers).json()["revision"] == 2
    exported = client.get(path + "/excel", headers=headers)
    xlsx = load_workbook(BytesIO(exported.content), read_only=True)
    assert ("Tổng thanh toán", 100000) in list(xlsx["Thanh toán"].values)


def test_requires_auth_and_valid_edits(history):
    client, headers = history
    saved = client.post("/predict", files={"file": ("image.jpg", b"demo")}, headers=headers).json()["saved_receipt"]
    path = f'/receipts/{saved["id"]}'
    assert client.patch(path, json={"revision": 1, "footer": {"vat": 0}}).status_code == 401
    assert client.patch(path, json={"revision": 1, "footer": {"vat": "oops"}}, headers=headers).status_code == 422
    assert client.patch(path, json={"revision": 1, "errors": []}, headers=headers).status_code == 422
    assert client.get(path + "?revision=3", headers=headers).status_code == 404
    preflight = client.options(path, headers={
        "Origin": headers["Origin"], "Access-Control-Request-Method": "PATCH",
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    assert preflight.status_code == 200


def test_batch_reports_latest_revisions_by_tax_id_date_currency(history):
    client, headers = history
    files = [("files", ("a.jpg", b"a")), ("files", ("b.jpg", b"b"))]
    assert client.post("/predict-batch", files=files).status_code == 401
    assert client.post("/predict-batch", files=files + files, headers=headers).status_code == 422
    batch = client.post("/predict-batch", files=files, headers=headers).json()["results"]
    for i, entry in enumerate(batch):
        assert entry["status"] == 200
        path = "/receipts/" + entry["result"]["saved_receipt"]["id"]
        edit = {"revision": 1, "header": {"seller_name": ["=Old", "=New"][i],
                "seller_tax_id": ["0101234567-001", "0101234567001"][i],
                "date": ["02/01/2026", "2026-01-03"][i]}}
        assert client.patch(path, json=edit, headers=headers).status_code == 200
    endpoint = "/receipts/summary"
    assert client.get(endpoint).status_code == 401
    assert client.get(endpoint + "?start=2026-02-01&end=2026-01-01", headers=headers).status_code == 422
    data = client.get(endpoint, headers=headers).json()
    assert data["receipt_count"] == 2
    assert len(data["by_day"]) == 2
    monthly = data["by_month"][0]
    assert monthly["key"] == "2026-01" and monthly["total_amount"] == 216000
    assert data["by_store"][0]["key"] == "mst:0101234567001" and len(data["by_store"]) == 1
    assert data["by_vat_rate"][0]["vat"] == 16000
    assert client.get(endpoint + "?end=2026-01-02", headers=headers).json()["receipt_count"] == 1
    res = client.get("/receipts/export.xlsx", headers=headers)
    sheet = load_workbook(BytesIO(res.content), read_only=True).active
    rows = list(sheet.rows)
    assert len(rows) == 3 and all(row[5].data_type == "s" for row in rows[1:])
    assert {row[2].value for row in rows[1:]} == {"a.jpg", "b.jpg"}


def test_accounting_keeps_unknowns_and_currencies_apart():
    from src.accounting import invoice_day, store_key, summary
    assert store_key({"seller_name": " Tạp   Hóa A ", "seller_tax_id": "?"}) == "name:tạp hóa a"
    assert invoice_day("31/02/2026") is None
    rows = [dict(day=None, seller_name=None, store_key="unknown", tax_rate=None,
                 currency=currency, total_amount=amount, vat=vat)
            for currency, amount, vat in (("USD", 2.5, None), ("VND", None, 0))]
    usd, vnd = summary(rows)["by_store"]
    assert usd["total_amount"] == 2.5 and usd["vat"] is None and usd["missing_vat"] == 1
    assert vnd["total_amount"] is None and vnd["missing_total"] == 1 and vnd["vat"] == 0


def test_payable_warns_when_neither_vat_scenario_matches():
    result = validate([], {"subtotal": 100000, "vat": 8000, "total_amount": 109000})
    payable = next(check for check in result["checks"] if check["name"] == "Tổng thanh toán")
    assert payable["valid"] is False and payable["difference"] == -1000
