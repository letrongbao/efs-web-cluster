# Minh chứng tuần 1 · Cụm web dùng chung Amazon EFS

Lê Trọng Bảo · 22110106 · AWS Academy Learner Lab · us-east-1

Các ảnh ghi lại phần hạ tầng mạng trước khi triển khai máy web và EFS. Thời điểm bên dưới là giờ lưu ảnh theo UTC+7. Ở những ảnh bị giới hạn chiều rộng, cột cuối ghi thêm thông số đã đối chiếu trên Console.

| Ảnh gốc | Thời điểm lưu (UTC+7) | Nội dung đối chiếu |
|---|---|---|
| [01 · CloudFormation đã tạo xong hạ tầng mạng](01-stackinfo.jpg) | 10/12/2026 18:11:26 | Stack efs-web-network được tạo ngày 10/12/2026 lúc 18:06:46 (UTC+7) và đạt CREATE_COMPLETE. Các chú thích dưới đây tổng hợp dữ liệu đọc trên Console, kể cả các cột nằm ngoài khung ảnh. |
| [02 · 12 tài nguyên đã tạo thành công](02-resources.jpg) | 10/12/2026 18:14:14 | Đã đối chiếu đủ 12 dòng trong Resources. Danh sách gồm VPC, gateway và liên kết, hai subnet, bảng định tuyến, tuyến mặc định, hai liên kết subnet và ba security group. |
| [03 · Bảy mã tài nguyên dùng cho tuần 2](03-outputs.jpg) | 10/12/2026 18:13:58 | Outputs lưu mã VPC, bảng định tuyến, hai subnet và ba security group. Khi tạo EC2 và EFS, dùng các mã này để chọn đúng mạng và nhóm truy cập. |
| [04 · Tham số chủ sở hữu](04-parameters.jpg) | 10/12/2026 18:14:27 | Owner nhận giá trị letrongbao. Template dùng giá trị này cho nhãn Owner và đặt Project là efs-web-cluster trên các tài nguyên hỗ trợ gắn nhãn. |
| [05 · Mạng riêng của cụm web](05-VpcDetails5266.jpg) | 10/12/2026 18:14:55 | VPC efs-vpc ở trạng thái Available, dùng dải 10.42.0.0/16. DNS resolution và DNS hostnames đều bật. Thông báo về Route 53 Resolver DNS Firewall là lỗi tải mục riêng trên Console. |
| [06 · Subnet A tại us-east-1a](06-SubnetDetails4d58.jpg) | 10/12/2026 18:15:09 | efs-subnet-A dùng dải 10.42.1.0/24 và liên kết với bảng efs-public. Subnet không tự cấp IPv4 công cộng khi khởi chạy máy. |
| [07 · Subnet B tại us-east-1b](07-SubnetDetailsee3d.jpg) | 10/12/2026 18:15:23 | efs-subnet-B dùng dải 10.42.2.0/24. Hai subnet nằm ở hai vùng sẵn sàng khác nhau và cùng thuộc VPC của đồ án. |
| [08 · Định tuyến của hai subnet](08-checkc453.jpg) | 10/12/2026 18:16:27 | Bảng efs-public có hai liên kết subnet. Tuyến 10.42.0.0/16 đi nội bộ và tuyến mặc định 0.0.0.0/0 đi qua Internet Gateway igw-01966351af5207d81. Cả hai đều Active. |
| [09 · Nhóm nhận HTTP cho ALB](09-checkded2.jpg) | 10/12/2026 18:16:13 | Quy tắc vào duy nhất cho phép TCP 80 từ 0.0.0.0/0. Đây là cấu hình nhóm bảo mật chuẩn bị cho ALB. |
| [10 · Nhóm dành cho máy web](10-checkcc3f.jpg) | 10/12/2026 18:17:14 | TCP 8080 chỉ nhận kết nối từ nhóm ALB (sg-0fc1f299dd523ded2). |
| [11 · Giới hạn truy cập NFS](11-check3807.jpg) | 10/12/2026 18:17:40 | TCP 2049 chỉ nhận kết nối từ nhóm web (sg-074ee073f8b0dcc3f). Việc gắn EFS và thử đọc ảnh giữa hai máy thuộc tuần 2. |
| [12 · Vai trò có sẵn trong Learner Lab](12-iam.jpg) | 10/12/2026 18:19:19 | Trang IAM của LabRole ghi nhận LabInstanceProfile. Cảnh báo Access Analyzer liên quan đến quyền xem lịch sử tạo chính sách. Tuần này chưa gắn profile vào EC2. |
| [13 · Nơi lưu template CloudFormation](13-s3buckets.jpg) | 10/12/2026 18:13:32 | Danh sách S3 tại thời điểm kiểm tra có một bucket cf-templates ở us-east-1. Đồ án dùng EFS để chia sẻ ảnh giữa các máy web trong tuần tiếp theo. |

Xem [template CloudFormation](../../network.json) và [sơ đồ kiến trúc](../../architecture.md).
