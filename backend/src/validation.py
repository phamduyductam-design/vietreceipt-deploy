from decimal import Decimal
from .config import CFG


def validate(items, f, vat_included=None, tolerance=None):
    currency = f.get("currency") or "VND"
    tol = (CFG["tolerance_vnd"] if currency == "VND" else 0.01) if tolerance is None else tolerance
    checks = []
    warnings = []

    def check(label, a, b):
        delta = None if a is None or b is None else round(a - b, 4)
        ok = None if delta is None else abs(delta) <= tol
        checks.append(dict(name=label, expected=a, observed=b, difference=delta, valid=ok))
        if ok is None:
            warnings.append(label + " thiếu dữ liệu để kiểm tra.")
        elif not ok:
            warnings.append(f"{label} lệch {delta:g} {currency}.")
        return ok

    for i, row in enumerate(items, 1):
        q, p = row.get("quantity"), row.get("unit_price")
        cost = (
            None
            if q is None or p is None
            else float(Decimal(str(q)) * Decimal(str(p))) - abs(row.get("discount") or 0)
        )
        check(f"Dòng {i}", cost, row.get("amount"))
    s = (
        sum(x["amount"] for x in items)
        if items and all(x.get("amount") is not None for x in items)
        else None
    )
    sub = f.get("subtotal")
    check("Tổng dòng so với tiền hàng", s, sub)
    vat = f.get("vat")
    total = f.get("total_amount")
    pre_tax, rate = f.get("pre_tax_amount"), f.get("tax_rate")
    if pre_tax is not None and rate is not None and vat is not None:
        expected_vat = float(Decimal(str(pre_tax)) * Decimal(str(rate)) / 100)
        check("Tiền thuế theo thuế suất và tiền trước thuế", expected_vat, vat)
    candidates = {}
    if sub is not None:
        base = (
            sub
            - abs(f.get("discount") or 0)
            + sum(
                f.get(key) or 0 for key in ("service_charge", "shipping_fee", "rounding_adjustment")
            )
        )
        candidates = {"included": base, "excluded": base + (vat or 0)}
    calculated = None
    if candidates:
        if vat and vat_included is None:
            warnings.append("Chưa rõ VAT đã nằm trong giá. Hiển thị cả hai phương án.")
            if total is not None and all(abs(candidate - total) > tol for candidate in candidates.values()):
                # Even the closest interpretation disagrees with the printed payable.
                calculated = min(candidates.values(), key=lambda candidate: abs(candidate - total))
        elif f.get("tax_rate") and vat is None and vat_included is not True:
            warnings.append("Có thuế suất nhưng thiếu số tiền thuế.")
        else:
            calculated = candidates["included" if vat_included else "excluded"]
    check("Tổng thanh toán", calculated, total)
    paid = f.get("customer_paid")
    check(
        "Tiền thừa",
        paid - total if paid is not None and total is not None else None,
        f.get("change"),
    )
    valid = [r["valid"] for r in checks]
    return dict(
        items_sum=s,
        calculated_total=calculated,
        difference=checks[-2]["difference"],
        is_valid=False if False in valid else None if None in valid else True,
        checks=checks,
        vat_scenarios=candidates,
        warnings=warnings,
    )
