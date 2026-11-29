# Hướng dẫn cài đặt và kiểm thử PGW Blue

PGW Blue mô phỏng thanh toán, tra cứu và hoàn tiền bằng thẻ mẫu. Hệ thống có hai cấu hình Baseline và Secured để so sánh các kiểm soát bảo mật.

Chỉ dùng dữ liệu thử nghiệm. Hệ thống không kết nối ngân hàng và không chuyển tiền thật.

## 1. Chuẩn bị

Môi trường đề xuất:

- Ubuntu Desktop 22.04 hoặc 24.04 LTS, 64 bit.
- Nếu dùng máy ảo: 2 CPU, RAM 4 GB và khoảng 25 GB dung lượng trống.
- Python 3, OpenSSL, Docker Engine và Docker Compose.
- Trình duyệt và Postman Desktop chạy trên Ubuntu.

Các lệnh dưới đây thực hiện trong Ubuntu. Dùng tài khoản thông thường; chỉ thêm `sudo` ở những lệnh có ghi.

### Cài Docker

Nếu đã có Docker và Docker Compose, chuyển sang mục 2.

```bash
sudo apt update
sudo apt install -y ca-certificates curl python3 openssl unzip

sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
```

Thêm kho gói Docker:

```bash
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
```

Cài đặt và kiểm tra:

```bash
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin

sudo systemctl start docker
docker --version
docker compose version
sudo docker run --rm hello-world
```

Thư viện Python của ứng dụng và PostgreSQL được cài trong container, không cần cài riêng trên máy host.

## 2. Mở thư mục dự án

Nếu tải từ GitHub, chọn **Code → Download ZIP**, giải nén rồi mở Terminal trong thư mục chứa `compose.yaml`.

Thư mục này phải có:

```text
README.md
compose.yaml
init_env.py
setup_tls.py
gateway/
merchant/
database/
data/
postman/
tests/
tools/
docs/
```

Các lệnh ở những mục tiếp theo đều chạy tại đây.

## 3. Tạo cấu hình và chứng thư

Chạy hai lệnh sau một lần, không dùng `sudo`:

```bash
python3 init_env.py
python3 setup_tls.py
```

- `init_env.py` tạo `.env`, chứa mật khẩu và khóa ngẫu nhiên.
- `setup_tls.py` tạo CA cục bộ và chứng thư cho Merchant, Gateway.

Hai script không ghi đè cấu hình đã có. Nếu một bước đã thành công, không cần chạy lại bước đó.

Kiểm tra chứng thư:

```bash
openssl verify -CAfile certs/ca.crt \
  -verify_hostname localhost certs/merchant/server.crt

openssl verify -CAfile certs/ca.crt \
  -verify_hostname secured certs/gateway/server.crt
```

Cả hai lệnh cần trả về `OK`.

Giữ `.env` và thư mục `certs/` ở máy triển khai, không đưa lên GitHub.

## 4. Build và khởi động

Build hai image:

```bash
sudo docker build --network=host \
  -f gateway/Dockerfile \
  -t pgw-blue-gateway:1 .

sudo docker build --network=host \
  -f merchant/Dockerfile \
  -t pgw-blue-merchant:1 .
```

Khi cả hai bước thành công, chạy:

```bash
sudo docker compose config --quiet
sudo docker compose up -d --no-build
sudo docker compose ps
```

Hệ thống gồm năm service:

| Service | Vai trò |
| --- | --- |
| `merchant` | Giao diện và backend Merchant |
| `baseline` | Gateway đối chứng |
| `secured` | Gateway có kiểm soát bảo mật bổ sung |
| `postgres` | Cơ sở dữ liệu |
| `pgadmin` | Công cụ xem và truy vấn dữ liệu |

Chờ `postgres`, `baseline` và `secured` có trạng thái `healthy`.

Kiểm tra kết nối:

```bash
curl http://localhost:8000/health

curl --cacert certs/ca.crt \
  https://localhost:8443/health
```

Kết quả cần có `status: ok`, `mode` tương ứng và `storage: postgresql`.

## 5. Truy cập hệ thống

| Thành phần | Địa chỉ |
| --- | --- |
| Merchant | https://localhost:4000/merchant |
| Baseline API | http://localhost:8000 |
| Secured API | https://localhost:8443 |
| pgAdmin | http://localhost |

Mở các địa chỉ trên bằng trình duyệt trong Ubuntu đang chạy Docker. Các cổng hiện chỉ cho phép truy cập từ máy này.

### Tin cậy chứng thư

Nhập `certs/ca.crt` vào kho CA tin cậy của trình duyệt.

Với Firefox, mở:

**Settings → Certificates → View Certificates → Authorities → Import**

Chọn `ca.crt` và cho phép xác minh website.

### Tài khoản

Mật khẩu và khóa nằm trong `.env`. Trong trình quản lý file Ubuntu, nhấn `Ctrl+H` để thấy file này.

| Mục đích | Tài khoản | Giá trị trong `.env` |
| --- | --- | --- |
| Đăng nhập Merchant | `M001` | `UI_PASSWORD_M001` |
| Đăng nhập Merchant | `M002` | `UI_PASSWORD_M002` |
| Đăng nhập pgAdmin | `lab@example.com` | `PGADMIN_PASSWORD` |
| Đọc database | `pgw_reader` | `DB_READER_PASSWORD` |
| Gọi API bằng M001 | API key | `KEY_M1` |
| Gọi API bằng M002 | API key | `KEY_M2` |
| Gọi API kiểm toán | API key | `KEY_AUDIT` |

`KEY_AUDIT` là API key của AUDITOR. `AUDIT_KEY` là khóa HMAC dùng cho nhật ký; không nhập khóa này vào Postman.

## 6. Thử luồng thanh toán

Đăng nhập Merchant bằng M001, chọn Secured và nhấn **Kiểm tra kết nối**.

Dùng một trong các thẻ mẫu sau, với tháng `12`, năm `2099`:

| Loại thẻ | Số thẻ | CVV |
| --- | --- | --- |
| Visa | `4111111111111111` | `123` |
| Mastercard | `5555555555554444` | `123` |
| Amex | `378282246310005` | `1234` |

Thực hiện lần lượt:

1. Nhập số tiền và thông tin thẻ, nhấn **Thanh toán**.
2. Ghi lại mã giao dịch.
3. Chọn **Xem chi tiết giao dịch**.
4. Chọn **Hoàn tiền giao dịch** và xác nhận.
5. Kiểm tra trạng thái đã chuyển từ `approved` sang `refunded`.

Chuyển sang Baseline và tạo giao dịch mới để đối chiếu.

Lưu ý:

- Số tiền tính theo USD nguyên: nhập `100` là 100 USD; nhập `100000` là 100.000 USD.
- Trạng thái thanh toán và hoàn tiền chỉ có ý nghĩa trong mô hình.
- Sau lỗi timeout, kiểm tra lịch sử trước khi gửi lại để tránh tạo giao dịch trùng.
- Giao diện lọc PAN/CVV ở cả hai cấu hình. Muốn so sánh dữ liệu Gateway trả về, dùng Postman.

## 7. Kiểm thử bằng Postman

### Thiết lập

Cài [Postman Desktop](https://www.postman.com/downloads/) trên Ubuntu.

Import ba file trong `postman/`:

```text
PGW_Blue.postman_collection.json
baseline.postman_environment.json
secured.postman_environment.json
```

Trong **Settings → Certificates**, bật CA certificates và chọn `certs/ca.crt`. Giữ **SSL certificate verification** bật.

Chọn environment cần chạy và điền:

| Biến Postman | Giá trị lấy từ `.env` |
| --- | --- |
| `api_key_m1` | `KEY_M1` |
| `api_key_m2` | `KEY_M2` |
| `audit_key` | `KEY_AUDIT` |

Các biến `base_url` và `mode` đã có sẵn. Script tự tạo header, nonce, timestamp và lưu mã giao dịch cho các request tiếp theo.

### Cách chạy

Chạy riêng từng thư mục bằng Collection Runner trên cả Baseline và Secured.

| Nhóm | Số iterations | Nội dung |
| --- | --- | --- |
| 01 | 1 | Kiểm tra đầu vào F01–F15 |
| 02 | 1 | Thanh toán, tra cứu và hoàn tiền |
| 03 | 1 | API key và quyền AUDITOR |
| 04 | 1 | Truy cập chéo Merchant |
| 05 | 1 | Gửi lại cùng yêu cầu |
| 06 | 30 | Giới hạn tần suất, đặt delay bằng 0 |
| 07 | 1 | Xác minh nhật ký |

Trước mỗi nhóm Secured, ngừng gọi API bằng M001 hơn 60 giây. Không thao tác thanh toán hoặc lịch sử trên web trong lúc chạy vì các lời gọi này cũng dùng hạn mức.

Các nhóm có nhiều request phải chạy theo thứ tự đã sắp xếp.

### Kết quả cần đối chiếu

| Phép thử | Baseline | Secured |
| --- | --- | --- |
| F06 — CVV hai chữ số | `200` | `422` |
| A01 — Thiếu API key | `200` | `401` |
| A02 — API key sai | `200` | `401` |
| A03 — AUDITOR thanh toán | `200` | `403` |
| M002 xem/hoàn giao dịch của M001 | Cho phép | `403`, giao dịch không đổi |
| Ba yêu cầu cùng nonce | `200, 200, 200` | `200, 409, 409` |
| 30 yêu cầu trong cửa sổ sạch | 30 phản hồi `200` | 20 phản hồi `200`, 10 phản hồi `429` |
| Hoàn tiền lần hai với nonce mới | `409` | `409` |
| Xác minh audit | `404` | Chuỗi hợp lệ; phát hiện bản sao bị sửa |

Đối với replay, chạy đủ R01.1–R01.3 trong 300 giây. Bấm R01.1 nhiều lần sẽ tạo nonce mới, không kiểm tra được việc dùng lại nonce.

Đối với audit, tạo ít nhất một giao dịch Secured trước khi chạy. L02 chỉ sửa bản sao trong bộ nhớ; nhật ký gốc được giữ nguyên.

### Lưu kết quả

Lưu phản hồi, kết quả Runner và ảnh cần thiết trong `result/`. Ghi kết quả thực tế vào cột `observed` của `docs/test_data.csv`.

Mỗi phép thử nên có:

- Cấu hình và thời điểm chạy.
- Đầu vào, mã HTTP và nội dung phản hồi.
- Mã giao dịch và trạng thái dữ liệu liên quan.

Không đưa API key hoặc mật khẩu vào ảnh chia sẻ. Phân biệt lỗi kết nối, sai cấu hình và kết quả từ chối đúng của Gateway.

## 8. Kiểm tra database

Mở pgAdmin và đăng nhập bằng tài khoản ở mục 5.

Hai kết nối Baseline/Secured dùng:

| Thuộc tính | Giá trị |
| --- | --- |
| Host | `postgres` |
| Port | `5432` |
| Username | `pgw_reader` |
| Password | Giá trị `DB_READER_PASSWORD` |

Mở Query Tool trên đúng database:

| Database | Bảng chính |
| --- | --- |
| `pgw_baseline` | `tx`, `cards` |
| `pgw_secured` | `tx`, `vault`, `nonces`, `audit` |

Dùng các truy vấn trong `tools/evidence.sql`. Đối chiếu mã giao dịch với phản hồi API để xác nhận đúng dữ liệu cần kiểm tra.

Chạy thêm công cụ kiểm tra lưu trữ:

```bash
sudo docker compose exec baseline \
  python3 -m tools.inspect_db

sudo docker compose exec secured \
  python3 -m tools.inspect_db
```

Sau khi tạo giao dịch Secured, kiểm tra:

```text
encrypted_roundtrip_ok = true
cvv_column_absent = true
known_pan_absent_in_logical_rows = true
audit.valid = true
```

Nếu `encrypted_roundtrip_ok` là `null`, chưa có dữ liệu để kiểm chứng.

Công cụ kiểm tra các hàng dữ liệu đã truy vấn, không quét toàn bộ RAM, WAL hoặc bản sao lưu.

## 9. Dừng và chạy lại

Dừng dịch vụ:

```bash
sudo docker compose stop
```

Chạy lại:

```bash
sudo docker compose up -d --no-build
sudo docker compose ps
```

Giữ `.env`, chứng thư, khóa và volume tương ứng để tiếp tục đọc được dữ liệu đã mã hóa. Không dùng `docker compose down -v` nếu cần giữ dữ liệu.

## 10. Xử lý lỗi thường gặp

| Lỗi | Cách kiểm tra |
| --- | --- |
| Không tải được image hoặc thư viện | Kiểm tra mạng và DNS của Ubuntu, Docker |
| Lỗi chứng thư | Kiểm tra đúng CA, hostname và thời gian hệ thống |
| Origin không hợp lệ | Mở đúng `https://localhost:4000/merchant`, tải lại và đăng nhập |
| `429` ở nhóm không thử rate limiting | Ngừng gọi API M001 hơn 60 giây rồi chạy lại |
| A03 trả `401` | Kiểm tra `audit_key` đã dùng đúng `KEY_AUDIT` |
| Sai mật khẩu database | Đối chiếu `.env`; thay giá trị trong file không tự đổi mật khẩu của volume cũ |
| Không thấy bảng dữ liệu | Kiểm tra đã mở đúng `pgw_baseline` hoặc `pgw_secured` |
| Cổng 80 bị chiếm | Đổi cổng host pgAdmin, chẳng hạn `127.0.0.1:4444:80` |

Xem log:

```bash
sudo docker compose logs --tail=100 \
  postgres baseline secured merchant
```

Không chia sẻ bản cấu hình đã nội suy nếu có chứa mật khẩu hoặc khóa.

## 11. Phạm vi kết quả

Bộ test tự động dùng kho dữ liệu giả lập trong bộ nhớ. Cần chạy riêng trên Docker/PostgreSQL để kiểm chứng việc triển khai thực tế.

Khi viết báo cáo:

- Dùng số liệu của chính lần chạy đang đánh giá.
- Đối chiếu cả phản hồi API và trạng thái database.
- Không coi thử nghiệm rate limiting là benchmark hiệu năng.
- Không coi một chuỗi SQL bị từ chối là bằng chứng đã kiểm thử đầy đủ SQL injection.
- Không suy ra tuân thủ PCI DSS từ số lượng test đạt.

Bảng `docs/control_test_map.csv` liên kết các kiểm soát với yêu cầu tham chiếu và bằng chứng trong phạm vi mô hình.
