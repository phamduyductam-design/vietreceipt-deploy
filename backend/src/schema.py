import re
import unicodedata


def empty():
    return dict(
        header=dict.fromkeys(
            "seller_name seller_address seller_tax_id phone receipt_id date time cashier_name".split()
        ),
        items=[],
        footer=dict.fromkeys(
            "total_quantity subtotal pre_tax_amount discount vat tax_rate service_charge total_amount customer_paid change payment_method".split()
        ),
        footer_status="UNAVAILABLE",
        confidence=dict.fromkeys(("header", "table", "footer")),
        errors=[],
        warnings=[],
        timings_ms={},
        debug={},
        regions=[],
    )


def header(pred):
    fields = pred["fields"]
    out = {
        k: v.get("normalized_value") if v["value_status"] == "PRESENT" else None
        for k, v in fields.items()
    }
    date = fields.get("invoice_date", {})
    out.update(
        phone=out.get("contact_phone"),
        receipt_id=out.get("invoice_number"),
        date=date.get("date_value") or out.get("invoice_date"),
        time=date.get("time_value"),
    )
    return out


def number(value):
    if value is None:
        return None
    s = unicodedata.normalize("NFC", str(value)).strip().replace("\xa0", " ")
    s = re.sub(r"(?i)\s*(?:VNĐ|VND|đ|₫|d)$", "", s).strip()
    match = re.fullmatch(r"([+-]?(?:\d{1,3}([., ])\d{3}(?:\2\d{3})*|\d+))(?:([.,])(\d{1,2}))?", s)
    if not match or match[2] and match[2] == match[3]:
        return None
    digits = re.sub(r"[., ]", "", match[1])
    return float(digits + "." + match[4]) if match[4] else int(digits)
