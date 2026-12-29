# Backend VietReceipt cho frontend

## Bật PostgreSQL

- Docker Compose tạo service PostgreSQL 17 nội bộ, dùng volume `receipt_db`. Đặt `POSTGRES_PASSWORD`, `OCR_ACCESS_CODE` và `WEB_ORIGIN` trong `backend/.env`, chuẩn bị các model như README rồi chạy `docker compose up -d --build` từ `backend/`. Volume giữ lịch sử khi restart hoặc recreate container. `docker compose down -v` xóa volume.
- Với Modal, thêm `VIETRECEIPT_DATABASE_URL` chứa URL PostgreSQL vào secret `vietreceipt-access` cùng với khóa OCR. Dùng kết nối TLS với nhà cung cấp PostgreSQL. Gateway tạo schema v1 khi nhận request đầu tiên cần database. Nếu gateway chưa được cấu hình database, `/predict` vẫn hoạt động như trước và không có trường `saved_receipt`. Đường dẫn lịch sử báo HTTP 503 để frontend hiển thị đúng.
- Mọi endpoint lịch sử dùng header `Authorization: Bearer <OCR_ACCESS_CODE>`. Mã dùng chung cấp quyền cho cùng một workspace. Nếu triển khai cho nhiều khách hàng, cần thêm xác thực tài khoản và tách dữ liệu theo chủ sở hữu trước khi chia sẻ mã. PostgreSQL lưu JSON kết quả và các phiên bản chỉnh sửa. Ảnh gốc, trace nội bộ và file Excel không được lưu vào DB.

## Hợp đồng API

| Request | Kết quả |
|---|---|
| `POST /predict` | Upload một ảnh JPEG/PNG vào field multipart `file`. Giữ `receipt` và `xlsx` base64. Nếu database đã bật, có thêm `saved_receipt` gồm `id`, `revision`, `created_at`, `updated_at`. |
| `GET /receipts?limit=50&offset=0` | Danh sách tóm tắt gồm ID, phiên bản, tên ảnh, trạng thái, cửa hàng, MST, ngày, tổng và tiền tệ. Sắp xếp theo lần cập nhật gần nhất. |
| `GET /receipts/{id}` | Chi tiết phiên bản đang dùng. Thêm `?revision=1` để lấy kết quả AI gốc. |
| `PATCH /receipts/{id}` | Gửi phiên bản hiện tại trong `revision` và một hoặc nhiều phần được sửa. Header và Footer cập nhật từng khóa. `items` thay toàn bộ danh sách dòng khi có mặt. Giá trị `null` để xóa trường. Backend đối soát lại rồi trả chi tiết mới. |
| `GET /receipts/{id}/excel` | Trả file XLSX của bản đang dùng. Hỗ trợ `?revision=1` để tải Excel gốc. |

Ví dụ người dùng sửa tên cửa hàng và tiền thuế trên phiên bản 1.

```json
{
  "revision": 1,
  "header": {"seller_name": "Cửa hàng A", "seller_tax_id": "0101234567"},
  "footer": {"vat": 8000, "tax_rate": 8, "total_amount": 108000}
}
```

Nếu nhận HTTP 409, frontend lấy lại phiên bản mới và cho người dùng đối chiếu trước khi gửi lại. Màn chi tiết dùng `receipt.review_status` để đánh dấu bản đã sửa, `receipt.validation` để hiển thị các mục đối soát và `receipt.footer_status` cho trạng thái nhận diện ban đầu. `receipt.footer_field_status` phân biệt trường đọc được, thiếu, mâu thuẫn và đã sửa. Trạng thái dùng tên khóa chuẩn, ví dụ `tax_amount` tương ứng với `vat` trong dữ liệu hiển thị. Camera/preview vẫn dùng tọa độ AI gốc. Nếu thay bảng, các dòng người dùng nhập không có tọa độ OCR.

## Kiểm tra

Chạy từ thư mục `backend/` sau khi cài requirements.

```sh
export TEST_VIETRECEIPT_DATABASE_URL='postgresql://user:password@127.0.0.1:5432/vietreceipt'
python -m pytest -q
```

Dùng database kiểm thử. Test tạo schema riêng, kiểm tra lưu và đọc lại, chỉnh sửa, phát hiện xung đột phiên bản, quyền truy cập, CORS và xuất Excel theo phiên bản.

## Chế độ tốc độ

`VIETRECEIPT_FOOTER_SCAN=roi` thử chạy PaddleOCR một lượt trên vùng Footer do Reader đề xuất. Chỉ dùng kết quả vùng khi số tổng thanh toán đọc từ Paddle khớp với tổng Reader, hoặc khớp với tiền khách đưa trừ tiền thừa nếu Reader đọc được cả hai. Phép trừ chỉ xác minh số OCR. Khi vùng không chắc, tổng khác nhau hoặc có dấu hiệu ngoại tệ, hệ thống quay lại quét toàn trang. `receipt.footer_scan` cho biết lối chạy đã dùng. `full` là lối chạy hiện tại. Cài biến này trong Docker Compose hoặc môi trường lệnh deploy Modal khi muốn đo A/B.

### Kết quả kiểm tra local

13 bài pytest đã qua, gồm luồng PostgreSQL thật. Một lượt FastAPI với OCR thật lưu tổng 42.000đ và ba dòng hàng của MC_000022 thành phiên bản 1, tạo phiên bản 2 khi chỉnh sửa, rồi đọc lại bản gốc và tải được XLSX. Bộ 5 ảnh hồi quy giữ đủ **19/19 giá trị Footer có đáp án**, gồm ca phải quay lại toàn trang. Ảnh cắt bỏ Footer vẫn trả `NO_FOOTER` và tổng thanh toán `null`.

| Ca | Quét đầy đủ trước đó | Lượt thử ROI | Kết quả |
|---|---:|---:|---|
| 001450 | 75,15 s | 12,57 s | Dùng ROI, khớp 2/2 trường có đáp án |
| 001561 | 78,94 s | 17,36 s | Dùng ROI, khớp 6/6 trường có đáp án |
| 001355, 001394, MC_000022 | 12,16–72,75 s | 15,96–84,01 s | Quay lại đọc toàn trang, giữ đúng các giá trị có đáp án |

So sánh trên macOS ARM64 với worker 4 CPU, qua các lượt đo riêng. Đây là hồi quy nội bộ, chưa đủ để cam kết 15 giây hoặc độ chính xác trên ảnh mới. Chế độ mặc định vẫn quét đầy đủ cho tới khi nhóm xác nhận chất lượng trên tập end-to-end và hạ tầng deploy. Bản thử vẫn có hai ca Table không nhận ra dòng sản phẩm.

## Upload nhiều ảnh và báo cáo cho kế toán

Trang web cho chọn tới 20 ảnh, tối đa 30 MiB/ảnh. Trình duyệt gửi từng ảnh tới `POST /predict`, hiển thị kết quả và lỗi theo tên file. Mỗi ảnh có thời gian chờ riêng. Số worker OCR trên Modal vẫn là một.

| API có Bearer token | Kết quả |
|---|---|
| `POST /predict-batch` | Gửi 1–2 phần multipart cùng tên `files`, tối đa 30 MiB/ảnh. Trả về `results` theo thứ tự upload. Mỗi phần tử có `filename`, `status` và, nếu thành công, `result` cùng cấu trúc như `/predict`. Ảnh thành công được lưu độc lập. Khi cần gửi lại, chỉ chọn ảnh lỗi. |
| `GET /receipts/summary` | Tổng hợp phiên bản mới nhất theo ngày, tháng, cửa hàng và thuế suất. Trả `receipt_count`, `by_day`, `by_month`, `by_store`, `by_vat_rate`. |
| `GET /receipts/export.xlsx` | XLSX có một dòng cho mỗi hóa đơn, gồm cửa hàng, MST, ngày, tiền hàng, tiền trước thuế, VAT, giảm giá, phương thức và tổng thanh toán. |

Cả hai API báo cáo nhận `?start=2026-01-01&end=2026-01-31` (hai đầu mút đều tính, có thể bỏ từng mốc). Ngày tính theo hóa đơn. Khi chưa lọc, các hóa đơn thiếu ngày nằm trong nhóm ngày rỗng. Khi lọc ngày, các hóa đơn đó được bỏ qua.

Mỗi nhóm tách theo tiền tệ, mặc định VND khi thiếu ký hiệu như trên màn hình kết quả. Tổng chỉ cộng giá trị đã biết. `missing_total` và `missing_vat` đếm hóa đơn thiếu dữ liệu. Nếu cả nhóm thiếu một trường tiền thì tổng của trường đó là `null`. MST gồm 10 hoặc 13 chữ số, giữ số 0 ở đầu và mã chi nhánh. Hóa đơn thiếu MST hợp lệ được nhóm riêng theo tên đã chuẩn hóa chữ hoa/thường và khoảng trắng. Có thể sửa MST để nhập hóa đơn vào đúng nhóm. Công cụ đang dùng một thuế suất ở cấp hóa đơn.
