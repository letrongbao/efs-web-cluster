# Tuần 4 · Cụm web dùng chung Amazon EFS

Lê Trọng Bảo · 22110106 · AWS Learner Lab · `us-east-1`

**30/12/2026** · [Đối chiếu chi phí theo dịch vụ, kiểm tra tag và tài nguyên còn lại](cost/README.md)

**29/12/2026** · [Thử tải và đọc ảnh khi EC2 A dừng, sau đó bật A để đọc chéo](failover/README.md)

**28/12/2026** · Đối chiếu kết quả tuần 3

## Số kiểm thử theo từng phiên bản

Ở báo cáo tuần 3, em ghi 16 kiểm thử nhưng chưa chỉ rõ phiên bản và hai tệp đã chạy. Tại commit `a81428d` ngày 21/12, **`test_cluster.py` có 10 kiểm thử**. Sáu kiểm thử còn lại nằm trong `test_reboot.py`, được thêm ngày 22/12.

Ngày 28/12, em chạy lại từng phần trên AWS CloudShell với Python 3.13.18 và Bash. Cột ngày dưới đây là ngày của commit. Ảnh và nhật ký ghi kết quả chạy lại ngày 28/12.

| Ngày | Commit | Phạm vi chạy | Đạt | Minh chứng |
|---|---|---|---:|---|
| 21/12 | [a81428d](https://github.com/letrongbao/efs-web-cluster/commit/a81428d202a45e9a1ae498b94bf3399bd6c51e88) | `test_cluster` | 10/10 | [Ảnh](03-cluster.jpg) · [Nhật ký](a81428d.txt) |
| 22/12 | [9e3852f](https://github.com/letrongbao/efs-web-cluster/commit/9e3852f383960903b00436e0ad107cbddf5d8ec5) | Chỉ chạy phần mới `test_reboot` | 6/6 | [Ảnh](04-reboot.jpg) · [Nhật ký](9e3852f.txt) |
| 23/12 | [908c60e](https://github.com/letrongbao/efs-web-cluster/commit/908c60e4146376a01405bb81c04545937f7bf51a) | `test_cluster` và `test_reboot` | **16/16** | [Ảnh tổng hợp](05-summary.jpg) · [Nhật ký](908c60e.txt) |

Trong `test_cluster.py` có 6 kiểm thử khởi động và gắn EFS, 4 kiểm thử ứng dụng. Các mã 415, 404 và 413 cùng nằm trong một hàm `test_rejects_invalid_requests`. Hàm `test_storage_unavailable` kiểm tra mã 503 khi ứng dụng mất kết nối với thư mục lưu trữ.

Các kiểm thử này dùng máy chủ HTTP cục bộ và mô phỏng thao tác gắn ổ, khởi động lại máy. Ngày 29/12, em đã [thử riêng trên cụm thật](failover/README.md) khi một EC2 ngừng phục vụ.

### Cách chạy lại

Từ thư mục gốc của repo có đủ lịch sử Git, chạy bằng Bash. Mỗi lần chạy dùng một thư mục tạm riêng để tránh lẫn tệp giữa các phiên bản.

```bash
run_suite() (
  set -eo pipefail
  rev=$1
  shift
  dir=$(mktemp -d)
  git archive "$rev" | tar -x -C "$dir"
  cd "$dir"
  python3 -m unittest -v "$@"
)

run_suite a81428d test_cluster
run_suite 9e3852f test_reboot
run_suite 908c60e test_cluster test_reboot
```

## Thời điểm xóa cụm ngày 23/12

Em bổ sung [ảnh gốc chụp ngày 23/12](01-cleanup-2026-12-23.jpg) còn thiếu trong thư mục tuần 3. Lúc 14:18:04, CloudShell hiển thị `DELETE_IN_PROGRESS`. Đến lần kiểm tra lúc 14:18:36, trạng thái đã chuyển sang `DELETE_COMPLETE`.

Ngày 28/12, em dùng `stack_id` trong [bản ghi trước khi reboot](../week-3/aws/before.json) để [tra lại sự kiện CloudFormation](02-stack-events.jpg). AWS ghi nhận `efs-web-cluster` xóa xong lúc **14:18:30 ngày 23/12/2026** theo giờ Việt Nam (07:18:30 UTC), khoảng 6 giây trước lần kiểm tra cuối trong ảnh gốc. Stack mạng `efs-web-network` vẫn ở trạng thái `CREATE_COMPLETE`.

Buổi này chỉ tra cứu lịch sử và chạy kiểm thử cục bộ. Em dùng Codex hỗ trợ chạy lệnh, đối chiếu nhật ký, chụp ảnh và soạn phần giải thích.
