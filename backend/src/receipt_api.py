"""History and review endpoints for the shared receipt workspace."""

from contextlib import contextmanager
from copy import deepcopy
from datetime import date
from functools import lru_cache
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .accounting import accounting_rows, summary, workbook
from .config import CFG
from .export import excel
from .footer import ALIASES
from .receipt_store import ReceiptStore, StaleRevision
from .validation import validate

Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=512)]
Money = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e15, le=1e15)]


class EditModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HeaderEdit(EditModel):
    seller_name: Text | None = None
    seller_address: Text | None = None
    seller_tax_id: Text | None = None
    buyer_name: Text | None = None
    buyer_tax_id: Text | None = None
    invoice_number: Text | None = None
    invoice_symbol: Text | None = None
    invoice_template_number: Text | None = None
    date: Text | None = None
    time: Text | None = None
    phone: Text | None = None
    contact_email: Text | None = None
    cashier_name: Text | None = None


class ItemEdit(EditModel):
    index: Annotated[int, Field(ge=1, le=10000)] | None = None
    product_name: Text | None = None
    product_code: Text | None = None
    unit: Text | None = None
    quantity: Money | None = None
    unit_price: Money | None = None
    discount: Money | None = None
    amount: Money | None = None


class FooterEdit(EditModel):
    subtotal: Money | None = None
    pre_tax_amount: Money | None = None
    vat: Money | None = None
    tax_rate: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=100)] | None = None
    total_amount: Money | None = None
    discount: Money | None = None
    service_charge: Money | None = None
    customer_paid: Money | None = None
    change: Money | None = None
    total_quantity: Annotated[int, Field(ge=0, le=1000000)] | None = None
    payment_method: Text | None = None


class ReceiptEdit(EditModel):
    revision: Annotated[int, Field(ge=1)]
    header: HeaderEdit | None = None
    items: Annotated[list[ItemEdit], Field(max_length=500)] | None = None
    footer: FooterEdit | None = None

    @model_validator(mode="after")
    def require_change(self):
        if self.items is None and not any(
            section and section.model_fields_set for section in (self.header, self.footer)
        ):
            raise ValueError("Provide header, items or footer")
        return self


def apply_edit(original, edit):
    updated = deepcopy(original)
    if edit.header is not None:
        changes = edit.header.model_dump(exclude_unset=True)
        updated["header"].update(changes)
        for key, alias in (("invoice_number", "receipt_id"), ("phone", "contact_phone"), ("date", "invoice_date")):
            if key in changes:
                updated["header"][alias] = changes[key]
    if edit.items is not None:
        updated["items"] = [item.model_dump() for item in edit.items]
    if edit.footer is not None:
        changes = edit.footer.model_dump(exclude_unset=True)
        updated["footer"].update(changes)
        status = updated.setdefault("footer_field_status", {})
        for key in changes:
            status[ALIASES.get(key, key)] = "USER_EDITED"
        for alias, key in ALIASES.items():
            if alias in changes:
                updated["footer"][key] = changes[alias]
    updated["validation"] = validate(updated["items"], updated["footer"], CFG["vat_included"])
    updated["review_status"] = "edited"
    return updated


@lru_cache(maxsize=1)
def configured_store():
    store = ReceiptStore.configured()
    if store:
        store.initialize()
    return store


@contextmanager
def storage():
    try:
        yield
    except psycopg.Error:
        raise HTTPException(503, "Receipt database unavailable") from None


def save_prediction(payload):
    with storage():
        store = configured_store()
        if store is not None:
            return {**payload, "saved_receipt": store.insert(payload["receipt"])}
    return payload


def mount_history(app):
    def required_store():
        store = configured_store()
        if store is None:
            raise HTTPException(503, "Receipt database is not configured")
        return store

    def require_receipt(row):
        if row is None:
            raise HTTPException(404, "Receipt not found")
        return row

    @app.get("/receipts")
    def list_receipts(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        with storage():
            rows = required_store().list(limit, offset)
        return {"receipts": rows, "limit": limit, "offset": offset}

    def report_rows(start, end):
        if start and end and start > end:
            raise HTTPException(422, "start must be on or before end")
        return accounting_rows(required_store(), start, end)

    @app.get("/receipts/summary")
    def spending(start: date | None = None, end: date | None = None):
        with storage():
            return summary(report_rows(start, end))

    @app.get("/receipts/export.xlsx")
    def export_history(start: date | None = None, end: date | None = None):
        with storage():
            data = workbook(report_rows(start, end))
        return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": 'attachment; filename="vietreceipt.xlsx"'})

    @app.get("/receipts/{receipt_id}")
    def get_receipt(receipt_id: UUID, revision: int | None = Query(None, ge=1)):
        with storage():
            return require_receipt(required_store().get(receipt_id, revision))

    @app.patch("/receipts/{receipt_id}")
    def review(receipt_id: UUID, edit: ReceiptEdit):
        with storage():
            try:
                row = required_store().update(receipt_id, edit.revision, lambda result: apply_edit(result, edit))
            except StaleRevision as exc:
                raise HTTPException(409, {"current_revision": exc.revision}) from None
        return require_receipt(row)

    @app.get("/receipts/{receipt_id}/excel")
    def download(receipt_id: UUID, revision: int | None = Query(None, ge=1)):
        with storage():
            row = require_receipt(required_store().get(receipt_id, revision))
        return Response(
            excel(row["receipt"]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{receipt_id}.xlsx"'},
        )
