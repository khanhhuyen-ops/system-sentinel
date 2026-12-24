# Tiến độ System Sentinel

Ngày 24/12/2026. **M1 `IN_PROGRESS`**. Phạm vi thực hiện là Ngày 1–3. M2 `NOT_STARTED`.

## Ngày 1 — SMD và kiểm tra collector · `DONE`

- Đọc hướng dẫn và kiểm tra starter, cấu hình, dependency và nhánh `main`. Cài `requirements.txt` bằng `.venv` Python 3.14.6 trên Windows. Bộ kiểm thử starter đạt 3/3 sau khi cài package editable.
- Thêm `configs/datasets.toml`, `src/sentinel/datasets/smd.py`, `scripts/download_smd.py`, `scripts/validate_smd.py` và kiểm thử cách đọc, nguồn và checksum. Chọn tập chạy nhanh theo chỉ số máy trong từng nhóm trước khi đọc nhãn.
- Chạy `python scripts/download_smd.py` và `python scripts/validate_smd.py`. Xác minh 28 máy, 112 tệp dữ liệu, 708.405 mẫu train, 708.420 mẫu test, 708.420 nhãn test. Manifest ở `data/external/SMD/manifest.json`. Đã chạy lại downloader và xác nhận dùng lại bộ tệp đã kiểm tra.
- Chạy `sentinel-collect --count 10 --scenario smoke_test`. Thu đủ 10 mẫu trong 20,066 giây. Kết quả kiểm tra `valid`. Kiểm tra riêng `--duration 0.4 --interval 0.1` trong thư mục tạm đã chốt 3 mẫu với `duration_limit`.

## Ngày 2 — Phiên và dữ liệu hoạt động thực · `IN_PROGRESS`

- Cập nhật `configs/collector.toml`, `collector.py`, `session.py`, `journal.py` và `scripts/record_local_event.py`. Có giới hạn thời gian, phát hiện bộ đếm giảm, thông tin thiết bị phi định danh và metadata gắn với CSV.
- Chạy `sentinel-collect --count 30 --scenario coding --source-type real_local --device-id sentinel-dell01 --output-dir data/raw/windows`. Dell G15 5530 chạy Windows 11 ghi 30 mẫu hợp lệ trong 60,085 giây. CSV, JSON phiên và một mục nhật ký `unknown` ở `data/raw/windows/`.
- Mốc máy thật đã được kiểm tra trên Windows. Môi trường Ubuntu và các phiên normal đa dạng vẫn cần thu. Tiếp tục thu khi chủ máy thực sự làm việc theo [hướng dẫn](docs/M1_DATA_ACQUISITION.md#tiếp-tục-thu-trên-ubuntu).

## Ngày 3 — Kịch bản kiểm soát và kiểm tra chất lượng · `BLOCKED` ở phần chạy tải thật

- Quy trình xem trước, xác nhận, kiểm tra điều kiện máy, giới hạn worker, hủy và nhật ký theo khoảng đã có trong `scripts/simulate_scenarios.py`. Đã chạy xem trước cả bốn kịch bản và kiểm thử xác nhận, từ chối, timeout và gắn nhãn bằng mock.
- `scripts/validate_local_data.py` và `src/sentinel/collection/validation.py` kiểm tra schema, chu kỳ, metadata, giá trị, timestamp, counter reset và nhật ký. Lệnh `python scripts/validate_local_data.py` xác nhận cả phiên Windows và phiên smoke hợp lệ. Báo cáo riêng 150 ô thiếu trên Windows, 0 lỗi schema, 0 bản ghi trùng, 0 phiên gián đoạn và 0 nhãn đã xác minh.
- Chạy `python -m unittest discover -s tests -v` với kết quả 32/32. Chi tiết đo và đường dẫn tái lập được ghi ở [báo cáo chất lượng](docs/M1_DATA_QUALITY_REPORT.md) và [hướng dẫn thu thập](docs/M1_DATA_ACQUISITION.md).
- Lần chạy tải thật cần xác nhận của chủ máy và một phiên thu trên môi trường được phép. Hiện có 0 mẫu `controlled_local`.

## Nghiệm thu M1

| Tiêu chí | Trạng thái |
| --- | --- |
| Đọc AGENTS, kế hoạch, README, schema và tài liệu tham khảo | `DONE` |
| Môi trường Python hoạt động | `DONE` trên Windows, chờ kiểm tra Ubuntu |
| Tải SMD chính thức và xác minh toàn bộ | `DONE` |
| Manifest, tham chiếu nguồn, phiên bản và checksum | `DONE` |
| Lệnh download và validation có thể chạy lại | `DONE` |
| Collector chạy ổn định qua smoke và phiên thụ động | `DONE` trên Dell G15 chạy Windows |
| Telemetry laptop thực tế đã xác minh | `DONE` cho 30 mẫu Windows, chờ dữ liệu mục tiêu Ubuntu |
| Các phiên normal đa dạng với nhãn đã rà soát | `IN_PROGRESS`, hiện chưa có nhãn normal |
| Quy trình thử tải an toàn | `DONE`, xem trước và unit test |
| Phiên anomaly đã thu nếu có xác nhận | `BLOCKED`, chờ xác nhận và môi trường chạy |
| Session metadata và event journal | `DONE` |
| Chính sách nhãn `normal`, `anomaly`, `unknown` | `DONE` |
| Báo cáo thu thập và báo cáo chất lượng có nguồn đo | `DONE` |
| Unit test và kết quả thực tế | `DONE` |
| README, schema và PROGRESS | `DONE` |
| Git chỉ chứa mã nguồn, tài liệu và fixture khai báo trong kiểm thử | `DONE`, raw data, báo cáo sinh tự động và `.venv` nằm ngoài index |

Các thay đổi M1 được chia commit tiếng Việt trên nhánh `main`. Tên commit và danh sách tệp xem bằng `git log --stat`. Mốc tiếp theo là hoàn tất các phiên hoạt động địa phương và bổ sung dữ liệu controlled khi được phép.
