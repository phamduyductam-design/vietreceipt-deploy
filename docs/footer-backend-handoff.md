# VietReceipt | Bàn giao Footer và Backend

## Runtime đã đối chiếu

- Mã Web/Backend bắt đầu từ `vietreceipt-deploy@b6b6cd0`. Runtime model lấy theo manifest của `VietReceipt-models@98855df`. Tất cả 210 file model, cấu hình và Tesseract trong manifest được đối chiếu SHA-256. Bản sửa nằm trong repo deploy, có thể dùng nguyên bộ trọng số v1.0.0.
- Header chạy LiLT-InfoXLM adapter epoch 7 với R3 dự phòng, dùng VietOCR đọc chữ. Table dùng Table Transformer nhận diện `product_row`, PP-OCRv4 detector ONNX và VietOCR Table để đọc ô. Footer dùng PaddleOCR PP-OCRv5 server det + Latin mobile rec, VietOCR tuned và Footer KIE v2 với 19 lớp. Bản runtime này thiếu PP-OCRv3 Reader và PP-DocLayoutV3. Pipeline dùng Tesseract vie+eng và phân vùng bằng quy tắc/hình học.
- Bản sửa thêm kiểm kê file cho Header KIE, Table, Footer KIE và decoder tuned. Bộ nạp khởi tạo Header, Table và Footer trong bước preload. Với ô Header có polygon quá nhỏ để crop, giữ lại chữ Reader của ô đó để KIE tiếp tục xử lý các ô khác. Nếu thiếu decoder tuned, Footer có thể đọc lại bằng VietOCR base và ghi nhận thiếu tài nguyên.

## Luồng và triển khai

```text
Vercel (HTML/CSS/JS) → FastAPI Gateway (Modal ASGI)
    → POST /predict (JPEG/PNG, multipart, Bearer)
    → Modal OCR worker CPU → chuẩn hóa ảnh, OCR và phân vùng
    → Header + Table + Footer → đối soát → JSON + XLSX từng hóa đơn
    → trình duyệt hiển thị kết quả, cảnh báo, ảnh phân vùng và tệp xuất
```

Backend dùng Python, FastAPI, Pillow/OpenCV, PyTorch/Transformers, ONNX Runtime, PaddleOCR và openpyxl. Gateway public trên Modal gọi worker riêng, 4 vCPU / 8 GiB, tối đa một worker xử lý một hóa đơn tại một thời điểm. Worker có thể về 0 khi rảnh. Vercel build tĩnh bằng Node, lấy endpoint từ `OCR_API_URL`. Repo cũng có Docker Compose CPU x86-64 và cổng web `web_api:app`.

`GET /health` công khai chỉ xác nhận gateway đang nhận kết nối. Endpoint OCR cần mã truy cập của nhóm. Xác nhận production nhận ảnh và loaded version cần một lượt chạy xác thực trên Modal. Xem cấu hình nguồn. [Modal](../backend/modal_app.py) · [Vercel build](../build.mjs) · [Docker](../backend/compose.yaml)

## Cách đọc số liệu Footer

- **Footer KIE v2** là classifier của web. Logistic Regression kết hợp dấu hiệu từ khóa và ngữ cảnh dòng. Dữ liệu train của classifier có 54 dòng gốc từ 9 ảnh và 426 dòng tạo theo mẫu câu. Hồi quy nhãn mở rộng đạt 31/31 dòng, F1 trên 10 nhãn có mặt bằng 100%. Hồi quy cấp giá trị lịch sử đạt 25/25 trường trên 7 ảnh. Đây là hai bài kiểm tra phát triển, trong đó một số ca đã được xem khi viết luật.
- Bản sửa web giữ nguyên các trọng số. Các nhãn tiền hàng, trước thuế, VAT, giảm giá và tổng thanh toán được xử lý theo ý nghĩa dòng OCR. Tiền hàng (`subtotal`), tiền trước thuế (`pre_tax_amount`) và tổng thanh toán (`total_amount`) có khóa riêng. Các giá trị bằng nhau vẫn giữ theo nhãn trên hóa đơn. Trường `receipt.footer_status` phân biệt `READ`, `NO_FOOTER`, `NEEDS_REVIEW` và `UNAVAILABLE`. Trình duyệt đọc `receipt.footer`, XLSX ghi cả trạng thái Footer.
- Partner đạt Accuracy 98,06% và Macro-F1 97,20% trên validation 1.032 dòng của mô hình 11 lớp riêng. Đánh giá Footer bản web trên một tập test độc lập và đánh giá end-to-end chung với bản Table của nhóm vẫn cần chạy.

## Kết quả kiểm tra bản sửa

Kiểm tra local qua FastAPI `POST /predict` với bộ model đã xác minh, trên Mac Apple M5 16 GB, giới hạn 4 CPU, Python 3.12 và worker Paddle riêng. Năm ảnh là các ca hồi quy đã biết. Kiểm tra mở file XLSX từ API trên từng ảnh và kiểm tra trạng thái hiển thị bằng Chrome headless với dữ liệu mẫu. Bộ pytest qua 9 bài.

| Ảnh | Tổng trước sửa | Tổng sau sửa | Giá trị Footer sau sửa | Header và Table sau sửa |
|---|---:|---:|---:|---|
| 001355 | 16.000đ | 16.000đ | 4/4 | Header trả 7 trường, Table 0 dòng |
| 001394 | Trống | 785.000đ | 3/3 | Header trước đó lỗi crop, hiện trả 8 trường. Table trả 3 dòng |
| 001450 | 57.000đ | 57.000đ | 2/2 | Header trả 5 trường, Table 0 dòng |
| 001561 | 17.700đ | 17.700đ | 6/6 | Header trả 9 trường, Table trả 3 dòng |
| MC_000022 | 42.000đ | 42.000đ | 4/4 | Header trả 6 trường, Table trả 3 dòng |

Tổng Footer khớp từ **4/5 lên 5/5**, giá trị có đáp án khớp từ **18/19 lên 19/19**. Ảnh cắt bỏ phần cuối của MC_000022 trả `NO_FOOTER` và tổng thanh toán `null`. Các số Header và Table trong bảng là số trường hoặc dòng được trả về. Kiểm thử này chưa có gold Header và Table để đo độ chính xác chung.

Thời gian của 5 request ghi nhận khoảng **12–79 giây/ảnh** trên máy local. Trong lần chạy liên tiếp, một request chờ Paddle quá ngân sách thời gian của worker Modal nên đã dừng và chạy lại trên worker mới. Bảng dùng kết quả đầu ra của lượt chạy lại cho 001394 và MC_000022. Cần đo lại cold start, thời gian và bộ nhớ trên Linux/Modal trước khi kết luận ổn định khi xử lý nhiều ảnh. Web production đang trỏ đến Modal và gateway trả HTTP 200. Bản vá đang ở nhánh local, chưa xác nhận suy luận trên production với bản vá.

## Ước lượng công việc tiếp theo

Ước lượng theo ngày công của một người. Các phần frontend và backend có thể làm song song khi đã thống nhất hợp đồng API.

| Hạng mục | Điểm bắt đầu và phạm vi MVP | Ước lượng |
|---|---|---:|
| Upload nhiều ảnh | API nội bộ có `/predict-batch` chạy tuần tự. Web Gateway hiện chỉ mở một ảnh. Thêm job và trạng thái từng ảnh để vượt giới hạn thời gian của một request. Duy trì giới hạn đồng thời theo RAM. | 2–3 ngày |
| Database lịch sử + sửa kết quả AI | PostgreSQL gồm hóa đơn, dòng hàng, kết quả AI gốc, bản sửa, revision và người sửa. Thêm API đọc lịch sử và cập nhật. Cần định danh người dùng để tách dữ liệu. | 3–5 ngày |
| Gom theo cửa hàng | Ưu tiên MST đã chuẩn hóa, lưu cả MST trên ảnh và MST đã xác minh. Với ảnh thiếu MST, đối chiếu tên/địa chỉ và cho phép người dùng xác nhận gộp. | 1–2 ngày |
| Dashboard ngày/tháng/cửa hàng/VAT | API tổng hợp từ bản ghi đã xác nhận, nhóm theo ngày hóa đơn và đơn vị tiền tệ. Phân biệt VAT chưa biết với VAT 0%. | 2–3 ngày |
| Excel nhiều hóa đơn | Mở rộng openpyxl với sheet hóa đơn, dòng hàng và VAT. Cho xuất theo khoảng ngày/cửa hàng. Thống nhất mẫu với kế toán. | 1–2 ngày |
| Đối soát | Backend đã kiểm tra SL × đơn giá, thành tiền, tổng dòng, tổng thanh toán, VAT và tiền thừa theo dữ liệu có sẵn. Bổ sung ca chiết khấu hai cấp, nhiều thuế suất, giá gồm VAT và chạy lại khi sửa. | 1–2 ngày |

Thứ tự đề xuất là ổn định nhận diện và chốt bộ ảnh chung, triển khai lưu lịch sử và chỉnh sửa, rồi thêm batch, nhóm cửa hàng, dashboard và Excel. Demo thực tế với kế toán nên ghi cả thời gian sửa OCR, số lỗi còn lại và thời gian nhập thủ công cho cùng bộ hóa đơn.
