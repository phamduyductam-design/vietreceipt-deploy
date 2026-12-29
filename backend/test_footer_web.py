from importlib.util import find_spec
from io import BytesIO
import base64
import sys

import pytest
from openpyxl import load_workbook

from src import footer, schema
from src.config import path
from src.validation import validate
from src.web_result import response


@pytest.fixture(scope="module")
def classifier():
    sys.path.insert(0, str(path("footer")))
    try:
        if find_spec("footer_kie") is None:
            pytest.skip("Restore the v1.0.0 OCR runtime to backend/models")
        from bundles.footer_classifier.classifier_v2 import FooterClassifierV2

        yield FooterClassifierV2()
    finally:
        sys.path.remove(str(path("footer")))


def lines(*texts, review=False):
    return [
        dict(line_id=str(i), text=text, boundary_review_required=review)
        for i, text in enumerate(texts)
    ]


def test_explicit_tax_and_payment_fields(classifier):
    values, trace = footer.classify(classifier, lines(
        "Tiền hàng: 110.000đ", "Tiền trước thuế: 100.000đ", "Thuế suất VAT: 8%", "Tiền thuế VAT: 8.000đ",
        "Giảm giá: 0đ", "Tổng số tiền thanh toán: 108.000đ", "Hình thức thanh toán: CK",
    ))
    assert {k: values[k] for k in ("subtotal", "pre_tax_amount", "tax_rate", "vat", "discount", "total_amount", "payment_method")} == {
        "subtotal": 110000, "pre_tax_amount": 100000, "tax_rate": 8, "vat": 8000, "discount": 0,
        "total_amount": 108000, "payment_method": "BANK_TRANSFER",
    }
    assert trace["fields"]["tax_amount"]["source_lines"][0]["line_id"] == "3"


def test_equal_totals_keep_distinct_sources(classifier):
    values, trace = footer.classify(classifier, lines(
        "Tổng tiền hàng: 42.000đ", "Tổng thanh toán: 42.000đ", "Phương thức thanh toán: QR",
    ))
    assert values["subtotal"] == values["total_amount"] == 42000
    assert values["payment_method"] == "QR"
    assert trace["fields"]["subtotal"]["source_lines"][0]["line_id"] == "0"
    assert trace["fields"]["total_amount"]["source_lines"][0]["line_id"] == "1"
    subtotal_only, _ = footer.classify(classifier, lines("Tổng tiền hàng: 42.000đ"))
    assert subtotal_only["total_amount"] is None


def test_combined_vat_and_zero_discount(classifier):
    values, _ = footer.classify(classifier, lines("VAT 8% 8.000đ", "Chiết khấu: 0đ"))
    assert values["tax_rate"] == 8
    assert values["vat"] == 8000
    assert values["discount"] == 0


def test_ambiguous_and_boundary_rows(classifier):
    values, trace = footer.classify(classifier, lines(
        "Tổng thanh toán: 42.000đ", "Tổng thanh toán: 50.000đ",
        "Hình thức thanh toán: CK", "Hình thức thanh toán: TM",
    ))
    assert values["total_amount"] is None
    assert trace["fields"]["total_amount"]["status"] == "AMBIGUOUS"
    assert values["payment_method"] is None
    values, _ = footer.classify(classifier, lines("Tổng thanh toán: 42.000đ", review=True))
    assert values["total_amount"] is None


def test_recover_total_above_payment_crop(classifier):
    native = {
        "method": "payment cue",
        "box": [10, 270, 110, 340],
        "page_rows": [
            dict(bbox=[10, 160, 100, 180], text="Tổng thanh toán: 75.000đ"),
            dict(bbox=[10, 215, 100, 235], text="Bánh 1 10.000đ"),
            dict(bbox=[10, 245, 100, 265], text="Tng thanh ton 42.000d"),
            dict(bbox=[10, 275, 100, 295], text="Tiền mặt: 50.000đ"),
        ],
    }
    rows = footer.adjacent_payment_rows(native)
    assert [row["line_id"] for row in rows] == ["paddle-before-payment-2"]
    values, _ = footer.classify(classifier, rows)
    assert values["total_amount"] == 42000


def test_roi_requires_explicit_amount_and_independent_agreement(classifier):
    rows = [
        dict(label="table", text="Sản phẩm 1", bbox=[0, 200, 400, 240]),
        dict(label="footer", text="Tổng thanh toán: 42.000đ", bbox=[0, 780, 400, 800]),
        dict(label="footer", text="Tiền mặt", bbox=[0, 815, 400, 835]),
    ]
    roi, expected, paid = footer.crop_plan({"rows": rows}, (400, 1000))
    assert roi == [0, 700, 400, 1000]
    assert not paid
    assert footer.crop_agrees({"method": "summary cue", "page_rows": lines("Tổng thanh toán 42.000đ")}, expected)
    assert not footer.crop_agrees({"method": "summary cue", "page_rows": lines("Tổng thanh toán 43.000đ")}, expected)
    assert footer.crop_plan({"rows": rows[1:]}, (400, 1000)) is None
    rows[1]["text"] = "Tiền mặt: 50.000đ"
    rows[2]["text"] = "Tiền thừa: 8.000đ"
    _, expected, paid = footer.crop_plan({"rows": rows}, (400, 1000))
    paddle = {"method": "summary cue", "page_rows": lines("Tổng cộng 42.000đ")}
    assert paid and footer.crop_agrees(paddle, expected, paid)
    assert not footer.crop_agrees({"method": "payment cue", "page_rows": rows[1:]}, expected, paid)


def test_fast_roi_keeps_a_degraded_reader_total_as_proposal_only(classifier):
    rows = [
        dict(label="table", text="Sản phẩm 1", bbox=[0, 230, 480, 252]),
        dict(label="footer", text="Tiền hàng: 46.000đ", bbox=[0, 780, 480, 800]),
        dict(label="footer", text="Tdéng tiền thanh toan: 16.000", bbox=[0, 820, 480, 840]),
    ]
    assert footer.crop_plan({"rows": rows}, (480, 1000)) is None
    _, expected, paid = footer.crop_plan({"rows": rows}, (480, 1000), learned=True)
    assert (expected, paid) == (16000, False)
    assert not footer.crop_agrees(
        {"method": "summary cue", "page_rows": lines("Tổng thanh toán 46.000đ")}, expected
    )
    assert not footer.total_anchor_candidate("khach tien thanh toan: 16000")


def test_fast_roi_accepts_an_explicit_total_above_cash_with_agreement(classifier):
    native = {
        "method": "payment cue",
        "box": [10, 270, 110, 340],
        "page_rows": [
            dict(bbox=[10, 245, 100, 265], text="Tng thanh ton 785.000d"),
            dict(bbox=[10, 275, 100, 295], text="Tiền mặt: 1.000.000đ"),
        ],
    }
    assert footer.crop_agrees(native, 785000, True, allow_payment_cue=True)
    assert not footer.crop_agrees(native, 785000, False, allow_payment_cue=True)
    assert not footer.crop_agrees(native, 780000, True, allow_payment_cue=True)


def test_english_amount_cues_keep_payment_methods_and_subtotals_separate(classifier):
    values, _ = footer.classify(classifier, lines(
        "SUB TOTAL: 231.500", "TOTAL (VND): 231.500", "Payment: 231.500",
        "Payment method: Cash",
    ))
    assert values["subtotal"] == values["total_amount"] == 231500
    assert values["payment_method"] == "CASH"


def test_summary_above_fallback_box_requires_corroborated_payment(classifier):
    native = {
        "method": "bottom-quarter fallback",
        "box": [10, 270, 110, 340],
        "page_rows": [
            dict(bbox=[10, 245, 100, 265], text="Sub total: 5 473,000"),
            dict(bbox=[10, 275, 100, 295], text="Payment: 425,700"),
        ],
    }
    assert not footer.adjacent_payment_rows(native, reader_rows=lines("Payment: 427,500"))
    recovered = footer.adjacent_payment_rows(native, reader_rows=lines("Payment: 425,700"))
    values, _ = footer.classify(classifier, recovered)
    assert values["subtotal"] == 473000 and values["item_count"] == 5


def test_roi_layout_recovers_separate_english_subtotal_and_total(classifier, monkeypatch):
    from src.paddle_worker import locate_explicit_crop

    monkeypatch.syspath_prepend(str(path("footer") / "bundles/footer"))
    a = dict(text="SUB TOTAL: 231.500", score=.95, poly=[[150, 690], [350, 690], [350, 730], [150, 730]])
    b = dict(text="TOTAL (VND): 231.500", score=.95, poly=[[150, 750], [350, 750], [350, 790], [150, 790]])
    assert locate_explicit_crop([b], (1000, 500)) is None
    region = locate_explicit_crop([a, b], (1000, 500))
    assert region.method == "summary cue" and region.contains(a) and region.contains(b)


def test_vat_and_payable_cues_tolerate_short_ocr_errors(classifier):
    values, _ = footer.classify(classifier, lines(
        "Thuế giá tri gia ting 10%: 328,000",
        "Tng cng tin thanh toán: 3.608.000",
    ))
    assert values["vat"] == 328000
    assert values["tax_rate"] == 10
    assert values["total_amount"] == 3608000


def test_check_vat_from_printed_pretax_and_rate():
    values = {"pre_tax_amount": 100000, "tax_rate": 8, "vat": 7500}
    result = validate([], values)
    check = next(row for row in result["checks"] if row["name"].startswith("Tiền thuế"))
    assert check["expected"] == 8000 and check["valid"] is False


def test_footer_status_and_zero_survive_web_export():
    result = schema.empty()
    result.update(status="partial", footer_status="NEEDS_REVIEW")
    result["footer"]["discount"] = 0
    result["footer"]["tax_rate"] = 8
    result["validation"] = validate([], result["footer"])
    exported = response(result)
    assert exported["receipt"]["footer_status"] == "NEEDS_REVIEW"
    excel = load_workbook(BytesIO(base64.b64decode(exported["xlsx"])), read_only=True)
    assert ("Giảm giá", 0) in list(excel["Thanh toán"].values)
    assert ("Thuế suất (%)", 8) in list(excel["Thanh toán"].values)
    assert ("Trạng thái Footer", "NEEDS_REVIEW") in list(excel["Nhật ký"].values)
