# System Sentinel
**Xây dựng hệ thống giám sát thông minh và phát hiện bất thường trong hoạt động của máy tính bằng học máy.**

BTL môn Học máy. M1 chuẩn bị dữ liệu SMD và xây dựng quy trình thu, gắn nhãn, kiểm tra telemetry trên laptop. Môi trường mục tiêu là Ubuntu.

## Trạng thái M1

- SMD đã tải và xác minh đủ 28 máy chủ. Train, test và nhãn gốc được giữ theo từng máy.
- Collector đã ghi 30 mẫu hợp lệ từ Dell G15 chạy Windows 11. Cả phiên mang nhãn `unknown`. Phiên smoke 10 mẫu được lưu riêng.
- Cần bổ sung các phiên hoạt động đa dạng trên Ubuntu và xác minh nhãn theo nhật ký. Kịch bản tải có kiểm soát đã có quy trình xem trước và xác nhận trước khi chạy.

Xem [tiến độ M1](PROGRESS.md), [hướng dẫn thu thập](docs/M1_DATA_ACQUISITION.md) và [báo cáo chất lượng](docs/M1_DATA_QUALITY_REPORT.md).

## Cài đặt trên Linux

Mở terminal tại thư mục `system-sentinel`. Dùng Python 3.11 trở lên.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```
Với Conda, tạo môi trường Python 3.11 trở lên rồi cài `requirements.txt` trong môi trường đó.

## Tải và kiểm tra SMD

```bash
python scripts/download_smd.py
python scripts/validate_smd.py
```

Script ghi phiên bản nguồn, kích thước và checksum từng tệp vào `data/external/SMD/manifest.json`. Chạy lại lệnh tải sẽ kiểm tra và dùng bản đã xác minh. JSON kết quả nằm ở `artifacts/metrics/m1_smd_quality.json`.

## Thu thập dữ liệu

Chạy kiểm tra thụ động 10 mẫu với chu kỳ mặc định 2 giây.

```bash
sentinel-collect --count 10 --scenario smoke_test
```

Thu tối đa hai giờ khi thực sự làm việc trên Dell G15 chạy Ubuntu. Dùng cùng bí danh thiết bị cho các phiên trên laptop đó.

```bash
sentinel-collect --source-type real_local --device-id sentinel-dell01 --output-dir data/raw/linux --scenario coding --duration 7200
python scripts/validate_local_data.py
```

Nhấn `Ctrl+C` để chốt CSV và JSON metadata của phiên. `--interval` đổi chu kỳ và `--count` giới hạn số mẫu. `--label` chỉ ghi nhãn dự kiến và mặc định là `unknown`. Dùng `scripts/record_local_event.py` để ghi khoảng thời gian đã rà soát. Trình kiểm tra chất lượng dùng nhật ký đó để tính nhãn theo mẫu.

Collector dùng số liệu tổng hợp của máy và chạy được bằng tài khoản thường. Ô tốc độ để trống khi thiếu bộ đếm hoặc bộ đếm giảm. Xem [schema và chính sách nhãn](docs/DATA_SCHEMA.md). Git bỏ qua dữ liệu thô, môi trường Python và báo cáo JSON sinh ra khi chạy.

## Lộ trình

Xem [kế hoạch 14 ngày](docs/PROJECT_PLAN.md), [tài liệu tham khảo](docs/REFERENCES.md) và [quy tắc repository](AGENTS.md).
