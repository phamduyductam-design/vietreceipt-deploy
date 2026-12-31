# VietReceipt

Trang chủ mở [portal quản lý hóa đơn](https://vietreceipt-deploy.vercel.app/) với dữ liệu mẫu ở lần đầu. Chọn **Thêm hóa đơn** rồi **Tải ảnh lên** để dùng OCR thật. Chỉ lưu các hóa đơn đã chỉnh sửa trên trình duyệt hiện tại. Mở [giao diện cũ](https://vietreceipt-deploy.vercel.app/classic.html) để tải kết quả OCR gốc theo ảnh. Xem [Header V8.8](docs/portal-header-v88.md) để kiểm tra tài nguyên tùy chọn.

Khi triển khai thủ công từ mã đã commit, đặt `$env:GITHUB_SHA = git rev-parse HEAD` trước lệnh deploy Modal. Trường `revision` tại `/health` cho phép so sánh phiên bản backend với commit GitHub. GitHub Actions tự cung cấp biến này.

Đọc hóa đơn JPEG, PNG bằng trình duyệt và xuất JSON, Excel, ảnh vùng nhận diện. Giao diện chạy trên Vercel. FastAPI nhận ảnh và gọi bộ xử lý OCR trên Modal. Có thể tự chạy bằng Docker x86-64. Trình duyệt gửi ảnh trực tiếp đến máy chủ này để giữ nguyên ảnh đầu vào, tối đa 30 MiB.

**Cần cả hai dịch vụ để nhận diện.** Repo chứa mã ứng dụng. Các gói model riêng, ảnh người dùng và khóa truy cập được giữ ngoài Git. Bản Docker CPU sử dụng PaddleOCR, Tesseract, VietOCR, TATR và Header KIE. Gói OCR vượt [giới hạn kích thước thông thường của Vercel Functions](https://vercel.com/docs/functions/limitations).

## 1. Import vào Vercel

Tên miền chính `vietreceipt-deploy.vercel.app` dùng địa chỉ Modal mặc định trong `build.mjs`. Biến `OCR_API_URL` ưu tiên hơn địa chỉ mặc định. Bản sao dự án và bản xem trước cần cấu hình máy chủ riêng.

[Import repo vietreceipt-deploy](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2Fphamduyductam-design%2Fvietreceipt-deploy) hoặc chọn **Add New → Project** và chọn repo GitHub hiện tại.

| Thiết lập | Giá trị |
| --- | --- |
| Framework Preset | Other |
| Root Directory | `./` |
| Build Command | `node build.mjs` |
| Output Directory | `dist` |
| Environment Variable | `OCR_API_URL=https://ocr.example.com` |

Thay ví dụ bằng địa chỉ HTTPS gốc của API, bỏ phần /predict. Địa chỉ này công khai trong config.json. Nếu chưa có máy chủ, vẫn có thể deploy để lấy tên miền giao diện. Trang sẽ báo chưa cấu hình. Sau khi đặt biến cho Production, bấm **Redeploy**. [Tài liệu cấu hình Vercel](https://vercel.com/docs/project-configuration/vercel-json).

## 2. Triển khai OCR trên Modal

Trong workspace của bạn, kiểm tra tín dụng và giới hạn chi ở **Usage & billing** trước khi triển khai. Nếu chỉ dùng miễn phí, giữ mức chi ngoài tín dụng bằng 0. Dịch vụ có thể tạm dừng khi hết hạn mức.

1. Dùng Python 3.11, cài `pip install modal==1.7.1`, đăng nhập với `python -m modal token new`. Tạo Modal Secret tên `vietreceipt-access` có khóa `OCR_ACCESS_CODE`. Dùng mã ngẫu nhiên đủ dài, chỉ chia sẻ riêng với người dùng. Không nhập token CLI vào trang VietReceipt.
2. Trong `backend/`, chạy `python stage_runtime.py D:/VietReceipt_FullSystem D:/private-runtime` với bộ model đầy đủ và đường dẫn đích mới bên ngoài Git. Chỉ dùng thư mục do lệnh này tạo. Gói hiện tại dùng Reader và phân vùng dự phòng như bản CPU.
3. Đặt `$env:VIETRECEIPT_RUNTIME='D:/private-runtime'` trong PowerShell. Kiểm tra biến `origin` trong `modal_app.py` trùng tên miền Vercel. Chạy `python -m modal deploy modal_app.py`. Cập nhật địa chỉ HTTPS của hàm web trên Vercel nếu thay đổi.
4. Mở web và thử ảnh. `/health` kiểm tra cổng API. Chỉ yêu cầu hợp lệ đến `/predict` mới gọi máy xử lý AI. Máy OCR chạy tối đa một bản, 4 CPU và 8 GiB RAM, có thể về 0 khi rảnh. Lượt đầu cần thêm thời gian nạp model. Có thể chạy `python -m modal app stop vietreceipt` để ngừng dịch vụ.

## 3. Tự chạy máy chủ OCR bằng Docker

Dùng Docker Compose v2. API mặc định giới hạn ở 4 vCPU, 8 GiB RAM, nạp model trước khi nhận ảnh và cho phép một ảnh đang xử lý cùng một ảnh chờ. Dành thêm tài nguyên cho hệ điều hành và quá trình build.

Trong thư mục `backend`, sao chép `.env.example` thành `.env`. Điền các giá trị sau.

- `WEB_ORIGIN` là địa chỉ giao diện chính xác, ví dụ `https://vietreceipt.example.com`. Chỉ cấu hình một origin. Các URL preview khác sẽ không được cấp CORS.
- `OCR_ACCESS_CODE` là mã ngẫu nhiên riêng do quản trị viên tạo, tối thiểu 13 ký tự ASCII không có khoảng trắng. Có thể tạo bằng `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Chia sẻ riêng cho người được phép dùng. Chỉ đặt mã trên máy chủ OCR. Giao diện yêu cầu nhập mã khi nhận diện.
- `OCR_DOCKERFILE` chọn một trong hai cách dưới đây.

**Nếu có sẵn image đã tối ưu** trên chính máy chủ, kiểm tra bằng `docker image inspect vietreceipt-full:cpu`, rồi đặt `OCR_DOCKERFILE=Dockerfile.existing`. Bản này thêm cổng web vào image đã có. Nếu chuyển image sang máy khác, dùng `docker save -o vietreceipt-cpu.tar vietreceipt-full:cpu`, chuyển file bằng kênh riêng rồi chạy `docker load -i vietreceipt-cpu.tar` trên máy đích.

**Nếu build mới** từ bộ VietReceipt_FullSystem_Web_CPU, giữ `OCR_DOCKERFILE=Dockerfile`. Chép thư mục `models/` và `deploy/` từ bộ đầy đủ vào `backend/`. Kiểm tra có `backend/deploy/vie.traineddata` và `backend/models/footer-integration/`. Thư mục models chứa cả mã thư viện nội bộ lẫn trọng số. Chỉ dùng tài nguyên tin cậy và lưu riêng.

Chạy từ thư mục backend.

```sh
docker compose up -d --build
docker compose ps
docker compose logs --tail 40 ocr
curl http://127.0.0.1:8000/health
```

Đặt reverse proxy HTTPS trên cùng máy chủ trỏ về `127.0.0.1:8000`. Chuyển tiếp Authorization, Content-Length và OPTIONS. Đặt giới hạn request 31 MiB, thời gian chờ ít nhất 180 giây và giới hạn tần suất. Không ghi ảnh hoặc mã vào log. Ví dụ Caddy cho tên miền đã trỏ DNS về máy chủ.

```
ocr.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

Dùng địa chỉ này cho OCR_API_URL. Địa chỉ localhost chỉ phục vụ thử nghiệm trên cùng máy. Khi cần phục vụ nhiều người cùng lúc, cấp đủ CPU và RAM cho từng bản sao API. Mã dùng chung phù hợp cho nhóm nhỏ. Với dịch vụ công cộng, tích hợp đăng nhập và hạn mức theo tài khoản.

## 4. Thử trên localhost

Đặt `WEB_ORIGIN=http://127.0.0.1:8080` trong backend/.env, sau đó chạy lại Docker Compose. Tại thư mục gốc dùng Node.js 22+ và Python 3.

```powershell
$env:OCR_API_URL='http://127.0.0.1:8000'
node build.mjs
python -m http.server 8080 --bind 127.0.0.1 --directory dist
```

Mở [giao diện](http://127.0.0.1:8080), chọn ảnh và nhập mã. Khi thấy thông báo nhận diện dự phòng, kiểm tra lại các trường chữ và phép đối soát. Bộ tích hợp hiện dùng Tesseract và phân vùng dự phòng khi thiếu Reader PP-OCRv3 và PP-DocLayoutV3.

## Thành phần

Backend có thể lưu và duyệt lịch sử hóa đơn trên PostgreSQL. Xem [hợp đồng API cho frontend](docs/frontend-receipt-api.md) để cấu hình database, đọc danh sách, lưu bản sửa và tải Excel theo phiên bản.

- `web/` và `build.mjs` tạo trang tĩnh và cấu hình kết nối. Build chỉ xuất các tệp giao diện được chỉ định.
- `backend/web_api.py` cung cấp GET /health và POST /predict, dùng Bearer và trường multipart file. JSON trả về gồm receipt và xlsx dạng base64.
- `backend/src/` chứa pipeline OCR tối ưu. `backend/api.py` và `backend/app.py` là các điểm vào nội bộ của bản gốc. Khi mở dịch vụ cho web, dùng web_api:app theo Dockerfile.

## Tự triển khai backend sau khi merge

Workflow `.github/workflows/backend.yml` kiểm tra API với PostgreSQL 17, kiểm tra giao diện và xác minh checksum gói model công khai v1.0.0. Pull request chỉ chạy bước kiểm tra. Khi có đủ hai khóa Modal trong GitHub Actions, push lên `main` sẽ chạy thêm bước triển khai với Footer `fast/server` và model có sẵn. Nếu chưa có khóa, workflow chỉ chạy kiểm thử. Vercel tiếp tục build frontend qua Git integration hiện có.

Chủ repo đặt `MODAL_TOKEN_ID` và `MODAL_TOKEN_SECRET` của workspace Modal đang phục vụ VietReceipt trong GitHub Actions secrets. Trên Modal, secret `vietreceipt-access` cần có `OCR_ACCESS_CODE` hiện tại và `VIETRECEIPT_DATABASE_URL` của PostgreSQL bền vững mà Modal kết nối được. Workflow thử kết nối DB trước khi thay bản web. Khi bật PostgreSQL, mọi người dùng chung mã đều xem và sửa được lịch sử chung. Chỉ bật cho nhóm được phép chia sẻ hóa đơn. Sau khi thiết lập secrets, có thể chạy lại workflow trên `main` qua Actions. Hướng dẫn sử dụng các endpoint ở [hợp đồng API](docs/frontend-receipt-api.md).
