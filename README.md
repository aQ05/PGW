# PGW Blue

Mô hình Payment Gateway phục vụ thực nghiệm bảo mật, so sánh hai cấu hình **Baseline** và **Secured** trên cùng luồng thanh toán, tra cứu và hoàn tiền.

> Chỉ sử dụng thẻ mẫu và bộ xử lý giả lập. Hệ thống không kết nối ngân hàng hoặc chuyển tiền thật.

## Chức năng

- Đăng nhập Merchant M001/M002.
- Thanh toán, xem giao dịch và hoàn tiền toàn phần.
- Kiểm thử API bằng Postman, kiểm tra dữ liệu bằng pgAdmin.
- Secured bổ sung HTTPS, API key, phân quyền Merchant, mã hóa PAN, chống phát lại, giới hạn tần suất và xác minh nhật ký HMAC.

Baseline cố ý giữ một số điểm yếu để đối chứng, bao gồm lưu PAN/CVV dạng rõ.

## Công nghệ

Python, FastAPI, PostgreSQL và Docker Compose. Hệ thống gồm năm service: `merchant`, `baseline`, `secured`, `postgres`, `pgadmin`.

## Khởi động

Yêu cầu Ubuntu, Python 3, OpenSSL, Docker Engine và Docker Compose.

Trong thư mục chứa `compose.yaml`, khởi tạo lần đầu bằng tài khoản thông thường:

```bash
python3 init_env.py
python3 setup_tls.py
```

Build và chạy:

```bash
sudo docker build --network=host -f gateway/Dockerfile -t pgw-blue-gateway:1 .
sudo docker build --network=host -f merchant/Dockerfile -t pgw-blue-merchant:1 .
sudo docker compose up -d --no-build
sudo docker compose ps
```

Nhập `certs/ca.crt` vào kho CA tin cậy của trình duyệt và Postman.

| Thành phần | Địa chỉ |
| --- | --- |
| Merchant | https://localhost:4000/merchant |
| Baseline API | http://localhost:8000 |
| Secured API | https://localhost:8443 |
| pgAdmin | http://localhost |

Truy cập từ Ubuntu chạy Docker. Đăng nhập Merchant bằng `M001` hoặc `M002`; mật khẩu tương ứng nằm trong `.env`.

## Kiểm thử

Import collection và hai environment trong `postman/`. Chạy từng nhóm riêng: nhóm rate limiting dùng **30 iterations**, các nhóm khác dùng **1 iteration**. Trước mỗi nhóm Secured, ngừng gọi API bằng M001 hơn 60 giây.

Xem [hướng dẫn cài đặt và kiểm thử](docs/HUONG_DAN_UBUNTU_MOI.md) để biết cách cấu hình khóa, sử dụng thẻ mẫu và đối chiếu database.

## Lưu ý

- Không đưa `.env`, `certs/` hoặc kết quả chứa thông tin nhạy cảm lên GitHub.
- Số tiền tính theo USD nguyên: `100` là 100 USD.
- Sau timeout, kiểm tra lịch sử trước khi gửi lại; hệ thống chưa có `Idempotency-Key`.
- Các test dùng database giả lập không thay thế kiểm thử PostgreSQL thực tế.
- Mô hình phục vụ học tập, chưa dành cho vận hành thương mại hoặc chứng nhận tuân thủ PCI DSS.
