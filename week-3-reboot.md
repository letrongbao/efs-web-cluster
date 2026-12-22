# Kiểm tra EFS sau khi khởi động lại từng máy

Mục tiêu là tải một ảnh duy nhất qua ALB, khởi động lại lần lượt A và B, rồi đọc lại chính ảnh đó từ cả hai máy sau mỗi lần. [check_reboot.py](check_reboot.py) chỉ tải ảnh lên ở bước `before`. Hai bước sau không gọi lệnh gắn ổ, khởi động dịch vụ hay ghi lại ảnh.

## Chuẩn bị

Trong CloudShell của Learner Lab, kiểm tra Account ID và Region `us-east-1`. Dùng [hướng dẫn dựng cụm](week-2.md) với template tạo từ mã mới. Stack `efs-web-cluster` cần có tag `Owner=letrongbao` và `Project=efs-web-cluster`. Chỉ cho phép địa chỉ kiểm thử /32 qua listener. Chờ đúng hai máy Healthy và Online trong Systems Manager.

Từ thư mục mã nguồn, nhập Account ID của lab đã đối chiếu và chọn thư mục mới cho mỗi lần thử.

```bash
read -rp 'Learner Lab Account ID: ' account
run="$HOME/efs-trial-$(date +%Y%m%d-%H%M%S)"
python3 check_reboot.py before --account "$account" --run "$run"
```

## Thử từng máy

1. Chỉ khi thấy `PASS before`, đối chiếu ID của A với Output `NodeA` trong CloudFormation. Trong EC2 chọn đúng máy A rồi chọn **Instance state → Reboot instance**. Giữ nguyên B.
2. Chờ A trở lại Online và hai target Healthy. Chạy `python3 check_reboot.py after-a --account "$account" --run "$run"`. Nếu A chưa đổi boot ID thì chờ và kiểm tra lại. Không reboot thêm để ép kết quả.
3. Chỉ khi thấy `PASS after-a`, làm tương tự với `NodeB`, rồi chạy `python3 check_reboot.py after-b --account "$account" --run "$run"`.

Mỗi bước đối chiếu hai ID EC2, EFS, cấu hình TLS trong fstab, mount NFSv4 tại `/srv/efs`, dịch vụ và HTTP health. Chỉ boot ID của máy vừa chọn được thay đổi. Mỗi lượt đọc qua ALB phải có đủ hai hostname và SHA-256 tính từ nội dung nhận về phải trùng với ảnh gốc. Nếu phải gắn lại ổ bằng tay, ghi nhận lần thử thất bại và giữ nhật ký để tìm nguyên nhân.

Lưu ảnh terminal có Account ID, Region, thời gian, kết quả từng bước và ba tệp JSON trong thư mục lần thử. Ghi giờ reboot để so với CloudWatch. Kiểm tra dữ liệu trước khi chia sẻ. Không đưa thông tin xác thực lên GitHub.

## Kiểm tra cục bộ

`python3 -m unittest -v test_reboot` mô phỏng các lần đổi boot ID và phản hồi HTTP. Kết quả mô phỏng chỉ kiểm tra cách đối chiếu. Cần chạy đủ ba bước trên Learner Lab để kết luận về cụm thật.
