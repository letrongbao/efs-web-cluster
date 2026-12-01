# Cụm web dùng chung Amazon EFS

Thiết kế đề xuất cho AWS Learner Lab ở us-east-1. Nền mạng nằm trong [network.json](network.json). Sơ đồ thể hiện cả các thành phần ứng dụng dự kiến ở tuần 2.

[Xem sơ đồ kiến trúc](architecture.md)

Mỗi subnet có route nội bộ của VPC và dùng chung route mặc định qua Internet Gateway. VPC bật DNS support và DNS hostnames. Subnet không tự cấp IPv4 công cộng. Ở tuần 2, với thiết kế này, chọn cấp public IPv4 cho hai EC2 khi launch để tải gói và kết nối Systems Manager qua HTTPS nếu instance profile của lab cho phép. Mount target dùng IP riêng. Giao diện ứng dụng chỉ nhận lưu lượng từ ALB.

| Security group | Inbound | Mục đích |
|---|---|---|
| efs-sg-alb | TCP 80 từ 0.0.0.0/0 | Listener cho demo HTTP |
| efs-sg-web | TCP 8080 từ SG của ALB | Request và health check |
| efs-sg-efs | TCP 2049 từ SG của web | Hai máy gắn chung EFS |

Template giữ outbound mặc định của AWS. Nhờ đó web có đường ra NFS 2049 và HTTPS để tải gói. Khi ứng dụng hoàn thành, tải ảnh qua web A, đọc cùng tên tệp qua web B, lưu hostname và so sánh SHA-256 của hai bản.

## Dựng và đối chiếu nền mạng

1. Trong đúng Learner Lab, chọn us-east-1, kiểm tra các tài nguyên có tag Project=efs-web-cluster, stack hiện có và CIDR trước khi tạo. Kiểm tra LabRole/LabInstanceProfile sẵn có và quyền truy cập dịch vụ theo hướng dẫn của lab.
2. Trong CloudFormation, chọn Create stack và tải network.json. Đặt tên efs-web-network, điền Owner bằng bí danh dùng trong lab. Nếu đã có stack cùng dự án, xem Outputs và đối chiếu trước khi cập nhật. Phạm vi template gồm VPC, internet gateway, route, hai subnet và ba security group.
3. Chờ CREATE_COMPLETE hoặc UPDATE_COMPLETE. Mở Outputs, dùng ID đối chiếu trong VPC Console. Nếu CloudFormation bị giới hạn, dùng VPC Console dựng từng tài nguyên theo sơ đồ, CIDR và bảng rule trên. Nếu quyền tạo tài nguyên cũng bị từ chối, lưu tên thao tác và thông báo lỗi.
4. Kiểm tra hai subnet thuộc hai AZ khác nhau, cùng gắn route table có 0.0.0.0/0 tới IGW đã attach. Mở SG của EFS và đối chiếu nguồn rule 2049 với **ID** của SG web. Kiểm tra tag Project và Owner. Lưu ảnh VPC resource map, route/association, rule và tag với Account ID, Region và thời gian trong bộ minh chứng riêng.
