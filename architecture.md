# Kiến trúc cụm web EFS

```mermaid
flowchart TB
    User[Trình duyệt] -->|HTTP 80| LB[ALB ở cả hai subnet]
    subgraph VPC["VPC 10.42.0.0/16"]
      LB
      subgraph A["AZ A · subnet 10.42.1.0/24"]
        WA[EC2 A · Amazon Linux 2023]
        MA[EFS mount target A]
      end
      subgraph B["AZ B · subnet 10.42.2.0/24"]
        WB[EC2 B · Amazon Linux 2023]
        MB[EFS mount target B]
      end
      LB -->|HTTP 8080| WA
      LB -->|HTTP 8080| WB
      WA -->|NFS TCP 2049| MA
      WB -->|NFS TCP 2049| MB
      MA --- FS[EFS Regional · mã ứng dụng và ảnh]
      MB --- FS
    end
```
