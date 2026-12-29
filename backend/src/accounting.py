"""Accounting projections of the latest saved revision of each receipt."""

from datetime import datetime
from decimal import Decimal
from io import BytesIO
import re
import unicodedata

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell


def invoice_day(value):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(str(value), fmt).date()
        except ValueError:
            continue
    return None


def store_key(row):
    tax_id = re.sub(r"[\s.-]", "", row["seller_tax_id"] or "")
    if re.fullmatch(r"[0-9]{10}(?:[0-9]{3})?", tax_id):
        return "mst:" + tax_id
    name = unicodedata.normalize("NFC", row["seller_name"] or "").casefold()
    name = " ".join(name.split())
    return "name:" + name if name else "unknown"


def accounting_rows(store, start, end):
    for row in store.accounting_rows():
        day = invoice_day(row["invoice_date"])
        if (start and (not day or day < start)) or (end and (not day or day > end)):
            continue
        row["day"] = day.isoformat() if day else None
        row["currency"] = row["currency"] or "VND"
        row["store_key"] = store_key(row)
        yield row


def summary(rows):
    groups = {key: {} for key in ("by_day", "by_month", "by_store", "by_vat_rate")}
    count = 0
    for row in rows:
        count += 1
        day = row["day"]
        for group, key in (("by_day", day), ("by_month", day[:7] if day else None),
                           ("by_store", row["store_key"]), ("by_vat_rate", row["tax_rate"])):
            identity = (key, row["currency"])
            bucket = groups[group].setdefault(identity, {
                "key": key, "currency": row["currency"], "count": 0, "total_amount": None,
                "vat": None, "missing_total": 0, "missing_vat": 0,
            })
            if group == "by_store" and not bucket.get("seller_name"):
                bucket["seller_name"] = row["seller_name"]
            bucket["count"] += 1
            for field, missing in (("total_amount", "missing_total"), ("vat", "missing_vat")):
                if row[field] is None:
                    bucket[missing] += 1
                else:
                    bucket[field] = (bucket[field] or Decimal(0)) + Decimal(str(row[field]))
    return {"receipt_count": count, **{name: list(items.values()) for name, items in groups.items()}}


def workbook(rows):
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Hóa đơn")
    columns = {
        "id": "ID", "revision": "Phiên bản", "image_name": "Ảnh", "invoice_number": "Số hóa đơn",
        "invoice_date": "Ngày hóa đơn", "seller_name": "Cửa hàng", "seller_tax_id": "MST",
        "store_key": "Nhóm cửa hàng", "currency": "Tiền tệ", "subtotal": "Tiền hàng",
        "pre_tax_amount": "Tiền trước thuế", "tax_rate": "Thuế suất (%)", "vat": "Tiền thuế",
        "discount": "Giảm giá", "total_amount": "Tổng thanh toán", "payment_method": "Thanh toán",
    }
    sheet.freeze_panes = "A2"
    sheet.append(list(columns.values()))
    for row in rows:
        cells = []
        for field in columns:
            value = str(row[field]) if field == "id" else row[field]
            cell = WriteOnlyCell(sheet, value=value)
            if isinstance(value, str):
                cell.data_type = "s"
            cells.append(cell)
        sheet.append(cells)
    output = BytesIO()
    book.save(output)
    return output.getvalue()
