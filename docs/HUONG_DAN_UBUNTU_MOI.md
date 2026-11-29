# Hướng dẫn cài đặt và kiểm thử Payment Gateway trên Ubuntu mới

Bộ PGW Blue là bộ nguồn độc lập dành cho một Ubuntu mới. Giao diện màu xanh dương thực hiện thanh toán, tra cứu và hoàn tiền theo luồng curl cũ. Các ca kiểm thử API/bảo mật thực hiện riêng bằng Postman. Gateway sử dụng PostgreSQL trong container riêng; dữ liệu Baseline và Secured nằm trong hai database. Không cần lấy file, khóa hoặc dữ liệu từ lab cũ.

## 1 Chuẩn bị máy Ubuntu

Có thể dùng Ubuntu Desktop 22.04 LTS hoặc 24.04 LTS 64 bit. Cấu hình gợi ý cho máy ảo: 2 CPU, RAM 4 GB và ổ đĩa trống khoảng 25 GB. Các giá trị này phục vụ triển khai lab, không phải cấu hình đã benchmark. Chỉ cần một máy ảo. Đăng nhập tài khoản thông thường, ví dụ qanh; chỉ dùng sudo cho lệnh quản trị. Kiểm tra:

```bash
whoami
cat /etc/os-release
python3 --version
openssl version
```

Nếu whoami trả root, thoát phiên root trước khi khởi tạo môi trường. Có thể đặt hostname bằng lệnh dưới rồi mở lại Terminal; không cần đổi username:

```bash
sudo hostnamectl set-hostname pgw-lab
```

Chụp EV01: phiên bản hệ điều hành, Python, Docker/Compose sau khi cài xong. EV là mã nhận diện bằng chứng, không phải một phần mềm.

## 2 Cài Docker và công cụ hệ thống

Các lệnh sau theo cách cài từ kho apt chính thức của Docker, dành cho Ubuntu mới chưa có Docker. Nếu apt báo lỗi DNS/mạng, xử lý mạng trước rồi chạy lại bước đang lỗi; không tiếp tục giả định cài đặt đã thành công.

```bash
sudo apt update
sudo apt install -y ca-certificates curl python3 openssl unzip
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
```

Thêm nguồn gói cho đúng phiên bản Ubuntu đang dùng. Dán nguyên khối, gồm dòng EOF cuối:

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

Cài Docker Engine và Compose plugin rồi kiểm tra:

```bash
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
sudo systemctl start docker
docker --version
docker compose version
sudo docker run --rm hello-world
```

Không cần cài Node.js, FastAPI, cryptography hay PostgreSQL trên Ubuntu host. Các thư viện ứng dụng được cài trong image Python. Không cần venv trên host.

## 3 Giải nén bộ nguồn mới

Tải PGW_Blue_Ubuntu_Moi.zip vào Downloads trên Ubuntu. Bộ này là ZIP đầy đủ, không phải bản cập nhật chọn lọc. Nếu trình duyệt thêm hậu tố vào tên file, sửa lại đường dẫn lệnh tương ứng.

```bash
mkdir -p ~/pgw-lab
unzip ~/Downloads/PGW_Blue_Ubuntu_Moi.zip -d ~/pgw-lab
cd ~/pgw-lab/pgw-blue
```

Thư mục phải có compose.yaml, init_env.py, setup_tls.py và các thư mục gateway, merchant, database, tools, postman, tests, docs. Project Compose mặc định là pgw-blue. Tất cả các lệnh compose trong hướng dẫn này chạy từ thư mục trên. Không dùng lại tên project pgw-ui-v3 của bộ cũ.

## 4 Tạo mật khẩu khóa và chứng thư

Chỉ chạy hai lệnh sau một lần trong thư mục mới, không dùng sudo:

```bash
python3 init_env.py
python3 setup_tls.py
```

Mỗi lệnh thành công in Done. init_env.py tạo .env với quyền 600 và các mật khẩu/khóa ngẫu nhiên; setup_tls.py tạo CA và hai chứng thư riêng cho Merchant, Gateway. Cả hai từ chối ghi đè trạng thái đã có. Nếu lệnh trước đã thành công thì không chạy lại để sửa một lỗi ở bước sau.

Kiểm tra chuỗi và hostname:

```bash
openssl verify -CAfile certs/ca.crt \
  -verify_hostname localhost certs/merchant/server.crt
openssl verify -CAfile certs/ca.crt \
  -verify_hostname secured certs/gateway/server.crt
```

Kỳ vọng mỗi chứng thư trả OK. Chụp EV02. Không chụp hoặc chia sẻ .env, server.key, ca.key. CA private key nằm ở certs/authority và không được mount vào container ứng dụng.

Trong trình quản lý Files, mở thư mục pgw-blue, nhấn Ctrl+H để thấy .env. Ghi nhớ vị trí các biến UI_PASSWORD_M001, UI_PASSWORD_M002, PGADMIN_PASSWORD và DB_READER_PASSWORD. Đó là mật khẩu mới của bộ này; không dùng mật khẩu từ lab cũ.

## 5 Build image và khởi động năm service

Tải base image trước để phân biệt lỗi DNS của Docker daemon với lỗi pip lúc build:

```bash
sudo docker pull python:3.12-slim-bookworm
sudo docker pull postgres:17-bookworm
sudo docker pull dpage/pgadmin4:9
```

Build hai image từ thư mục gốc pgw-blue:

```bash
sudo docker build --network=host -f gateway/Dockerfile \
  -t pgw-blue-gateway:1 .
sudo docker build --network=host -f merchant/Dockerfile \
  -t pgw-blue-merchant:1 .
```

Chỉ tiếp tục khi cả hai build thành công. --network=host áp dụng lúc build để tải thư viện; mạng khi chạy vẫn theo Compose. Tùy chọn này không sửa lỗi Docker daemon không phân giải được auth.docker.io khi lấy metadata image.

```bash
sudo docker compose config --quiet
sudo docker compose up -d --no-build
sudo docker compose ps
```

Kỳ vọng có baseline, secured, merchant, postgres và pgadmin. PostgreSQL và hai Gateway có healthcheck. Hai Gateway dùng cùng image, khác MODE và database. Merchant không có thông tin đăng nhập PostgreSQL và không tham gia các mạng dữ liệu. Chụp EV03 sau khi service sẵn sàng; không dùng compose config không có --quiet để chụp vì có thể làm lộ secrets đã nội suy.

| Thành phần | Địa chỉ trên Ubuntu | Cổng container |
| --- | --- | --- |
| Giao diện Merchant | https://localhost:4000/merchant | 4000 |
| Baseline API | http://localhost:8000 | 8000 |
| Secured API | https://localhost:8443 | 8443 |
| pgAdmin | http://localhost | 80 |
| PostgreSQL | Không công bố cổng host | 5432 |

localhost ở đây là Ubuntu đang chạy Docker. Mở trình duyệt bên trong máy ảo. Không chuyển sang IP máy ảo hoặc trình duyệt Windows khi chưa điều chỉnh origin, chứng thư và cách công bố cổng.

## 6 Tin cậy CA và đăng nhập giao diện

Nhập certs/ca.crt vào kho CA tin cậy cho website của trình duyệt. Ví dụ trong Firefox, tìm mục Certificates trong Settings, mở View Certificates, chọn Authorities rồi Import. Chọn ca.crt của bộ pgw-blue mới và cho phép xác minh website. Không dùng một CA cũ cùng tên từ bộ lab trước. Tên mục có thể khác theo ngôn ngữ trình duyệt.

Mở https://localhost:4000/merchant. Dùng tài khoản M001 và mật khẩu UI_PASSWORD_M001 trong .env. M002 dùng UI_PASSWORD_M002. Sau đăng nhập, giao diện có hai mục: Thanh toán và Giao dịch. Chọn Secured rồi nhấn Kiểm tra kết nối; trên máy triển khai cần quan sát status ok, mode secured, storage postgresql. Chụp EV04: đăng nhập/giao diện và trạng thái kết nối, không để lộ mật khẩu.

Đây là giao diện điều khiển thực nghiệm cục bộ. M001/M002 là các danh tính gửi yêu cầu để thử kiểm soát Gateway. Backend Merchant chỉ giữ khóa M001/M002; khóa AUDITOR chỉ dùng ở Gateway và bộ request Postman; không mô tả giao diện này như mô hình phân quyền quản trị Merchant hoàn chỉnh của một sản phẩm thương mại.

## 7 Thực hiện luồng giống curl

Dùng các thẻ mẫu dưới đây, cùng tháng 12 và năm 2099. Không dùng thẻ thật. Các biểu tượng tên thẻ chỉ để nhận diện; nhập số thẻ trực tiếp, không cần chọn loại thẻ.

| Mẫu | Số thẻ công khai dùng trong lab | CVV | amount |
| --- | --- | --- | --- |
| Visa | 4111111111111111 | 123 | 100000 |
| Mastercard | 5555555555554444 | 123 | 250000 |
| Amex | 378282246310005 | 1234 | 50000 |

Tại Thanh toán, nhập một mẫu rồi nhấn Thanh toán. Trình duyệt gửi dữ liệu tới backend Merchant; backend giữ API key, thêm nonce/timestamp và gọi /pay của cấu hình đang chọn. Gateway quyết định kết quả, ghi PostgreSQL rồi trả phản hồi. Số thẻ/CVV trong form được xóa sau khi yêu cầu kết thúc.

Chụp EV05: kết quả Secured có transactionId, approved, token và masked_pan. Nhấn Xem chi tiết giao dịch để tra cứu đúng mã; chụp EV06. Nhấn Hoàn tiền giao dịch, xác nhận rồi kiểm tra chi tiết và danh sách cùng có refunded; chụp EV07. Làm tương tự với Baseline để có EV08. Muốn gửi thanh toán khác, nhập lại dữ liệu và nhấn Thanh toán; không có bước tạo đơn hay liên kết.

Số tiền giữ nguyên số nguyên của request curl. Quy ước hiển thị là USD nguyên: 100000 hiển thị $100,000.00, không tự nhân/chia 100. API chưa có trường currency hoặc quyết toán thực. Thời gian cạnh kết quả là thời gian lời gọi giao diện, không phải P95 hay benchmark mật mã. Không tự gửi lại thanh toán/refund sau timeout; kiểm tra lịch sử trước.

Màn hình nghiệp vụ luôn lọc PAN/CVV rõ khỏi phản hồi trước khi hiển thị. Baseline có thể để token/masked_pan là —. Việc màn hình nghiệp vụ không hiện PAN không chứng minh Baseline có masking; dùng phản hồi trực tiếp trong Postman và kiểm tra DB để đối chiếu.

## 8 Kiểm thử API bằng Postman

Web dành cho demo thanh toán, tra cứu và hoàn tiền. Postman gửi yêu cầu trực tiếp đến Baseline/Secured, tương tự curl cũ: tự chọn body JSON, API key, nonce và timestamp. Các giá trị bất thường không bị ràng buộc min/max của form web chặn trước. Không có mục Kiểm thử API trong giao diện Merchant.

### 8.1 Cài và chuẩn bị Postman

Tải Postman Desktop cho Linux từ https://www.postman.com/downloads/ rồi mở trong Ubuntu đang chạy Docker. Dùng bản desktop để gọi localhost trực tiếp. Trong Postman chọn Import, nhập cả ba tệp trong thư mục postman: PGW_Blue.postman_collection.json, baseline.postman_environment.json và secured.postman_environment.json. Collection có bảy thư mục với 33 request; đó là mẫu kiểm thử, chưa phải kết quả thực nghiệm.

Trong Settings, mở Certificates, bật CA certificates và chọn certs/ca.crt của bộ này. Giữ SSL certificate verification bật. Đây là CA để tin cậy chứng thư máy chủ; không thêm server.key như client certificate. Chứng thư chỉ hợp lệ cho các hostname đã khai báo, vì vậy giữ base_url https://localhost:8443 của Secured.

Chọn environment PGW Blue secured. Mở .env tại máy của bạn bằng trình soạn thảo và điền các giá trị local tương ứng trong Postman; không đưa chúng vào ảnh hoặc file xuất chia sẻ. Tên audit_key trong Postman là khóa API của vai trò AUDITOR, khác với khóa HMAC AUDIT_KEY của Gateway.

| Biến Postman | Giá trị lấy từ đâu | Mục đích |
| --- | --- | --- |
| api_key_m1 | KEY_M1 trong .env | M001 |
| api_key_m2 | KEY_M2 trong .env | M002 |
| audit_key | KEY_AUDIT trong .env | AUDITOR |

base_url và mode đã được đặt sẵn trong từng environment; merchant mặc định M001. Không nhập UI_PASSWORD_M001 thay cho API key. Mật khẩu giao diện xác thực phiên web, còn API key xác thực lời gọi Gateway. Baseline không yêu cầu API key. transaction_id và owner_transaction_id được script cập nhật sau yêu cầu tạo giao dịch thành công; không sao chép mã giữa hai environment.

Collection có pre-request script tự thêm X-Merchant-ID, X-API-Key khi dùng Secured, nonce mới và timestamp hiện tại. Các request thử thiếu/sai khóa, AUDITOR, Merchant M002 và replay ghi đè riêng các header cần kiểm chứng. Không tự xóa script này. Để thử JSON khác, nhân bản một request /pay và chỉnh Body → raw → JSON; phần Tests/Post-response của bản sao cần sửa kỳ vọng tương ứng.

### 8.2 Chạy từng nhóm và chụp bằng chứng

Chạy từng thư mục riêng bằng Collection Runner. Chọn thư mục → Run, chọn kiểu Functional/Local nếu có, chọn đúng environment. Tất cả thư mục dùng 1 iteration, riêng thư mục 06 dùng 30 iterations. Giữ delay 0 cho replay/rate. Đợi hơn 60 giây không gọi API bằng M001 trước mỗi nhóm để các phép thử không bị hạn mức của nhóm trước gây nhiễu. Không chạy toàn bộ collection một lượt: F01–F15 và các nhóm tiếp theo có thể dùng hết hạn mức trước ca đang cần quan sát.

01 Đầu vào F01–F15: chạy 1 iteration. Ba thẻ hợp lệ và các biến thể gồm PAN/CVV sai, số tiền bằng 0/âm/vượt ngưỡng, hết hạn, thiếu trường, sai kiểu, tháng 13, thuộc tính dư và chuỗi SQL trong PAN. Kỳ vọng nằm trong merchant/cases.json và docs/test_data.csv. Chụp EV09a/EV09b: F06 trên Baseline trả 200, Secured trả 422; thấy tên request, body, HTTP và response. Chuỗi SQL bị từ chối không tự chứng minh đã kiểm thử đầy đủ SQL injection.

02 Thanh toán → tra cứu → hoàn tiền: chạy năm request theo thứ tự, 1 iteration. B01 luôn tạo bằng M001 và lưu owner_transaction_id. B03 tra cứu, B04 hoàn tiền, B05 gửi lại hoàn tiền với nonce mới; kỳ vọng B05 trả 409 ở cả hai cấu hình do trạng thái đã refunded. Khi chạy lại nhóm, bắt đầu từ B01 để tạo giao dịch mới.

03 Xác thực: A01 thiếu key, A02 key sai, A03 AUDITOR thanh toán. Secured kỳ vọng 401, 401, 403; Baseline kỳ vọng 200 do không bật các kiểm soát này. Chụp EV10. Nếu A03 trả 401, kiểm tra đã nhập KEY_AUDIT vào audit_key chưa; không đổi kỳ vọng để bỏ qua cấu hình thiếu khóa.

04 Truy cập chéo Merchant: chạy cả bốn request theo thứ tự, 1 iteration. A00 tạo giao dịch mới bằng M001; A04/A05 dùng khóa M002 để tra cứu/hoàn tiền; A06 dùng M001 kiểm tra trạng thái sau yêu cầu. Secured kỳ vọng 200,403,403,200 và trạng thái approved. Baseline cho phép truy cập chéo nên A06 có trạng thái refunded. Script tự chọn danh tính, không cần đổi tài khoản web. Chụp EV11 gồm 403 và trạng thái sau yêu cầu. Giao dịch 404 hoặc giao dịch thuộc chính M002 không phải bằng chứng chặn truy cập chéo.

05 Replay 3 yêu cầu: chạy cả ba request R01.1–R01.3 theo thứ tự, 1 iteration. R01.1 tạo và lưu nonce/timestamp; cả ba dùng cùng cặp giá trị và Merchant M001. Hoàn thành trong 300 giây. Baseline kỳ vọng 200,200,200 với ba mã giao dịch khác nhau; Secured kỳ vọng 200,409,409 và chỉ một mã được tạo. Chụp EV12. Chạy lại từ R01.1 để tạo một đợt mới; không bấm R01.1 ba lần vì mỗi lần đó tạo nonce mới. Đây là kiểm tra chống replay, chưa phải Idempotency-Key theo đơn hàng.

06 Rate limiting: đợi hơn 60 giây không gọi bất kỳ API nào bằng M001, kể cả lịch sử trên web. Chỉ chọn thư mục 06, đặt Iterations = 30, delay = 0, chạy một request trong thư mục đó lặp 30 lần. Mỗi lần có nonce mới. Baseline kỳ vọng 30 HTTP 200; Secured kỳ vọng 20 HTTP 200 và 10 HTTP 429 trong cửa sổ sạch. Script kiểm tra tổng ở iteration cuối và yêu cầu đợt gửi hoàn thành dưới 60 giây. Chụp EV13: cấu hình số lần chạy và kết quả đủ 30 phản hồi. Nếu sai phân bố, ghi nhận điều kiện, kiểm tra cửa sổ/hạn mức và thời gian; không sửa bộ đếm để làm đẹp kết quả. Đây là kiểm thử giới hạn tần suất, không phải benchmark hiệu năng.

07 Audit: cần tạo ít nhất một giao dịch trước. L01 dùng AUDITOR xác minh chuỗi; L02 lấy bản ghi thật, sửa payload trên bản sao trong bộ nhớ rồi xác minh; không sửa audit gốc trong PostgreSQL. Secured kỳ vọng original.valid=true, modified_copy.valid=false, original_after.valid=true, skipped=false. Baseline trả 404 vì không có cơ chế này. Chụp EV14. Chuỗi chưa có checkpoint độc lập không đủ chứng minh phát hiện mọi thao tác cắt đuôi bởi đối thủ có quyền cao.

### 8.3 Lưu kết quả và đánh giá

Với mỗi nhóm, ghi cấu hình, ngày chạy, đầu vào, header cần kiểm chứng, HTTP/response và trạng thái sau yêu cầu. Dùng chức năng lưu response hoặc Export kết quả run nếu phiên bản Postman hỗ trợ, rồi lưu vào result; chụp màn hình để bổ sung bằng chứng. Không đưa các giá trị API key trong header vào ảnh báo cáo. Ghi kết quả quan sát vào các cột observed của docs/test_data.csv; không điền từ cột expected khi chưa chạy.

Tests/Post-response trong collection đưa ra assertion về HTTP và một số trạng thái. Màu xanh chỉ chứng minh assertion cụ thể khớp response, không xác nhận toàn bộ hệ thống an toàn hoặc đạt PCI DSS. Lỗi kết nối, TLS, cấu hình hoặc HTTP 429 gây nhiễu nhóm khác cần được ghi riêng, không coi là Gateway đã chặn đúng ca tấn công. Đối chiếu PostgreSQL để kiểm chứng tác động nghiệp vụ và dữ liệu được lưu.

## 9 Kiểm tra PostgreSQL và dữ liệu bảo mật

Mở http://localhost, đăng nhập pgAdmin bằng lab@example.com và PGADMIN_PASSWORD. Hai server Baseline/Secured được khai báo sẵn, host nội bộ postgres, cổng 5432, user pgw_reader. Khi được hỏi mật khẩu kết nối database, dùng DB_READER_PASSWORD; không dùng mật khẩu pgAdmin. Mở Query Tool trên đúng database và dùng các câu SELECT trong tools/evidence.sql.

Baseline có tx và cards chứa PAN/CVV rõ để đối chứng. Secured có tx, vault, nonces, audit; vault không có cột CVV. So sánh token/masked_pan với giao dịch vừa tạo. Chụp EV15a và EV15b. Các PAN/CVV được quan sát chỉ là mẫu công khai của lab. Không kết luận toàn hệ thống không có dữ liệu nhạy cảm chỉ từ một bảng hoặc một ảnh.

Kiểm tra mã hóa–giải mã khứ hồi và các chỉ số lưu trữ bằng công cụ hệ thống dưới đây. Lệnh không in PAN rõ hay khóa:

```bash
sudo docker compose exec baseline python3 -m tools.inspect_db
sudo docker compose exec secured python3 -m tools.inspect_db
```

Kỳ vọng Secured có encrypted_roundtrip_ok=true sau khi đã tạo giao dịch, cvv_column_absent=true, known_pan_absent_in_logical_rows=true và audit.valid=true. Các chỉ số giới hạn ở các hàng logic đã truy vấn; chưa kiểm tra WAL, bản sao lưu hoặc RAM. Không có dữ liệu thì roundtrip trả null, không coi đó là kiểm chứng thành công. Chụp EV16.

## 10 Công cụ và giới hạn của bộ mới

Terminal dùng cho cài đặt, Compose, chứng thư và kiểm tra hệ thống. Web dùng cho luồng thanh toán–tra cứu–hoàn tiền. Postman là công cụ chính để chạy các kịch bản API/bảo mật tại mục 8; pgAdmin dùng quan sát dữ liệu lưu trữ.

Bảng docs/control_test_map.csv liên kết kiểm soát, tham chiếu PCI DSS 4.0.1 và bằng chứng. Đây là ánh xạ trong phạm vi mô hình, không xác nhận tuân thủ trọn yêu cầu. Bộ xử lý chỉ đối chiếu danh sách thẻ thử, không nối ngân hàng; approved không phải cấp phép/quyết toán thực. Không triển khai HSM, xoay khóa tự động, token thanh toán lại hoặc Idempotency-Key. Bộ đếm rate nằm trong một worker và mất khi khởi động lại. Kênh PostgreSQL nội bộ chưa cấu hình TLS.

Các kiểm tra tự động và ảnh xem trước của trợ lý dùng mã Gateway/Merchant thật với SQL adapter giả lập trong bộ nhớ. Chúng không phải bằng chứng đã chạy Docker/PostgreSQL trên Ubuntu mới. Phải chụp lại và ghi số liệu thực trên máy mới. Không chuyển nguyên số lượng giao dịch/audit hoặc kết luận 9/12 từ bản SQLite cũ.

## 11 Dừng chạy tiếp và xử lý lỗi

```bash
sudo docker compose stop
sudo docker compose start
sudo docker compose ps
```

stop/start giữ volume. Giữ .env và certs cùng volume để đọc được dữ liệu mã hóa. Không xóa volume hoặc tạo lại khóa để sửa lỗi đăng nhập/giao diện. Nếu cần rebuild phần Merchant sau khi chủ động sửa HTML/CSS/JS, build lại image Merchant rồi chạy compose up -d --no-build --no-deps --force-recreate merchant.

Nếu image không tải được do lookup auth.docker.io, kiểm tra mạng/DNS Ubuntu và Docker daemon. Nếu pip báo Temporary failure in name resolution, kiểm tra DNS và kết nối pypi.org; --network=host ở bước build chỉ hỗ trợ phần RUN. Có thể dùng các lệnh chẩn đoán hệ thống:

```bash
ip route
resolvectl status
resolvectl query auth.docker.io
resolvectl query pypi.org
```

Nếu Origin không hợp lệ, mở đúng https://localhost:4000/merchant, tải lại trang và đăng nhập lại. Nếu port 80 đã bị chiếm, đổi riêng cổng host của pgAdmin, ví dụ 127.0.0.1:4444:80 rồi mở http://localhost:4444; các URL giữa container giữ nguyên. Nếu báo sai mật khẩu DB khi dùng volume cũ, kiểm tra đúng project/thư mục và .env; mật khẩu chỉ được khởi tạo khi volume PostgreSQL còn trống.

## 12 Tài liệu đối chiếu

Docker Engine trên Ubuntu: https://docs.docker.com/engine/install/ubuntu/
Docker Compose networking: https://docs.docker.com/compose/how-tos/networking/
Psycopg transactions: https://www.psycopg.org/psycopg3/docs/basic/transactions.html
Cryptography AESGCM: https://cryptography.io/en/latest/hazmat/primitives/aead/
Postman Collection Runner: https://learning.postman.com/docs/tests-and-scripts/running-collections/intro-to-collection-runs/
Postman CA certificates: https://learning.postman.com/docs/use/send-requests/authorization/certificates/
PCI DSS 4.0.1: bản PDF người dùng đã cung cấp. Các công cụ, thư viện và image phải được ghi nhận phiên bản thực tế sau khi cài; có thể lưu docker compose images vào result để đối chiếu lần chạy.
