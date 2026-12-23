# Tuần 3 · Kiểm tra EFS sau khi khởi động lại từng EC2

Lê Trọng Bảo · 22110106 · AWS Academy Learner Lab · 22/12/2026 · us-east-1

Em muốn kiểm tra xem sau khi khởi động lại, hai máy có tự gắn EFS và đọc được ảnh cũ hay phải gắn lại bằng tay như lúc xử lý lỗi tuần 2. Em dùng [mã kiểm tra 9e3852f](https://github.com/letrongbao/efs-web-cluster/commit/9e3852f383960903b00436e0ad107cbddf5d8ec5) với stack `efs-web-cluster` dựng lại trên mạng tuần 1.

Ảnh PNG 1×1 chỉ được tải lên một lần qua ALB trước khi reboot. Máy A nhận ảnh, máy B đọc chéo thành công. Sau mỗi lần reboot, công cụ chỉ đọc lại ảnh và tính SHA-256 từ dữ liệu tải về. Cả hai máy đều dùng EFS `fs-0b01a92f0b88afc04` tại `/srv/efs` qua NFSv4, với tùy chọn TLS trong `/etc/fstab`.

## Kết quả theo giờ Việt Nam (UTC+7)

| Lần kiểm tra | Giờ bắt đầu | Boot ID máy A (8 ký tự đầu) | Boot ID máy B (8 ký tự đầu) | ALB | Kiểm tra ảnh qua hai máy |
|---|---|---|---|---|---|
| [Trước reboot](03-before.jpg) | 16:14:21 | 7c3b11e2 | 124390a9 | 2/2 Healthy | 2/2 khớp |
| [Sau reboot A](06-after-A.jpg) | 16:15:43 | 8cfeb827 | 124390a9 | 2/2 Healthy | 2/2 khớp |
| [Sau reboot B](09-after-B.jpg) | 16:16:59 | 8cfeb827 | 9fa9ee73 | 2/2 Healthy | 2/2 khớp |

SHA-256 của ảnh gốc và cả sáu lượt GET kiểm tra đều là `431ced6916a2a21a156e38701afe55bbd7f88969fbbfc56d7fe099d47f265460`.

- [Reboot A](04-reboot-A.jpg) lúc 16:14:42. [Nhật ký A](05-mount-A.jpg) ghi nhận systemd gắn EFS và chạy dịch vụ lúc 16:15:05.
- [Reboot B](07-reboot-B.jpg) lúc 16:15:57. [Nhật ký B](08-mount-B.jpg) ghi nhận hai sự kiện này lúc 16:16:16.

Nhật ký hệ điều hành dùng UTC. Khoảng 23 giây ở A và 19 giây ở B được tính từ lúc API nhận yêu cầu đến khi systemd ghi nhận gắn ổ. ALB xác nhận Healthy ở lần kiểm tra sau đó. Máy đang reboot có lúc bị đánh dấu Unhealthy. Máy còn lại vẫn Healthy trong cả 9 mẫu của mỗi đợt. Các mẫu này chưa đủ để kết luận mọi yêu cầu của người dùng đều thành công trong lúc reboot.

## CloudWatch ngày 23/12

Em truy vấn lại khung giờ reboot ngày 22/12 bằng [script chạy trong CloudShell](efs-cloudwatch-23.py). [Ảnh 11](11-cloudwatch.jpg) và [JSON](aws/cloudwatch.json) dùng giờ Việt Nam. [Ảnh 12](12-efs-sum.jpg) hiển thị UTC, cần cộng 7 giờ. Mỗi dòng dưới đây ứng với một phút bắt đầu tại thời điểm ghi trong bảng.

| Giờ Việt Nam | HealthyHostCount (Min) | ClientConnections (Sum) | SampleCount của EFS |
|---|---:|---:|---:|
| 16:12 | 2 | 1 | 1 |
| 16:13 | 2 | 2 | 2 |
| 16:14 | 2 | 2 | 2 |
| 16:15 | 2 | thiếu mẫu | thiếu mẫu |
| 16:16 | 2 | 1 | 1 |
| 16:17 | 2 | 2 | 2 |
| 16:18 | 2 | 2 | 2 |
| 16:19 | 2 | 2 | 2 |
| 16:20 | 2 | 2 | 2 |

Điều đáng chú ý là CloudWatch trả về 2 ở cả 9 phút, nhưng [nhật ký A](aws/reboot-A.txt) ghi nhận máy A Unhealthy lúc 16:15:11, 16:15:16 và 16:15:21. [Nhật ký B](aws/reboot-B.txt) cũng có mẫu Unhealthy khi B khởi động lại. Chỉ xem số liệu từng phút sẽ bỏ sót hai khoảng ngắn này.

Với EFS, Average luôn bằng 1 ở các phút có mẫu. Em đọc thêm Sum và SampleCount để thấy sự thay đổi. Sum là 2 lúc 16:14, không có điểm dữ liệu lúc 16:15, là 1 lúc 16:16 và trở lại 2 từ 16:17. Em để trống phút bị thiếu khi phân tích, vì thiếu mẫu không chứng minh cả hai máy cùng mất kết nối.

Để kiểm tra lại Sum và SampleCount trong thời gian AWS còn lưu dữ liệu theo phút, chạy lệnh sau trong tài khoản lab.

```bash
aws cloudwatch get-metric-statistics --region us-east-1 --namespace AWS/EFS \
  --metric-name ClientConnections --dimensions Name=FileSystemId,Value=fs-0b01a92f0b88afc04 \
  --start-time 2026-12-22T09:12:00Z --end-time 2026-12-22T09:21:00Z --period 60 \
  --statistics Sum SampleCount --query 'sort_by(Datapoints,&Timestamp)[].[Timestamp,Sum,SampleCount]' --output table
```

## Đối chiếu

[Kiểm tra mạng](01-preflight.jpg) · [Stack, hai AZ và target](02-stack.jpg) · [Tổng hợp](10-summary.jpg) · [Trước](aws/before.json) · [Sau A](aws/after-a.json) · [Sau B](aws/after-b.json)

Thư mục `aws` lưu kết quả CloudFormation, nhật ký API, systemd và ba lần chạy. Codex hỗ trợ thao tác CloudShell, chạy kiểm thử, chụp ảnh và đối chiếu kết quả. Không gắn lại EFS hoặc khởi động dịch vụ thủ công trong phép thử.
