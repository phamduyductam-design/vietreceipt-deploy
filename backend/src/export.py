import json
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


def json_bytes(result):
    return json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False).encode()


def preview(data, result):
    with Image.open(BytesIO(data)) as src:
        image = src.convert("RGB")
        image.info.clear()
    draw = ImageDraw.Draw(image)
    thickness = max(2, min(image.size) // 285)
    try:
        font = ImageFont.truetype("arialbd.ttf", thickness * 6 + 3)
    except OSError:
        font = ImageFont.load_default()
    colors = {"header": "#0069BE", "table": "#00795B", "footer": "#BE4900"}
    for row in result["items"]:
        p = list(map(tuple, row["original_polygon"]))
        draw.line(p + [p[0]], fill="#26A77A", width=max(1, thickness // 2))
    for r in result["regions"]:
        pts = list(map(tuple, r["original_polygon"]))
        label = r["label"]
        color = colors[label]
        draw.line(pts + [pts[0]], fill=color, width=thickness)
        title = label.upper()
        _, _, w, h = draw.textbbox((0, 0), title, font=font)
        x = min(image.width - w - 10, max(0, min(p[0] for p in pts)))
        y = max(0, min(p[1] for p in pts) - h - 8)
        draw.rectangle((x, y, x + w + 10, y + h + 6), fill=color)
        draw.text((x + 5, y + 1), title, font=font, fill="white")
    buf = BytesIO()
    image.save(buf, "PNG", compress_level=1)
    return buf.getvalue()


COLUMNS = dict(
    index="STT",
    product_code="Mã sản phẩm",
    product_name="Tên sản phẩm",
    unit="ĐVT",
    quantity="SL",
    unit_price="Đơn giá",
    discount="Giảm giá",
    amount="Thành tiền",
)
LABELS = dict(
    seller_name="Cửa hàng",
    seller_address="Địa chỉ",
    seller_tax_id="Mã số thuế",
    phone="Điện thoại",
    receipt_id="Số hóa đơn",
    date="Ngày",
    time="Giờ",
    cashier_name="Thu ngân",
    total_quantity="Tổng số lượng",
    subtotal="Tiền hàng",
    pre_tax_amount="Tiền trước thuế",
    discount="Giảm giá",
    vat="Tiền thuế GTGT",
    service_charge="Phụ phí",
    total_amount="Tổng thanh toán",
    customer_paid="Khách đưa",
    change="Tiền thừa",
    payment_method="Hình thức thanh toán",
    currency="Đơn vị tiền tệ",
    paid_amount="Số tiền đã thanh toán",
    tax_rate="Thuế suất (%)",
)


def excel(result):
    book = Workbook()
    book.remove(book.active)

    def sheet(name, titles, rows):
        ws = book.create_sheet(name)
        ws.append(list(titles))
        for cell in ws[1]:
            cell.fill = PatternFill("solid", fgColor="134E4A")
            cell.font = Font(color="FFFFFF", bold=True)
        for record in rows:
            values = [
                json.dumps(x, ensure_ascii=False) if isinstance(x, (dict, list)) else x
                for x in record
            ]
            ws.append(values)
            for c in ws[ws.max_row]:
                if isinstance(c.value, str):
                    c.data_type = "s"
                elif isinstance(c.value, (int, float)) and type(c.value) != bool:
                    c.number_format = "#,##0.00" if c.value % 1 else "#,##0"
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for i, col in enumerate(ws.columns, 1):
            ws.column_dimensions[get_column_letter(i)].width = min(
                75, max(15, 3 + max(len(str(c.value)) for c in col))
            )

    for k, title in [("header", "Thông tin"), ("footer", "Thanh toán")]:
        sheet(
            title,
            ["Trường", "Giá trị"],
            [(LABELS.get(key, key), v) for key, v in result[k].items()],
        )
    sheet("Sản phẩm", COLUMNS.values(), [[r.get(key) for key in COLUMNS] for r in result["items"]])
    sheet(
        "Đối soát",
        ["Phép kiểm", "Tính được", "Trên hóa đơn", "Chênh lệch", "Khớp"],
        [list(c.values()) for c in result["validation"]["checks"]],
    )
    sheet(
        "Nhật ký",
        ["Nguồn", "Giá trị"],
        [["Trạng thái", result["status"]]]
        + ([["Trạng thái Footer", result["footer_status"]]] if "footer_status" in result else [])
        + [["Cảnh báo", s] for s in result["warnings"] + result["validation"]["warnings"]]
        + [[e["module"], e["message"]] for e in result["errors"]]
        + [[key, val] for key, val in result["missing_resources"].items()],
    )
    buf = BytesIO()
    book.save(buf)
    return buf.getvalue()
