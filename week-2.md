# Kiểm tra hai máy web dùng chung EFS

Template này tạo tài nguyên tính phí trong Learner Lab. Dùng ảnh thử nghiệm vì HTTP không mã hóa đường truyền từ trình duyệt tới ALB. Listener chỉ cho phép một địa chỉ IPv4 /32. Không dùng cho dữ liệu riêng tư hay môi trường thật.

## Tạo stack ứng dụng

1. Kiểm tra đúng tài khoản Learner Lab và us-east-1. Đối chiếu stack `efs-web-network` theo [README](README.md), hai AZ, quyền LabInstanceProfile và ba nhóm bảo mật. Không tạo lại mạng nếu stack vẫn tồn tại.
2. Trên Python 3.9+ chạy `python3 build.py > cluster.json` từ thư mục repo. Script nhúng ứng dụng đã nén vào UserData, không cần S3 hay GitHub token. Kiểm tra bằng `cfn-lint -t cluster.json -r us-east-1`.
3. CloudFormation → Create stack → Upload a template file → cluster.json. Đặt tên `efs-web-cluster`. Sao chép sáu Outputs trùng tên từ stack mạng, bỏ PublicRoutesId. AlbId, WebId và EfsId là **ID nhóm bảo mật**. Client là IPv4 công cộng của máy kiểm thử kèm /32. Kiểm tra Owner. AMI dùng Amazon Linux 2023 x86_64 qua tham số công khai của AWS.
4. Khi stack hoàn tất, chờ hai mount target Available và hai target Healthy. EC2 tải amazon-efs-utils bằng IPv4 công cộng. EFS được mount với TLS qua /etc/fstab. Cả hai máy chạy cùng tệp Python trên EFS bằng UID 3106. Tên tệp ứng dụng có phiên bản dựa trên SHA-256 để hai lần khởi động không ghi dở lên nhau. Máy web chỉ nhận kết nối từ ALB ở cổng 8080.
5. Nếu target chưa healthy, xem `sudo tail -80 /var/log/cloud-init-output.log`, `systemctl status efsweb`, `findmnt /srv/efs` và đối chiếu nguồn NFS 2049. CREATE_COMPLETE riêng lẻ chưa chứng minh ứng dụng chạy.

## Đọc chéo và đo hiệu năng

Mở WebURL trong Outputs. Gửi một ảnh PNG/JPEG tối đa 2 MiB. Nếu trùng hostname, bấm Đọc lại. Chỉ tính thành công khi hai máy khác nhau và hai SHA-256 khớp. Ứng dụng chỉ kiểm tra chữ ký đầu tệp, không xác thực toàn bộ định dạng. Tên ảnh do máy chủ sinh từ nội dung. Ghi tạm, đồng bộ rồi đổi tên trong cùng thư mục để tránh đọc tệp ghi dở.

Từ đúng máy có IP đã khai báo, chạy `python3 verify.py http://<ALB-DNS>/ sample.png`. Công cụ tự tính lại SHA-256 từ byte nhận về, thử tối đa 20 lần và báo lỗi nếu chỉ gặp một máy. Nếu HTTP 403, kiểm tra IP công cộng đang dùng. Không mở rộng ra 0.0.0.0/0.

Trong Session Manager, trên mỗi máy chạy nội dung [measure.sh](measure.sh) bằng bash với quyền ghi thư mục images. Ghi lại hostname, thời điểm, mount, trạng thái dịch vụ, tốc độ ghi đồng bộ và đọc trực tiếp 64 MiB. Nếu iflag=direct không hỗ trợ thì ghi nhận lỗi. Đây là phép đo ngắn tại thời điểm chạy, không đại diện cho hiệu năng dài hạn.

Ảnh Console/CLI cần thấy Account ID, Region và giờ. Lưu riêng kết quả AWS và log cục bộ. Không đưa khóa, cookie hoặc thông tin phiên lên Git. Trước khi xóa stack ứng dụng, xuất các minh chứng và sao lưu dữ liệu cần giữ vì thao tác xóa stack có thể xóa cả EFS. Không tác động stack của bài khác.

## Kiểm thử không cần AWS

`python3 -m unittest -v test_cluster` dùng hai HTTP server trên loopback và một thư mục tạm. Các phép thử bao gồm ghi đọc hai chiều, phát hiện đọc cùng máy, tệp sai định dạng hoặc quá lớn, đường dẫn không cho phép, mất thư mục dùng chung và kiểm tra nội dung UserData. Đây là mô phỏng cục bộ, không đo hiệu năng hoặc xác nhận việc triển khai trên AWS.
