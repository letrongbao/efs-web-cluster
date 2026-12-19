# Tuần 2 · Kiểm tra cụm web trên AWS Academy Learner Lab

Lê Trọng Bảo · 22110106 · us-east-1 · 19/12/2026 (UTC+7)

Mốc báo cáo trên FIT là 15 giờ ngày 18/12. Mã triển khai và ảnh dưới đây được bổ sung sau mốc này. Ảnh ghi lại từng lần chạy thật, gồm cả lúc hệ thống chưa sẵn sàng.

| Ảnh CloudShell | Kết quả cần đối chiếu |
|---|---|
| [01 · CloudFormation](01-stack.jpg) | Stack efs-web-cluster hoàn tất, có ID của hai EC2, EFS, target group và DNS của ALB. |
| [02 · Trước khi khắc phục](02-targets.jpg) | Hai máy running và mount target available ở hai AZ nhưng cả hai target HTTP còn unhealthy. HTTP 403 được xử lý riêng ở listener. |
| [03 · Nhật ký khởi động](03-dns.jpg) | cloud-init từng báo không phân giải được DNS EFS. Khi kiểm tra lại, getent trả IP riêng đúng AZ nhưng ứng dụng chưa chạy. |
| [04 · Khôi phục qua SSM](04-mount.jpg) | Gắn lại theo fstab và chạy tiếp phần khởi tạo sau bước mount. Hai máy cùng dùng NFSv4 tại /srv/efs, dịch vụ active, mã Python trùng SHA-256. |
| [05 · Đo bằng dd](05-dd.jpg) | Mỗi máy ghi 64 MiB với conv=fdatasync và đọc với iflag=direct. Máy A ghi 144 và đọc 79,2 MB/s. Máy B ghi 266 và đọc 81,0 MB/s. Đây là một lượt đo ngắn trên mỗi máy. |
| [06 · Kiểm tra từng máy](06-write-read.jpg) | Gửi PNG tới HTTP cục bộ trên máy A qua SSM. Tải lại trên B và tính lại SHA-256. |
| [07 · ALB chuyển từ B sang A](07-alb.jpg) | Cập nhật địa chỉ /32 của phiên CloudShell mới. HTTP 200, hai target healthy, ảnh gốc và ảnh nhận lại khớp. |
| [08 · ALB chuyển từ A sang B](08-alb-a-b.jpg) | Máy ip-10-42-1-119 ghi và ip-10-42-2-60 đọc. Công cụ verify.py trả MATCH. |
| [09 · Mạng và lưu trữ](09-security.jpg) | EFS bật mã hóa, có hai mount target. Web nhận 8080 từ ALB, EFS nhận 2049 từ nhóm web. Listener chỉ chuyển tiếp cho IP kiểm thử /32. |

Ảnh thử là PNG 1×1. SHA-256 của nội dung gốc và bản tải về là `431ced6916a2a21a156e38701afe55bbd7f88969fbbfc56d7fe099d47f265460`. Các lần thử dùng cùng mẫu, nên cùng tên tệp. Không dùng kết quả này để suy ra tốc độ phục vụ ảnh lớn.

## Tái hiện

- [Mã triển khai, template và verify.py](https://github.com/letrongbao/efs-web-cluster/commit/54ddcc1264de7fe3f840262fb1301d210d265532)
- [Công cụ kiểm tra tổng hợp bổ sung](https://github.com/letrongbao/efs-web-cluster/commit/e4a754368baa833cb3c4533cd9f47a1bb9060d40)
- [Sơ đồ](../../architecture.md) và [các bước triển khai](../../week-2.md)

Lưu ý cho lần dựng mới: nếu cloud-init đã hết lượt thử, kiểm tra từng máy bằng `getent hosts <tên DNS EFS>` và `findmnt /srv/efs`. Sau khi DNS hoạt động, gắn lại bằng `sudo mount /srv/efs`, xác nhận đúng mount rồi tiếp tục phần tạo tài khoản dịch vụ và khởi động ứng dụng trong bootstrap.sh. Không ghi thêm một dòng fstab trùng lặp. Lần chạy này đã phục hồi thủ công qua SSM, chưa thử khởi động lại EC2.

ChatGPT/Codex hỗ trợ viết mã, thao tác trên AWS, kiểm thử, thu ảnh và tổng hợp tài liệu. Các ảnh dùng kết quả của từng lệnh AWS CLI, SSM và verify.py.
