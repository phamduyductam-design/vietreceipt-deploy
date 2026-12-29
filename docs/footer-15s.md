# VietReceipt | Tối ưu thời gian đọc Footer

## Cấu hình kiểm tra

```bash
python backend/tools/install_footer_mobile.py /duong-dan/private-runtime
export VIETRECEIPT_FOOTER_SCAN=fast
export VIETRECEIPT_FOOTER_DETECTOR=mobile
```

Trình cài kiểm SHA-256 bốn tệp của [PP-OCRv5_mobile_det từ PaddlePaddle](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_det) tại revision `0d63e78e2b680928f6b1747d76a08db6e645efb7`. Detector được cài cạnh model thường trong `models/`. .env mẫu bật hai tùy chọn cho môi trường thử. Docker Compose và Modal cũng nhận hai biến này. Đặt `VIETRECEIPT_FOOTER_SCAN=full` để quay lại quét toàn trang.

## Thiết kế

Reader đề xuất vùng dưới của hóa đơn dựa trên dòng tổng thanh toán hoặc bằng chứng tiền khách đưa và tiền thừa. Mô hình gợi ý vùng đã huấn luyện bổ sung khi chữ trên dòng tổng bị OCR làm biến dạng. Số trả về vẫn được trích từ bằng chứng OCR và phải khớp giữa các lượt đọc trước khi dùng vùng cắt. Hóa đơn có dấu hiệu VAT giữ độ phân giải vùng cao và dùng detector server. Ảnh nhỏ dùng lối quét cũ ngay để tiết kiệm lần thử. Nếu không đủ bằng chứng một cách nhất quán, backend dùng detector server và quét toàn trang.

`receipt.footer_scan` và `receipt.footer_detector` cho biết cách xử lý. API dự đoán, lịch sử, cập nhật và xuất Excel giữ nguyên hợp đồng.

## Huấn luyện bộ gợi ý

Mô hình Logistic Regression nhị phân trên n-gram ký tự đã chuẩn hóa và che giá trị số. Train trên 6.107 dòng của 933 hóa đơn Partner. Dùng tách theo hóa đơn để chọn ngưỡng. Trên validation nội bộ 1.032 dòng của 101 hóa đơn, ngưỡng 0,985 chọn đúng 26 dòng tổng trên 26 dòng đề xuất và bỏ qua 75 dòng tổng khác. Mô hình có ngưỡng chặt và chỉ đề xuất nơi đọc. Các dòng bị bỏ qua tiếp tục có thể dùng dấu hiệu trực tiếp hoặc quét toàn trang.

```bash
python backend/tools/train_total_anchor.py train.jsonl validation.jsonl \
  --model backend/src/total_anchor_model.json --report total-anchor-evaluation.json
```

## Kết quả trên bộ hồi quy

Đo từ `POST /predict` local trên Mac ARM64, giới hạn 4 CPU. Các số liệu ghi sau bước preload, gồm xử lý và trả JSON/Excel. Đây là các lượt đo riêng trên cùng bộ 5 ảnh đã dùng để phát triển.

| Ảnh | Quét đầy đủ | Chế độ nhanh | Footer có đáp án |
|---|---:|---:|---:|
| 001355 | 72,75 s | 6,52 s | 4/4 |
| 001394 | 38,49 s | 5,83 s | 3/3 |
| 001450 | 75,15 s | 11,97 s | 2/2 |
| 001561 | 78,94 s | 16,43 s | 6/6 |
| MC_000022 | 12,16 s | 11,76 s | 4/4 |

Trung bình giảm từ 55,50 s xuống 10,50 s. Sau khi chuyển các ca VAT về độ phân giải cao, cả 19/19 giá trị Footer có đáp án đều khớp. Toàn bộ payload Header, dòng Table và trường Footer của 5 ảnh giống bản quét đầy đủ. Hai ảnh vẫn có Table 0 dòng. Ảnh cắt mất Footer vẫn trả `NO_FOOTER`.

Cold start, thời gian upload mạng và suy luận trên Modal production cần đo riêng. Ca phải quét toàn trang vẫn có thể vượt mục tiêu 15 giây.

## Kiểm tra bổ sung

Ba ảnh khác được chạy trong quá trình kiểm tra và tinh chỉnh thêm các biến thể nhãn. Các ca dưới đây dùng số liệu từ lượt kiểm tra cuối.

| Ảnh | Chế độ nhanh | Footer có đáp án |
|---|---:|---:|
| 001834 | 8,48 s | 2/2 |
| 002006 | 19,05 s | 4/4 |
| 002061 | 5,68 s | 4/4 |

Cộng cả hai nhóm, 8/8 tổng thanh toán và 29/29 giá trị Footer có đáp án khớp. Thời gian trung bình **10,71 giây**, 6/8 ảnh trong 15 giây, chậm nhất 19,05 giây. Các ảnh bổ sung cũng được dùng trong quá trình sửa, nên số liệu vẫn thuộc hồi quy phát triển. Thuật toán có đường quét toàn trang cho ca khó. 19 bài pytest đã qua, gồm cả kiểm tra PostgreSQL.
