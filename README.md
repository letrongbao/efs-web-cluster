# Cụm web dùng chung Amazon EFS

Hai máy EC2 chạy Amazon Linux 2023 ở hai vùng sẵn sàng trong AWS Learner Lab, us-east-1. Cả hai dùng chung mã Python và ảnh trên EFS. ALB chuyển yêu cầu đến máy web đang phục vụ.

[Sơ đồ PDF](architecture.pdf) · [Sơ đồ Mermaid](architecture.md) · [Dựng và thử cụm](week-2.md) · [Dọn tài nguyên](#dọn-tài-nguyên)

## Tuần 4

Ngày 30/12, em đối chiếu ba bản xuất Cost Explorer với lịch sử CloudFormation. ELB và VPC chiếm 85,12% chi phí tài khoản trong kỳ. [Bảng chi phí, giới hạn khi lọc theo tag và cách kiểm tra lại](evidence/week-4/cost/README.md).

Ngày 29/12, khi EC2 A đã dừng, B vẫn đọc được ảnh cũ và lưu được ảnh mới qua ALB. Sau khi bật lại, A đọc đúng ảnh B vừa lưu trên EFS. [Xem ba lần kiểm tra và cách xử lý lỗi DNS trên B](evidence/week-4/failover/README.md).

Ở commit `a81428d`, `test_cluster.py` có 10 kiểm thử. Sau khi bổ sung 6 kiểm thử trong `test_reboot.py`, cả hai tệp chạy chung đạt 16/16 tại `908c60e`. [Xem cách chạy, nhật ký và ảnh xác nhận xóa cụm ngày 23/12](evidence/week-4/README.md).

## Tuần 3

[Kết quả reboot và số liệu CloudWatch](evidence/week-3/README.md) · [Cách chạy lại phép thử](week-3-reboot.md)

Ngày 22/12, hai máy tự gắn lại EFS sau khi khởi động lại lần lượt. Cả sáu lượt đọc qua ALB đều trả về ảnh có SHA-256 trùng với bản gốc. Nhật ký từng máy và số liệu CloudWatch được đối chiếu ngày 23/12.

## Cấu hình mạng

Mỗi subnet có route nội bộ của VPC và dùng chung route mặc định qua Internet Gateway. VPC bật DNS support và DNS hostnames. Subnet không tự cấp IPv4 công cộng. Template ứng dụng cấp IPv4 công cộng cho từng EC2 khi khởi chạy để tải gói và kết nối Systems Manager qua HTTPS. Listener của ALB chỉ chuyển tiếp yêu cầu từ Client /32 và trả 403 cho địa chỉ khác. Mount target dùng IP riêng. Giao diện ứng dụng chỉ nhận lưu lượng từ ALB.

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

## Tuần 3 · Chờ DNS trước khi gắn EFS (21/12)

Ở [lần chạy tuần 2](evidence/week-2/README.md), hai máy đã dùng hết lượt thử gắn EFS trước khi phân giải được tên miền. Trong [bootstrap.sh](bootstrap.sh), mỗi máy giờ kiểm tra [tên DNS của EFS](https://docs.aws.amazon.com/efs/latest/ug/mounting-fs-mount-cmd-dns-name.html) tối đa 30 lần. Mỗi lần tra IPv4 có giới hạn 5 giây, cách lần thử tiếp theo 10 giây. Khi có kết quả, máy mới bắt đầu tính 18 lượt thử gắn theo `/etc/fstab`.

Nếu gặp lỗi, xem `/var/log/cloud-init-output.log` trên từng máy. Dòng `EFS DNS timeout` báo chưa phân giải được tên, `EFS mount failed` báo hết lượt gắn ổ. Nếu lệnh mount thành công nhưng `mountpoint` chưa xác nhận được `/srv/efs`, script dừng với `EFS mount not verified` để tránh ghi vào ổ cục bộ.

Chạy `python3 -m unittest -v test_cluster.TestBootstrap` với Bash để mô phỏng các tình huống trên. Kết quả kiểm tra tự gắn lại trên EC2 thật nằm trong [nhật ký ngày 22/12](evidence/week-3/README.md). Khi dựng cụm, cần tạo lại template bằng `python3 build.py > cluster.json` theo [hướng dẫn triển khai](week-2.md).

## Dọn tài nguyên

1. Trước khi kết thúc lab, lưu ảnh, nhật ký và sao lưu tệp cần giữ trên EFS. Đối chiếu tài khoản, Region, ARN, tag và Outputs của đúng lần dựng. Xóa stack ứng dụng sẽ xóa cả dữ liệu EFS trong template này.
2. Khi đã xác nhận phạm vi, trong CloudFormation chọn đúng `efs-web-cluster` rồi chọn Delete. Theo dõi Events bằng ARN đã lưu đến khi có `DELETE_COMPLETE`. Chụp lại kết quả và kiểm tra EC2, ALB, mount target, EFS, ổ đĩa và địa chỉ còn lại. Nếu có `DELETE_FAILED`, xem sự kiện của tài nguyên bị vướng trước khi làm tiếp.
3. Chỉ dọn `efs-web-network` sau buổi demo cuối khi không còn phụ thuộc và đã xác nhận không cần dùng lại. Kiểm tra riêng trạng thái xóa của mạng. Chọn End Lab và chờ Terminated. Đối chiếu lại Cost Explorer khi có số liệu mới.
