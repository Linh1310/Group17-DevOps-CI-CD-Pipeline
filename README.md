# Group 17 — DevOps CI/CD Pipeline (VKU Task Manager)

Dự án xây dựng quy trình CI/CD tự động end-to-end cho ứng dụng web Node.js (**VKU Task Manager**) trên Ubuntu Server, tích hợp kiểm thử, phân tích chất lượng mã nguồn, quét bảo mật container image, triển khai tự động kèm rollback và Nginx reverse proxy.

## Kiến trúc Pipeline (9 Stages)

1. **Checkout:** Lấy mã nguồn từ nhánh `main`.
2. **Install Dependencies:** Cài đặt thư viện tái lập bằng `npm ci`.
3. **Unit Test:** Chạy kiểm thử đơn vị và xuất báo cáo coverage (`lcov.info`).
4. **SonarQube Analysis:** Quét chất lượng mã nguồn và gửi báo cáo lên SonarQube.
5. **Quality Gate:** Chặn pipeline nếu không đạt tiêu chuẩn chất lượng SonarQube.
6. **Docker Build:** Đóng gói ứng dụng bằng multi-stage `docker/Dockerfile.slim`.
7. **Trivy Security Gate:** Quét lỗ hổng image, chặn pipeline nếu phát hiện `HIGH`/`CRITICAL` và lưu trữ báo cáo JSON trên Jenkins.
8. **Push to Docker Hub:** Đẩy image đã kiểm duyệt lên Docker Hub (`build-<n>` và `latest`).
9. **Deploy & Verify:** Chạy `deploy.sh` (pull image, kiểm tra `sha256` digest, thay thế container an toàn, health check qua `/health`, tự động rollback nếu lỗi) và kiểm chứng lại qua Nginx cổng `80`.

## Cấu trúc thư mục chính

* `Jenkinsfile`: Định nghĩa pipeline 9 stage cho Jenkins.
* `app/`: Mã nguồn ứng dụng Express (`src/`) và unit test (`tests/`).
* `docker/`: `Dockerfile`, `Dockerfile.slim` (tối ưu bảo mật & dung lượng), `compose.yaml`.
* `security/`: Script quét Trivy (`scan-image.sh`, `security-gate.sh`) và báo cáo mẫu.
* `deploy.sh`, `telegram.sh`, `setup.sh`, `myapp.conf`, `connection_upgrade.conf`, `DEPLOY.md`: Bộ công cụ triển khai production, Nginx reverse proxy, rollback tự động và thông báo Telegram.
* `docs/HANDOFF_ANH.md`: Tài liệu bàn giao phần đóng gói và bảo mật image.
