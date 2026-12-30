# Chi phí và tài nguyên còn lại ngày 30/12/2026

Lê Trọng Bảo · 22110106 · AWS Academy Learner Lab

Lúc xem bảng chi phí, em thấy dòng EFS hiện 0,00 USD. Em tải CSV về kiểm tra vì đã dùng EFS trong cả ba lần dựng cụm. Số liệu gốc là **0,0001010934 USD**. Khi chỉ hiển thị hai chữ số thập phân, khoản này tròn thành 0,00 USD.

## Phạm vi số liệu

[Cost Explorer theo dịch vụ](15-services.jpg) hiển thị **1,07 USD** cho cả tài khoản trong tháng 12, tại thời điểm em xem ngày 30/12. Em chọn Net unblended costs, không kèm dự báo và không lọc Region. Trong bản xuất theo ngày, 29/12 là ngày gần nhất có chi phí khác 0. Hai dòng 30 và 31/12 chưa thể dùng để kết luận chi phí cuối tháng. Đồng hồ ngân sách Learner Lab lúc kết thúc buổi kiểm tra hiển thị 1,1/50 USD.

Em thử nhóm theo Tag nhưng [danh sách báo No tags](16-no-tags.jpg). Khi vào [Cost allocation tags](18-payer.jpg), AWS báo Access denied và cho biết quyền quản lý thuộc tài khoản thanh toán. Trong khi đó, [kết quả kiểm tra trực tiếp VPC](17-network.jpg) vẫn có `Project=efs-web-cluster` và `Owner=letrongbao`. Hai tag này nằm trên tài nguyên VPC. Danh sách Tags ở cấp stack mạng là rỗng.

Vì vậy, các bảng dưới đây giữ nguyên phạm vi tài khoản. Em đối chiếu theo ngày dựng cụm để tìm khoản đáng chú ý. Em chưa tách được một hóa đơn riêng theo tag của đồ án.

## Khoản nào đáng chú ý?

| Dịch vụ | USD, làm tròn 6 chữ số | Đối chiếu với loại sử dụng |
|---|---:|---|
| Elastic Load Balancing | 0,607592 | Riêng LoadBalancerUsage là 0,607500 USD |
| VPC | 0,301588 | IPv4 đang sử dụng 0,30075417 USD và IPv4 nhàn rỗi 0,00083335 USD |
| EC2-Instances | 0,115743 | BoxUsage t3.micro |
| EC2-Other | 0,042167 | Trong đó EBS gp3 là 0,0421660711 USD |
| Elastic File System | 0,000101 | USE1-TimedStorage-ByteHrs |
| Các dịch vụ còn lại | 0,000910 | Gồm CloudWatch, KMS, S3, CloudWatch Events và CloudShell |
| **Tổng** | **1,068102** | Tổng gốc 1,0681018501 USD |

ELB và VPC cộng lại là 0,9091800063 USD, chiếm **85,12%**. Phần VPC khớp với hai dòng IPv4 công cộng. Không thể dựa vào tên dòng VPC để quy khoản này cho việc giữ lại subnet hay nhóm bảo mật.

## So với thời gian dựng cụm

| Ngày trong CSV (UTC) | Tổng USD cả ngày | Thời điểm trên CloudFormation, giờ Việt Nam |
|---|---:|---|
| 19/12 | 0,154036 | Tạo lúc 16 giờ 30, yêu cầu xóa lúc 18 giờ 33 |
| 22/12 | 0,606007 | Tạo lúc 16 giờ 10, giữ cụm qua đêm |
| 23/12 | 0,268895 | Yêu cầu xóa lúc 14 giờ 17, [xóa xong lúc 14 giờ 18](../02-stack-events.jpg) |
| 29/12 | 0,038891 | Tạo lúc 10 giờ 07, yêu cầu xóa lúc 10 giờ 31, [xóa xong lúc 10 giờ 32 phút 58 giây](../14-delete-complete.jpg) |

Hai ngày 22 và 23/12 chiếm 0,8749021867 USD, khoảng 81,91% tổng tháng đến thời điểm xuất. Từ lúc tạo stack đến lúc yêu cầu xóa là khoảng 22 giờ 07 phút. Ngày 29/12, khoảng này còn 24 phút 39 giây. Đây là thời gian tồn tại của stack đến lúc bắt đầu xóa. Mỗi tài nguyên được tạo và dừng ở thời điểm riêng. Hai đợt cũng chạy các bài thử khác nhau nên em không dùng chênh lệch này để tính mức tiết kiệm cố định.

Sau buổi thử ngày 29/12, em lưu nhật ký rồi xóa luôn cụm ứng dụng. Như vậy ALB cũng được dọn cùng EC2 và EFS. Ngày 30/12, ở us-east-1, cả ba lần tạo `efs-web-cluster` đều có trạng thái DELETE_COMPLETE. VPC không còn giao diện mạng nào. Truy vấn theo tag Project trả về 8 tài nguyên mạng gồm một VPC, hai subnet, ba nhóm bảo mật, một Internet Gateway và một bảng định tuyến. Stack `efs-web-network` còn ở CREATE_COMPLETE để dùng cho buổi demo. Chưa dọn mạng lần cuối.

## Cách đối chiếu

Các tệp [theo tháng](monthly.csv), [theo ngày](daily.csv) và [theo loại sử dụng](usage.csv) là bản xuất gốc từ AWS. Với bảng tháng, dòng 2026-12-01 đại diện cho cả tháng. Không cộng dòng tổng vào các dòng thời gian.

Từ thư mục gốc repo, chạy `python3 evidence/week-4/cost/check_costs.py`. Script dùng Decimal để kiểm tra tổng của từng hàng, từng cột và so sánh các ngày giữa hai cách nhóm. Không cần đăng nhập AWS. Kết quả chỉ xác nhận ba bản xuất khớp nhau.

Ảnh Billing dùng phạm vi Global và hiển thị số liệu tháng. Ảnh CloudShell ghi giờ UTC, tài khoản và Region kiểm tra. Em dùng ChatGPT/Codex để thao tác Console, xuất CSV, chụp màn hình, viết script đối chiếu và tổng hợp kết quả.
