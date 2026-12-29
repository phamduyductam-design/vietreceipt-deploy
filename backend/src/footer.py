import json
import re
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

ALIASES = dict(
    total_quantity="item_count",
    vat="tax_amount",
    service_charge="surcharge",
    customer_paid="cash_paid",
)

EXPLICIT_FIELDS = tuple(
    (field, re.compile(pattern))
    for field, pattern in (
        ("pre_tax_amount",
         r"^(?:(?:(?:tong )?(?:so )?tien|tong) (?:truoc thue|chua (?:bao gom )?thue)|"
         r"gia tri (?:truoc thue|chua thue|tinh thue)|total before tax)\b"),
        ("subtotal", r"^(?:tong (?:cong )?tien hang|cong tien hang|tam tinh|sub\s*total)\b"),
        ("total_amount",
         r"^(?:(?:tong|(?:so )?ti(?:e)?n)(?: (?:(?:co?ng|so)(?: ti(?:e)?n)?|ti(?:e)?n))? (?:can |phai )?thanh (?:toan|ton)|"
         r"(?:can|phai) thanh toan|tong (?:sau thue|phai tra)|amount due|grand total)\b"
         r"|^(?:total(?: amount|\s*\(\s*vnd\s*\))?|payment)\s*(?::\s*)?(?=\d)"),
        ("discount",
         r"^(?:tong (?:tien )?(?:chiet khau|giam gia)|so tien giam gia|giam gia|chiet khau)\b"),
        ("tax_rate", r"^(?:thue suat|vat rate|tax rate)\b"),
        ("tax_amount",
         r"^(?:(?:tong )?(?:so )?tien (?:thue|vat)|tong thue|thue (?:gtgt|vat|gia tri gia t[ai]?ng)|"
         r"vat amount|vat(?=\s*[:%\d]))\b"),
    )
)
METHOD_PREFIX = re.compile(
    r"^(?:(?:(?:hinh thuc|phuong thuc|hinh thai) (?:thanh toan|tt)|"
    r"(?:httt|pttt)|payment method|paid by)\b\s*[:=-]?\s*|"
    r"thanh toan (?:bang|qua)\b\s*[:=-]?\s*|thanh toan\s*:\s*)"
)
SHORT_METHODS = {
    "ck": "BANK_TRANSFER",
    "tm": "CASH",
    "pos": "CARD",
    "qr": "QR",
    "vietqr": "QR",
}


def adjacent_payment_rows(native, *, reader_rows=()):
    """Recover explicit summary lines immediately above a Paddle payment box."""
    from bundles.footer_classifier.classifier_v2 import normalize
    from footer_kie import amount_vnd

    if not native or not native.get("box"):
        return []
    rows = native.get("page_rows", [])
    if not rows:
        return []
    method = native.get("method")
    if method == "bottom-quarter fallback":
        reader_totals = {
            value for row in reader_rows
            if not row["boundary_review_required"] and EXPLICIT_TOTAL.search(normalize(row["text"]))
            for value in amount_vnd(row["text"])
        }
        paddle_totals = {
            value for row in rows if EXPLICIT_TOTAL.search(normalize(row["text"]))
            for value in amount_vnd(row["text"])
        }
        if len(reader_totals) != 1 or reader_totals != paddle_totals:
            return []
    elif method not in ("summary cue", "payment cue"):
        return []
    top = native["box"][1]
    height = median(max(1, row["bbox"][3] - row["bbox"][1]) for row in rows)
    recovered = []
    for i, row in enumerate(rows):
        x, y, right, bottom = row["bbox"]
        if not top - 3 * height <= (y + bottom) / 2 < top:
            continue
        if right <= native["box"][0] or x >= native["box"][2]:
            continue
        text = normalize(row["text"])
        if not re.search(r"\d", text):
            continue
        if any(cue.search(text) for field, cue in EXPLICIT_FIELDS
               if method != "bottom-quarter fallback" or field == "subtotal"):
            recovered.append(dict(
                **row, line_id=f"paddle-before-payment-{i}", boundary_review_required=False,
                ocr_source="paddle-payment-neighbor",
            ))
    return recovered


def crop_plan(layout, size, *, learned=False):
    """Choose a bottom crop with independent Reader evidence for the total."""
    from bundles.footer_classifier.classifier_v2 import normalize
    from footer_kie import amount_vnd, field_values

    rows = layout["rows"]
    footer_rows = [row for row in rows if row["label"] == "footer"]
    if not footer_rows or not any(row["label"] == "table" for row in rows):
        return None
    amounts = set()
    cash = set()
    change = set()
    suggested = set()
    for row in footer_rows:
        text = normalize(row["text"])
        if EXPLICIT_TOTAL.search(text):
            amounts.update(amount_vnd(row["text"]))
        elif learned and total_anchor_candidate(text):
            suggested.update(amount_vnd(row["text"]))
        if re.match(r"^(?:tien mat|tien khach dua|khach dua|cash(?: paid| tendered)?)\b", text):
            cash.update(field_values("cash_paid", row["text"]))
        if re.match(r"^(?:tien thoi(?: lai)?|tra lai khach|tien thua|change)\b", text):
            change.update(field_values("change", row["text"]))
    paid_check = None
    if len(cash) == len(change) == 1:
        paid, returned = next(iter(cash)), next(iter(change))
        if 0 <= returned < paid:
            paid_check = paid - returned
    if not amounts and paid_check is not None:
        amounts.add(paid_check)
    if learned and not amounts:
        amounts.update(suggested)
    if len(amounts) != 1:
        return None
    expected = next(iter(amounts))
    if paid_check is not None and paid_check != expected:
        return None
    width, height = size
    top = min(r["bbox"][1] for r in footer_rows)
    heights = [max(1, r["bbox"][3] - r["bbox"][1]) for r in footer_rows]
    start = max(0, int(top - 4 * median(heights)))
    if start < height * 0.45 or height - start < 32:
        return None
    return [0, start, width, height], expected, paid_check is not None


EXPLICIT_TOTAL = dict(EXPLICIT_FIELDS)["total_amount"]


def total_anchor_candidate(text):
    from .total_anchor import is_candidate

    # An OCR error in the first word can leave the remaining explicit cue intact.
    # Never take a paid-by-customer or previously paid line as the payable total.
    if re.match(r"^(?:da|khach|nhan|tra|con)\b", text):
        return False
    return bool(re.match(r"^[a-z]{3,7} tien thanh toan\s*[:\d]", text)) or is_candidate(text)


def has_vat_cue(lines):
    from bundles.footer_classifier.classifier_v2 import normalize

    return any(re.search(r"\b(?:vat|gtgt|thue)\b", normalize(line["text"])) for line in lines)


def crop_agrees(native, expected, has_paid_check=False, *, allow_payment_cue=False):
    from bundles.footer_classifier.classifier_v2 import normalize
    from footer_kie import amount_vnd

    if not native:
        return False
    if allow_payment_cue and native.get("method") == "payment cue":
        if not has_paid_check:
            return False
        rows = [
            row for row in adjacent_payment_rows(native)
            if EXPLICIT_TOTAL.search(normalize(row["text"]))
        ]
        amounts = set().union(*(amount_vnd(row["text"]) for row in rows))
        return amounts == {expected}
    if native.get("method") != "summary cue":
        return False
    amounts = set()
    generic = set()
    for row in native.get("page_rows", ()):
        text = normalize(row["text"])
        if EXPLICIT_TOTAL.search(text):
            amounts.update(amount_vnd(row["text"]))
        elif has_paid_check and re.fullmatch(r"tong cong\s*:?\s*\d[\d., ]+\s*(?:d|₫|vnd)?", text):
            generic.update(amount_vnd(row["text"]))
    if has_paid_check and not amounts:
        amounts = generic
    return amounts == {expected}


def synchronize_aliases(values):
    for alias, key in ALIASES.items():
        values[alias] = values[key]


def label_predictions(lines, predictions):
    """Give explicit accounting terms priority while keeping original OCR text."""
    from bundles.footer_classifier.classifier_v2 import normalize
    from footer_kie import field_values

    tagged = []
    methods = {}
    for line, prediction in zip(lines, predictions, strict=True):
        text = normalize(line["text"])
        label = next((field for field, cue in EXPLICIT_FIELDS if cue.search(text)), None)
        if label in ("tax_amount", "tax_rate"):
            if "%" in text and field_values("tax_amount", line["text"]):
                label = "tax_amount"
            elif "%" in text:
                label = "tax_rate"
        method = METHOD_PREFIX.match(text)
        if method:
            value = text[method.end():].strip(" .:-")
            # An amount after “Thanh toán:” may be the payable total.
            if not value or any(c.isalpha() for c in value):
                choices = field_values("payment_method", value)
                short = SHORT_METHODS.get(value)
                if short:
                    choices.add(short)
                if choices:
                    label = "payment_method"
                    if not line["boundary_review_required"]:
                        methods[line["line_id"]] = choices
        tagged.append(
            {**prediction, "label": label, "decision": "cue", "score": None}
            if label else prediction
        )
    return tagged, methods


def read_lines(layout, lines, name, digest):
    from footer_kie import read_footer_lines

    blocks = [
        dict(block_id=l["ocr_id"], confidence=l["confidence"], polygon=l["polygon"], text=l["text"])
        for l in lines
    ]
    links = [
        dict(block_id=bid, status="ASSIGNED", matches=[dict(label=r["label"])])
        for r in layout["rows"]
        for bid in r["ocr_ids"]
    ]
    data = {
        "pp-prediction": dict(
            rows=layout["rows"],
            input_sha256=digest,
            input_file=name,
            evidence_coordinate_system="page_pixels_xyxy",
        ),
        "reader-document": dict(ocr_run_id=digest, pages=[dict(evidence=dict(blocks=blocks))]),
        "pp-region-links": dict(ocr_run_id=digest, source_sha256=digest, blocks=links),
    }
    with TemporaryDirectory() as folder:
        for key, value in data.items():
            (Path(folder) / (key + ".json")).write_text(json.dumps(value), encoding="utf8")
        return read_footer_lines(Path(folder))


def classify(model, lines):
    from footer_kie import extract_fields, field_values, fold
    from footer_amount import read_payable

    predictions = model.predict_lines(lines)
    raw, method_choices = label_predictions(lines, predictions)
    # The additional web field has its own evidence. KIE v2 still uses its
    # shipped 19-label vocabulary for the remaining fields.
    pretax = [line for line, pred in zip(lines, raw, strict=True) if pred["label"] == "pre_tax_amount"]
    core = [{**p, "label": "unknown"} if p["label"] == "pre_tax_amount" else p for p in raw]
    fields = extract_fields(lines, core)
    pretax_values = set()
    unsupported = fields["subtotal"].get("reason") == "UNSUPPORTED_CURRENCY"
    if not unsupported:
        for line in pretax:
            if not line["boundary_review_required"]:
                pretax_values.update(field_values("subtotal", line["text"]))
    fields["pre_tax_amount"] = dict(
        status="PRESENT" if len(pretax_values) == 1 else "AMBIGUOUS" if pretax_values else "UNKNOWN",
        amount_vnd=next(iter(pretax_values)) if len(pretax_values) == 1 else None,
        source_lines=pretax,
    )
    if unsupported:
        fields["pre_tax_amount"]["reason"] = "UNSUPPORTED_CURRENCY"
    if method_choices:
        method = fields["payment_method"]
        values = set().union(*method_choices.values())
        for row in method["source_lines"]:
            if row["boundary_review_required"] or row["line_id"] in method_choices:
                continue
            values.update(field_values("payment_method", row["text"]))
        method.update(
            status="PRESENT" if len(values) == 1 else "AMBIGUOUS",
            value=next(iter(values)) if len(values) == 1 else None,
        )
    payment = read_payable("\n".join(x["text"] for x in lines if not x["boundary_review_required"]))
    result = {k: v.get("amount_vnd", v.get("value")) for k, v in fields.items()}
    notes = []
    # Preserve first-pass decisions. Retry only a quantity cue immediately qualified by payment.
    retry = []
    for x, p in zip(lines, raw):
        text = x["text"]
        if p["label"] == "item_count" and re.match(
            r"^tong\s+so\s+(?:tien\s+)?thanh\s+toan\b", fold(text)
        ):
            retry.append({**x, "text": re.sub(r"^(\S+)\s+\S+\s+", r"\1 ", text)})
        elif p["label"] == "unknown" and re.fullmatch(
            r"tong\s*:?[ ]*\d[\d.,]*(?:d|₫|vnd)?", fold(text)
        ):
            retry.append({**x, "text": re.sub(r"^(\S+?)(?=[: ])", r"\1 tiền", text)})
    recovered = None
    if retry:
        second = model.predict_lines(retry)
        recovered = dict(lines=retry, predictions=second, fields=extract_fields(retry, second))
    total = fields["total_amount"]
    supported = not any(x.get("reason") == "UNSUPPORTED_CURRENCY" for x in fields.values())
    if supported and total["status"] == "UNKNOWN" and payment["status"] != "AMBIGUOUS":
        values = {payment["amount_vnd"]}
        if recovered:
            values.add(recovered["fields"]["total_amount"]["amount_vnd"])
        values.discard(None)
        if len(values) == 1:
            result["total_amount"] = values.pop()
            notes.append("Tổng thanh toán từ lượt đọc bổ sung. Xem debug.footer.")
    if supported:
        from .schema import number

        # VND with two printed decimal places is outside the original integer parser.
        for key in (
            "cash_paid", "change", "subtotal", "pre_tax_amount", "total_amount",
            "surcharge", "discount", "tax_amount",
        ):
            if fields[key]["status"] != "UNKNOWN" or result[key] is not None:
                continue
            if key == "total_amount" and payment["status"] == "AMBIGUOUS":
                continue
            candidates = set()
            for x in fields[key]["source_lines"]:
                if x["boundary_review_required"]:
                    continue
                m = re.fullmatch(
                    r"[^0-9%]+?([+-]?\d+(?:[.,]\d{3})*[.,]\d{2})\s*(?:đ|₫|d|vnd)?", x["text"], re.I
                )
                if m and number(m[1]) is not None:
                    candidates.add(number(m[1]))
            if len(candidates) == 1:
                result[key] = candidates.pop()
                notes.append(f"{key} đọc từ số thập phân trên dòng do Footer KIE chọn.")
    if payment["amount_vnd"] is not None and result["total_amount"] not in (
        None,
        payment["amount_vnd"],
    ):
        notes.append("Hai kết quả tổng tiền không khớp.")
    synchronize_aliases(result)
    return result, dict(
        lines=lines,
        predictions=raw,
        model_predictions=predictions,
        fields=fields,
        payment=payment,
        second_pass=recovered,
        notes=notes,
    )


def verify_punctuation(model, trace, alternate, values):
    """Use an independent local OCR pass only for missing amount punctuation.
    Never add a digit. The classifier must agree on the semantic role.
    """
    from footer_kie import fold
    from .schema import number

    if values["total_amount"] is not None or trace["fields"]["total_amount"]["status"] != "UNKNOWN":
        return
    if trace["fields"]["total_amount"].get("reason") == "UNSUPPORTED_CURRENCY":
        return
    if trace["payment"]["status"] == "AMBIGUOUS":
        return
    candidates = []
    for line in trace["fields"]["total_amount"]["source_lines"]:
        if line["boundary_review_required"]:
            continue
        label = fold(line["text"])
        if not re.fullmatch(r"tong (?:tien|cong|thanh toan)\s*:?\s*[\d.,]+[^\w\d]*", label):
            continue
        x, y, a, b = line["bbox"]
        same = [
            w
            for w in alternate
            if y <= (w["bbox"][1] + w["bbox"][3]) / 2 <= b and x <= w["bbox"][0] < a
        ]
        if not same:
            continue
        second = " ".join(w["text"] for w in sorted(same, key=lambda w: w["bbox"][0]))
        if re.sub(r"\D", "", second) != re.sub(r"\D", "", line["text"]):
            continue
        pred = model.predict_lines([dict(line_id=line["line_id"], text=second)])[0]
        match = re.fullmatch(r"[^0-9%]+?(\d+(?:[.,]\d{3})*[.,]\d{2})[^\w\d]*", second)
        if pred["label"] == "total_amount" and match and number(match[1]) is not None:
            candidates.append(dict(text=second, prediction=pred, value=number(match[1])))
    if candidates and len({c["value"] for c in candidates}) == 1:
        trace["alternate_total"] = candidates
        trace["notes"].append(
            "Dấu phân cách tổng tiền lấy từ lượt OCR bổ sung có cùng chuỗi chữ số."
        )
        values["total_amount"] = candidates[0]["value"]
