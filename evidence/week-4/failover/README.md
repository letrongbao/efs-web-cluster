# Khi tắt máy A, máy B có nhận và trả ảnh được không?

Lê Trọng Bảo · 22110106 · 29/12/2026 · AWS Learner Lab · `us-east-1`

**Có.** Khi EC2 A đã dừng, em đọc lại ảnh cũ qua ALB rồi tải thêm một ảnh khác. B nhận ảnh mới và trả đúng nội dung cả ba lần đọc. Sau khi bật A lên, em chỉ gửi yêu cầu đọc. A trả về đúng ảnh đã tải trong lúc máy này tắt.

## Lần dựng cụm và lỗi trên máy B

Em dùng lại [mạng tuần 1](../06-network.jpg) và tạo stack ứng dụng theo [hướng dẫn triển khai](../../../week-2.md). Listener ALB chỉ chuyển tiếp yêu cầu từ địa chỉ CloudShell /32. Hai máy chạy Amazon Linux 2023 ở hai vùng sẵn sàng, dùng chung EFS `fs-0c88ab7f016145c2e`.

Lúc 10:25:50, CloudFormation đã báo `CREATE_COMPLETE` nhưng [B vẫn Unhealthy](../08-b-unhealthy.jpg). Kiểm tra [nhật ký cloud-init](../09-dns-timeout.jpg) thấy máy đã thử phân giải DNS của EFS 30 lần rồi dừng, trước bước tạo dịch vụ `efsweb`. Vì vậy em chưa tắt A.

Khi DNS trên B trả về đúng IP mount target `10.42.2.211`, em chạy lại tập lệnh khởi tạo trên B qua Systems Manager, bỏ dòng thêm cấu hình vào `/etc/fstab` vì dòng đó đã có. Lần kiểm tra ngay khi dịch vụ vừa bật chưa kết nối được cổng 8080. Lúc 10:27:25, [B trả HTTP 200](../10-health-b.jpg) nhưng ALB vẫn ghi Unhealthy lúc 10:27:27. Đến 10:27:37, [cả hai target đã Healthy](status.txt).

Đây là lần khôi phục thủ công trên B. Khi dựng cụm cho buổi demo, cần kiểm tra cả hai target trước khi bắt đầu.

## Kết quả trên AWS

Giờ trong bảng là giờ Việt Nam. Ảnh và nhật ký ghi UTC. Mỗi lượt GET tính lại SHA-256 từ dữ liệu nhận về, đối chiếu với ảnh gốc và trường `X-SHA256`. Tên máy trong `X-Node` được so với hostname lấy qua Systems Manager.

| Giờ | Trạng thái và kết quả | Minh chứng |
|---|---|---|
| 10:27:38–10:27:41 | Cả hai Healthy. B nhận ảnh thứ nhất. A và B cùng đọc được, tổng cộng 3 lượt GET trùng SHA-256. | [Ảnh](../11-before.jpg) · [HTTP](before.txt) · [EC2 và ALB](before.json) |
| 10:28:30–10:28:32 | A là `stopped` và ALB ghi `unused`. B đọc ảnh cũ, nhận ảnh mới với HTTP 201 rồi trả HTTP 200 cả 3 lần đọc ảnh mới. | [Ảnh](../12-a-stopped.jpg) · [HTTP](a-stopped.txt) · [EC2 và ALB](a-stopped.json) |
| 10:29:37–10:29:41 | Hai máy Healthy trở lại. Cả hai cùng đọc được từng ảnh, 7 lượt GET đều khớp. Chỉ boot ID của A thay đổi. | [Ảnh](../13-restored.jpg) · [HTTP](restored.txt) · [EC2 và ALB](restored.json) |

Hai ảnh PNG có cùng điểm ảnh và khác trường chú thích để tạo hai tên tệp khác nhau trên EFS. Ảnh ban đầu có SHA-256 bắt đầu bằng `c71b9c9b`, ảnh tải khi A dừng bắt đầu bằng `cdb13ccd`. Tổng cộng có 2 POST và 14 GET thành công trong ba lần đo. Giữa các lần đo không có luồng yêu cầu liên tục, nên chưa thể kết luận dịch vụ hoàn toàn không gián đoạn khi A chuyển trạng thái.

## Dọn cụm

CloudFormation bắt đầu xóa `efs-web-cluster` lúc 10:31:50 và báo `DELETE_COMPLETE` lúc 10:32:58 ngày 29/12. [Ảnh chụp sau khi xóa](../14-delete-complete.jpg) và [nhật ký sự kiện](cleanup.txt) ghi nhận cả hai EC2, ALB, hai mount target và EFS đều đã được xóa. Mạng `efs-web-network` vẫn ở trạng thái `CREATE_COMPLETE` để dùng cho buổi demo.

## Cách chạy lại

Từ thư mục gốc repo trong CloudShell, dùng [check_failover.py](../../../check_failover.py) với cùng một ARN và thư mục kết quả trong suốt lần thử. Script kiểm tra trạng thái và gửi yêu cầu qua ALB. Người thực hiện chủ động dừng và bật máy.

```bash
arn=$(aws cloudformation describe-stacks --region us-east-1 --stack-name efs-web-cluster --query 'Stacks[0].StackId' --output text)
run=$(mktemp -d)
python3 check_failover.py before --stack-id "$arn" --run "$run"
```

1. Sau `PASS before`, đối chiếu `NodeA` trong Outputs với ID trong nhật ký. Dùng **Stop instance** trên A. Chờ A dừng hẳn và B vẫn Healthy rồi chạy `python3 check_failover.py a-stopped --stack-id "$arn" --run "$run"`.
2. Bật lại đúng A, kể cả khi bước thử trên B gặp lỗi. Khi cả hai Healthy và Online, chạy `python3 check_failover.py restored --stack-id "$arn" --run "$run"`. Bước cuối chỉ đọc lại hai ảnh.
3. Lưu kết quả và ảnh chụp trước khi dọn cụm. Kiểm tra lại trạng thái xóa bằng ARN của lần triển khai.

## Kiểm thử cục bộ

Lệnh `python3 -m unittest -v test_cluster test_reboot test_failover` chạy 10 + 6 + 2 kiểm thử, [18/18 đạt](../07-tests.jpg) trong [nhật ký CloudShell](unit.log). Hai [kiểm thử mới](../../../test_failover.py) kiểm tra điều kiện dừng A và đọc ảnh khi máy quay lại, kể cả khi dữ liệu sai hoặc chỉ nhận được phản hồi từ một máy.

Em dùng Codex hỗ trợ viết và chạy phép thử, thao tác CloudShell, xử lý lỗi DNS, đối chiếu kết quả và soạn nhật ký.
