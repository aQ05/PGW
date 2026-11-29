# PGW Blue

Bộ nguồn độc lập cho Ubuntu mới, giao diện xanh dương. Sau đăng nhập, web chỉ có hai mục: **Thanh toán** và **Giao dịch** (danh sách, tra cứu, hoàn tiền). Luồng nghiệp vụ dùng đúng các endpoint như curl: POST /pay, GET /transactions, GET /transactions/{id}, POST /refund/{id}.

**Postman là công cụ chính chạy các kịch bản API/bảo mật.** Không có màn hình chạy test, editor JSON hoặc endpoint /api/test/* trong Merchant. Collection gồm 33 request trong bảy thư mục: F01–F15, nghiệp vụ, xác thực, truy cập chéo Merchant, replay, rate limiting và audit. Chạy từng thư mục riêng, đợi hơn 60 giây không gọi API M001 trước mỗi nhóm; riêng rate chạy 30 iterations, các nhóm khác 1 iteration. Đọc chi tiết mục 8 trong docs/HUONG_DAN_UBUNTU_MOI.md.

Khởi tạo trong thư mục mới bằng tài khoản Ubuntu thường, sau khi cài Docker:

```bash
python3 init_env.py
python3 setup_tls.py
sudo docker build --network=host -f gateway/Dockerfile -t pgw-blue-gateway:1 .
sudo docker build --network=host -f merchant/Dockerfile -t pgw-blue-merchant:1 .
sudo docker compose up -d --no-build
```

Merchant: https://localhost:4000/merchant. Baseline: http://localhost:8000. Secured: https://localhost:8443. pgAdmin: http://localhost. Project Compose pgw-blue gồm năm service; PostgreSQL container có hai database với tài khoản ứng dụng riêng, không dùng SQLite. Import certs/ca.crt vào trình duyệt và Postman, giữ xác minh chứng thư TLS.

M001/M002 điều khiển phiên web; mật khẩu UI_PASSWORD_M001/M002 nằm trong .env mới tạo. Backend Merchant giữ KEY_M1/M2; không nhận khóa AUDITOR. Postman dùng api_key_m1 = KEY_M1, api_key_m2 = KEY_M2, audit_key = KEY_AUDIT. audit_key này không phải AUDIT_KEY dùng HMAC. Không nhầm mật khẩu web với API key.

Web luôn lọc PAN/CVV rõ từ response, kể cả Baseline. Vì vậy dùng response trực tiếp của Postman và pgAdmin để chứng minh điểm yếu Baseline; không dùng riêng giao diện che dữ liệu để kết luận Gateway đã masking. Chỉ sử dụng số thẻ mẫu công khai. Không nhập thẻ thật.

Không có tạo đơn, checkout link, catalog, tài khoản khách hàng, dashboard tuân thủ hay benchmark P95. Số tiền nguyên hiển thị USD theo quy ước lab, không chuyển đổi cent. Mock Processor chỉ đối chiếu danh sách thẻ, không cấp phép hay quyết toán thật.

gateway/main.py điều phối HTTP/xác thực/nonce/audit; domain.py giữ nghiệp vụ; security.py chứa AES-GCM/HMAC/rate limiter; storage.py truy vấn PostgreSQL. merchant/main.py quản lý phiên/CSRF và chuyển tiếp nghiệp vụ; transport.py giới hạn đích, thêm header và lọc response. merchant/cases.json đặc tả 15 đầu vào; data/*.json giữ tên file quen thuộc từ curl. tools/make_postman.py tái tạo collection/environment mẫu (sẽ đặt lại các file JSON, không chạy trên bản đã điền secrets cần giữ). docs có hướng dẫn, bảng dữ liệu và ánh xạ kiểm soát; observed để trống đến khi thực nghiệm.

Một lời gọi nghiệp vụ dùng transaction PostgreSQL cho nonce, dữ liệu và audit. Refund khóa hàng và trả 409 nếu đã hoàn. Chưa có Idempotency-Key chung hoặc tự retry sau timeout. Rate limiter nằm trong một worker. Chuỗi HMAC không có checkpoint bên ngoài; không kết luận phát hiện mọi kiểu cắt đuôi. Khóa ở biến môi trường; chưa có HSM/rotation. Kênh PostgreSQL nội bộ chưa TLS. Phân vùng Docker chỉ là mô phỏng; ánh xạ PCI DSS không phải chứng nhận tuân thủ.

Kiểm tra khi chuẩn bị: 42 tests Gateway/Merchant đạt; trình duyệt kiểm tra hai menu, thanh toán/tra cứu/hoàn tiền, ba thẻ mẫu, hai cấu hình, desktop/mobile và từ chối tra cứu chéo. Các script xuất sang Postman được kiểm tra với 124 lời gọi/148 assertion bằng trình thực thi mô phỏng pm. Các kiểm tra dùng mã Gateway/Merchant thật và SQL adapter kiểm thử trong bộ nhớ, không phải PostgreSQL. Chưa chạy Postman Desktop hoặc Docker/PostgreSQL thực tế trong môi trường chuẩn bị; cần chạy lại trên Ubuntu và lưu bằng chứng. MemoryStore trong tests không phải một lựa chọn storage của container.

Bộ nguồn không chứa .env, private key, chứng thư sinh ra hoặc kết quả thực nghiệm giả. Script khởi tạo từ chối ghi đè. Giữ secrets cùng volume qua các lần chạy. Mã được trợ lý AI tổ chức lại theo luồng và kiểm soát đồ án đã thống nhất, không phải mã thương mại Stripe hoặc bản tái lập nguyên văn một bài báo.
