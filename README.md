# PGW Blue

Mô hình Payment Gateway phục vụ nghiên cứu và thực nghiệm bảo mật giao dịch thẻ. Dự án cung cấp hai cấu hình **Baseline** và **Secured** để so sánh hành vi API, dữ liệu lưu trữ và các cơ chế kiểm soát trên cùng luồng nghiệp vụ.

> Dự án chỉ sử dụng thẻ mẫu và bộ xử lý giả lập (Mock Processor). Các trạng thái thanh toán và hoàn tiền không đại diện cho việc chuyển tiền, cấp phép hoặc quyết toán qua ngân hàng.

## Chức năng

- Đăng nhập giao diện Merchant với hai danh tính M001 và M002.
- Thanh toán, xem danh sách, tra cứu và hoàn tiền toàn phần.
- Chuyển giữa Baseline và Secured trên giao diện.
- Kiểm thử API bằng Postman.
- Đối chiếu dữ liệu PostgreSQL bằng pgAdmin.

## Hai cấu hình thực nghiệm

| Kiểm soát | Baseline | Secured |
| --- | --- | --- |
| Kênh truy cập Gateway | HTTP | HTTPS |
| Xác thực API key | Không áp dụng | Có |
| Kiểm tra quyền sở hữu giao dịch | Không áp dụng | Theo Merchant đã xác thực |
| Kiểm tra đầu vào | Cơ bản | Bổ sung định dạng, thời hạn, giới hạn và tập trường |
| Lưu trữ dữ liệu thẻ | PAN và CVV dạng rõ để đối chứng | PAN mã hóa AES-GCM; không lưu CVV trong luồng nghiệp vụ |
| Token và PAN đã che | Không tạo | Có |
| Chống phát lại | Không áp dụng | Nonce và timestamp |
| Giới hạn tần suất | Không áp dụng | Theo danh tính, trong một worker |
| Xác minh nhật ký | Không triển khai | Chuỗi HMAC |

Baseline được thiết kế làm cấu hình đối chứng. Chỉ sử dụng dữ liệu thẻ mẫu công khai trong cả hai cấu hình.

## Kiến trúc

```text
Trình duyệt → Merchant → Baseline / Secured → PostgreSQL
Postman ───────────────→ Baseline / Secured
pgAdmin ──────────────────────────────────→ PostgreSQL
```

Docker Compose quản lý năm service:

| Service | Vai trò |
| --- | --- |
| `merchant` | Giao diện và backend Merchant |
| `baseline` | Gateway đối chứng |
| `secured` | Gateway có các kiểm soát bảo mật bổ sung |
| `postgres` | Lưu dữ liệu trong hai database riêng |
| `pgadmin` | Quan sát và truy vấn dữ liệu |

Hai Gateway dùng chung image, kết nối tới hai database bằng tài khoản ứng dụng riêng. PostgreSQL không công bố cổng ra máy host.

## Yêu cầu môi trường

- Ubuntu với Python 3 và OpenSSL.
- Docker Engine và Docker Compose plugin.
- Trình duyệt để truy cập Merchant và pgAdmin.
- Postman Desktop để chạy các kịch bản API.

Xem [hướng dẫn triển khai và kiểm thử](docs/HUONG_DAN_UBUNTU_MOI.md) để biết các bước cài đặt chi tiết.

## Khởi động nhanh

Thực hiện trong thư mục gốc dự án, nơi chứa `compose.yaml`.

### 1. Tạo cấu hình và chứng thư

Chạy bằng tài khoản Ubuntu thông thường:

```bash
python3 init_env.py
python3 setup_tls.py
```

Hai script tạo mật khẩu, khóa và chứng thư cho môi trường local. Chúng chỉ dùng cho lần khởi tạo đầu tiên và từ chối ghi đè cấu hình đã có.

### 2. Build image

```bash
sudo docker build --network=host \
  -f gateway/Dockerfile \
  -t pgw-blue-gateway:1 .

sudo docker build --network=host \
  -f merchant/Dockerfile \
  -t pgw-blue-merchant:1 .
```

### 3. Khởi động dịch vụ

```bash
sudo docker compose up -d --no-build
sudo docker compose ps
```

Chờ PostgreSQL và hai Gateway chuyển sang trạng thái `healthy`.

### 4. Truy cập hệ thống

| Thành phần | Địa chỉ |
| --- | --- |
| Merchant | https://localhost:4000/merchant |
| Baseline API | http://localhost:8000 |
| Secured API | https://localhost:8443 |
| pgAdmin | http://localhost |

Truy cập từ máy Ubuntu chạy Docker. Nếu sử dụng máy ảo, mở trình duyệt bên trong Ubuntu.

Nhập `certs/ca.crt` vào kho CA tin cậy của trình duyệt và Postman; giữ xác minh chứng thư TLS bật.

### 5. Kiểm tra kết nối

```bash
curl http://localhost:8000/health

curl --cacert certs/ca.crt \
  https://localhost:8443/health
```

Kết quả mong đợi có `status: ok`, `mode` tương ứng và `storage: postgresql`.

## Tài khoản và khóa

Các giá trị được sinh trong `.env` khi khởi tạo:

| Mục đích | Tài khoản hoặc biến |
| --- | --- |
| Đăng nhập Merchant M001 | `M001` / `UI_PASSWORD_M001` |
| Đăng nhập Merchant M002 | `M002` / `UI_PASSWORD_M002` |
| API key Merchant | `KEY_M1`, `KEY_M2` |
| API key kiểm toán | `KEY_AUDIT` |
| Đăng nhập pgAdmin | `lab@example.com` / `PGADMIN_PASSWORD` |
| Kết nối database bằng tài khoản đọc | `pgw_reader` / `DB_READER_PASSWORD` |

Mật khẩu giao diện xác thực phiên web; API key xác thực yêu cầu tới Gateway.

`KEY_AUDIT` xác thực vai trò AUDITOR, còn `AUDIT_KEY` là khóa HMAC của nhật ký. Backend Merchant chỉ giữ API key của M001 và M002.

## Dữ liệu thẻ mẫu

Sử dụng tháng hết hạn `12`, năm `2099`:

| Thẻ mẫu | Số thẻ | CVV |
| --- | --- | --- |
| Visa | `4111111111111111` | `123` |
| Mastercard | `5555555555554444` | `123` |
| Amex | `378282246310005` | `1234` |

Số tiền được hiển thị theo USD nguyên: `100000` tương ứng `$100,000.00`, không chuyển đổi từ cent. API chưa có trường `currency`.

## API

| Phương thức | Endpoint | Chức năng |
| --- | --- | --- |
| `GET` | `/health` | Kiểm tra dịch vụ và kết nối database |
| `POST` | `/pay` | Tạo giao dịch thanh toán |
| `GET` | `/transactions` | Danh sách giao dịch |
| `GET` | `/transactions/{id}` | Chi tiết giao dịch |
| `POST` | `/refund/{id}` | Hoàn tiền toàn phần |
| `GET` | `/audit/verify` | Xác minh nhật ký trên Secured, dành cho AUDITOR |

Giao diện Merchant lọc PAN/CVV rõ ở cả hai cấu hình. Để đánh giá khả năng bảo vệ dữ liệu của Gateway, cần đối chiếu phản hồi API trực tiếp và dữ liệu PostgreSQL.

## Kiểm thử bằng Postman

Thư mục `postman/` chứa collection 33 request thuộc bảy nhóm và hai environment mẫu:

```text
postman/
├── PGW_Blue.postman_collection.json
├── baseline.postman_environment.json
└── secured.postman_environment.json
```

Sau khi import, điền các biến local:

| Biến Postman | Giá trị trong `.env` |
| --- | --- |
| `api_key_m1` | `KEY_M1` |
| `api_key_m2` | `KEY_M2` |
| `audit_key` | `KEY_AUDIT` |

Các nhóm kiểm thử gồm:

1. Dữ liệu đầu vào F01–F15.
2. Thanh toán, tra cứu và hoàn tiền.
3. API key và quyền AUDITOR.
4. Truy cập chéo Merchant.
5. Phát lại yêu cầu.
6. Giới hạn tần suất.
7. Tính toàn vẹn nhật ký.

Chạy từng nhóm riêng. Nhóm rate limiting dùng **30 iterations**, các nhóm khác dùng **1 iteration**.

Trước mỗi nhóm Secured, ngừng gọi API bằng M001 hơn 60 giây để tránh ảnh hưởng từ hạn mức trước đó, kể cả thao tác trên giao diện web.

Tiêu chí đầu vào nằm trong `merchant/cases.json` và `docs/test_data.csv`. Quy trình chi tiết được trình bày trong [hướng dẫn triển khai và kiểm thử](docs/HUONG_DAN_UBUNTU_MOI.md).

## Kiểm tra dữ liệu lưu trữ

Dùng pgAdmin để quan sát hai database:

- `pgw_baseline`: giao dịch và dữ liệu thẻ mẫu dạng rõ.
- `pgw_secured`: giao dịch, vault mã hóa, nonce và audit.

Có thể sử dụng công cụ kiểm tra dữ liệu:

```bash
sudo docker compose exec baseline \
  python3 -m tools.inspect_db

sudo docker compose exec secured \
  python3 -m tools.inspect_db
```

Công cụ hỗ trợ kiểm tra dữ liệu lưu trữ, mã hóa–giải mã và chuỗi audit. Kết quả chỉ phản ánh phạm vi dữ liệu được truy vấn, không thay thế đánh giá toàn bộ hệ thống.

## Cấu trúc dự án

```text
gateway/    API, nghiệp vụ, mật mã và truy cập PostgreSQL
merchant/   Backend Merchant, phiên đăng nhập và giao diện
database/   Khởi tạo schema, tài khoản và quyền database
postman/    Collection và environment mẫu
data/       Dữ liệu đầu vào thử nghiệm
tests/      Kiểm thử Gateway và Merchant với kho dữ liệu giả lập
tools/      Kiểm tra dữ liệu, truy vấn bằng chứng và tạo collection
docs/       Hướng dẫn, bảng dữ liệu và ánh xạ kiểm soát
```

`tools/make_postman.py` tạo lại collection và environment mẫu, ghi đè các file JSON tương ứng. Sao lưu thay đổi và giá trị local trước khi sử dụng.

## Dừng và chạy lại

```bash
sudo docker compose stop
sudo docker compose start
```

Các lệnh trên giữ volume dữ liệu. Giữ `.env`, chứng thư và khóa tương ứng với volume để tiếp tục đọc được dữ liệu đã mã hóa.

## Phạm vi và giới hạn

- Mô hình tập trung vào thanh toán, tra cứu và hoàn tiền; chưa triển khai quản lý đơn hàng, checkout độc lập hoặc token cho thanh toán tiếp theo.
- Nonce chống phát lại chưa thay thế `Idempotency-Key`. Sau timeout, kiểm tra lịch sử trước khi gửi lại thanh toán hoặc hoàn tiền.
- Rate limiter lưu trạng thái trong một worker và được đặt lại khi tiến trình khởi động lại.
- Chuỗi HMAC chưa có checkpoint độc lập để phát hiện đầy đủ thao tác cắt đuôi nhật ký.
- Khóa được cấp qua biến môi trường; chưa triển khai HSM hoặc xoay khóa tự động.
- Kênh PostgreSQL nội bộ chưa cấu hình TLS.
- Phân vùng Docker và ánh xạ PCI DSS phục vụ đánh giá trong phạm vi mô hình, không phải chứng nhận tuân thủ.

Bộ test sử dụng mã Gateway/Merchant với kho dữ liệu giả lập trong bộ nhớ. Các test này không thay thế kiểm thử tích hợp Docker/PostgreSQL và Postman Desktop.

Kết quả thực nghiệm cần được ghi nhận từ lần chạy thực tế. Các cột `observed` trong bảng dữ liệu được dành cho mục đích này.

## Quản lý dữ liệu trong repository

Chỉ đưa mã nguồn, tài liệu và dữ liệu mẫu vào repository. Giữ các mục sau ở môi trường local:

- `.env`
- `certs/`
- Kết quả có thông tin nhạy cảm trong `result/`
- Bản sao database và dữ liệu riêng của môi trường triển khai

`.dockerignore` chỉ loại file khỏi Docker build context. Sử dụng `.gitignore` để kiểm soát file được Git theo dõi và kiểm tra lại nội dung trước khi commit.

## Nguồn gốc

Dự án là mô hình học tập, có sử dụng trợ lý AI hỗ trợ tổ chức mã nguồn và tài liệu. Đây không phải mã nguồn của một cổng thanh toán thương mại hoặc bản tái lập nguyên văn một công trình nghiên cứu.
