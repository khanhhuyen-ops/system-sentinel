# M1 — Báo cáo chất lượng dữ liệu

Kết quả chạy ngày 24/12/2026. SMD và telemetry dưới đây được kiểm tra độc lập. Số liệu sinh từ `scripts/validate_smd.py` và `scripts/validate_local_data.py`, lưu tại `artifacts/metrics/m1_smd_quality.json` và `artifacts/metrics/m1_local_quality.json`.

## SMD

| Chỉ số | Kết quả đo |
| --- | ---: |
| Máy chủ có đủ train, test, test label và interpretation label | 28 |
| Tệp dữ liệu hợp lệ / lỗi | 112 / 0 |
| Tệp đối chiếu checksum từ manifest, gồm giấy phép và README | 114 |
| Đặc trưng trên mỗi mẫu train/test | 38 |
| Mẫu train | 708.405 |
| Mẫu test | 708.420 |
| Nhãn test hợp lệ | 708.420 |
| Nhãn test bất thường | 29.444 (4,1563%) |
| Bản ghi giải thích khoảng bất thường | 327 |
| Ô thiếu trong dữ liệu số | 0 |
| Dung lượng 112 tệp dữ liệu | 485.981.164 byte (463,47 MiB) |
| Trạng thái | `valid` |

Manifest thuộc commit `7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4`. Lần chạy lại downloader dùng lại tệp đã xác minh. Tổng mẫu trùng với bảng nguồn và tỷ lệ lớp đo được làm tròn thành 4,16%. Tỷ lệ chỉ dùng để kiểm tra dữ liệu. [Bảng dữ liệu từ README nguồn](https://github.com/NetManAIOps/OmniAnomaly/blob/7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4/README.md#dataset-information)

## Telemetry

| Chỉ số | Dell G15 Windows `real_local` | Smoke test riêng | Ubuntu `real_local` | `controlled_local` |
| --- | ---: | ---: | ---: | ---: |
| Phiên hợp lệ | 1 | 1 | 0 | 0 |
| Số mẫu | 30 | 10 | 0 | 0 |
| Tổng thời lượng monotonic, giây | 60,085 | 20,066 | 0 | 0 |
| Số kịch bản đã ghi | 1 (`coding`) | 1 (`smoke_test`) | 0 | 0 |
| Mẫu `normal` | 0 | 0 | 0 | 0 |
| Mẫu `anomaly` | 0 | 0 | 0 | 0 |
| Mẫu `unknown` | 30 | 10 | 0 | 0 |
| Tỷ lệ mẫu có nhãn đã xác minh | 0% | 0% | N/A | N/A |
| Ô thiếu | 150 | 50 | N/A | N/A |
| Timestamp trùng | 0 | 0 | N/A | N/A |
| Phiên gián đoạn | 0 | 0 | N/A | N/A |
| Lỗi schema | 0 | 0 | N/A | N/A |
| Bộ đếm giảm quan sát được | 0 | 0 | N/A | N/A |
| Khoảng lấy mẫu trên 1,5 lần chu kỳ đặt | 0 | 0 | N/A | N/A |
| Chu kỳ lấy mẫu thực tế trung bình, giây | 2,00047 | 2,00048 | N/A | N/A |
| Mục nhật ký khớp timestamp | 1 | 0 | 0 | 0 |

Các cột `system_load`, `cpu_temperature` và ba cột GPU vắng trong cả hai phiên Windows, tổng cộng 5 ô trống mỗi mẫu. Trình kiểm tra xác minh các cờ `unavailable_fields`. Các chỉ số N/A thuộc nhóm chưa thu nên thiếu mẫu để đo. Phiên smoke có nguồn `sandbox_smoke_test` và được loại khỏi tổng hợp local thực. Fixture unit test nằm ngoài dữ liệu trên.

Phiên Windows cho thấy máy thật ghi được tệp đúng schema và chu kỳ. Đợt thu hiện có một hoạt động trong khoảng một phút. Nhật ký xác nhận nguồn và thời gian, còn trạng thái nhãn của cả 30 mẫu là `unknown`. Để nghiệm thu dữ liệu local, cần tiếp tục thu trên Ubuntu qua nhiều phiên với nhật ký hoạt động có thể rà soát. Bài thử chủ động đang chờ xác nhận.

## Các điểm cần giữ khi chuẩn bị M2

- Duy trì metadata phiên và nhóm hệ điều hành. Rà soát trường thiếu theo khả năng đọc của thiết bị trước khi chọn cột.
- Rà soát nhật ký và khoảng thời gian trước khi dùng nhãn. Các mẫu `unknown` nằm ngoài phép đo có ground truth.
- Giữ nguyên tệp raw nếu xuất hiện phiên gián đoạn, lệch giờ hoặc reset. Dùng kết quả validator để xác định phiên và cột cần xử lý.
- Mục tiêu thu bổ sung khoảng 10 giờ ở nhiều hoạt động trước khi chốt phạm vi local. M1 chưa đủ dữ liệu để chốt split hay độ đa dạng theo lớp.
