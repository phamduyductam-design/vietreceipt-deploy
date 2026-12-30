# Thử giao diện và Header trên nhánh riêng

## Giao diện

Chạy `node build.mjs` và phục vụ thư mục `dist`. Trang chủ mở giao diện mới. Trang `/classic.html` giữ giao diện cũ, bao gồm tải JSON và Excel gốc. Giao diện mới dùng dữ liệu mẫu khi mở lần đầu. Chuyển sang dữ liệu thật để thử nhận diện. Dữ liệu chỉnh sửa của portal lưu trong localStorage của trình duyệt. Chưa đồng bộ các chỉnh sửa này với lịch sử PostgreSQL.

Đặt `OCR_API_URL` trước khi build bản xem trước. API phải cho phép origin thử nghiệm. Dùng mã truy cập khi web hỏi, không đưa mã vào bundle. Production vẫn dùng cấu hình trong build.mjs. Chạy `node test-portal.cjs` sau khi build với Playwright và Chromium. Bài kiểm tra này giả lập API.

## Header

Worker giữ KIE và OCR của release v1.0.0, áp dụng các bước hiệu chỉnh V8.6–V8.8 trên vùng Header. Mã dùng cả chữ từ Reader ban đầu và ảnh của từng dòng. Kiểm tra dòng dưới tên đơn vị khi thiếu địa chỉ và dòng phía trên địa giới khi thiếu phần đầu. Nếu hiệu chỉnh gặp lỗi, giữ dự đoán KIE ban đầu và trả cảnh báo. Xem debug.header88 trong kết quả nội bộ để kiểm tra chế độ hoạt động.

Để dùng thêm OCR tên cửa hàng và từ điển TRAIN, đặt các tài nguyên đã được nhóm duyệt tại `models/header/v88/` trong runtime trước khi dựng image.

- `vietocr_seller.safetensors` và `vietocr_seller.json` đi cùng nhau. Bộ đọc kiểm tra SHA256 và checkpoint cha.
- `lexicon.json` chứa hai bảng seller_name và seller_address. Mỗi khóa đã chuẩn hóa ánh xạ tới [cách viết, số nguồn, số nguồn đồng thuận].

Khi thiếu các tài nguyên này, worker dùng VietOCR gốc và bảng tra rỗng. PR không thay release, không đưa dữ liệu huấn luyện hay trọng số lên repo. Cấu hình này chưa tái tạo toàn bộ PP-OCRv5 và các tầng KIE bổ sung của máy phát triển. Không dùng điểm đánh giá bản local để báo cáo cho bản tích hợp.

## Trước khi gộp

Chạy `python -m pytest -q` trong backend với runtime và PostgreSQL thử nghiệm. Kiểm tra thêm ảnh thật qua API ở môi trường staging, bao gồm địa chỉ dài, hóa đơn thiếu Header, Table, Footer và xuất Excel. Đối chiếu với giao diện cũ. Giữ nguyên nhánh chính đến khi được nhóm duyệt.

## Preview PR #2

Riêng alias của nhánh feature/portal-header-v88, khi chưa đặt OCR_API_URL, portal gửi POST /preview-ocr/predict qua Vercel tới /predict trên Modal hiện hành. Vẫn phải nhập mã truy cập OCR. Kết quả có thể ghi vào lịch sử chung. Chỉ dùng ảnh thử nghiệm được phép chia sẻ. Đường này kiểm tra frontend với backend đang hoạt động. Để thử worker mới, đặt OCR_API_URL của staging và cho phép đúng origin trên staging.
