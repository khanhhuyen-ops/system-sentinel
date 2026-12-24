# Schema dữ liệu M1

## Telemetry local v0.2

Mỗi dòng CSV là một mẫu tài nguyên tổng hợp trên một máy. Tệp dùng UTF-8, phân cách bằng dấu phẩy và có header. Các cột mới nối vào sau 14 cột của v0.1. Ô trống biểu thị thiếu dữ liệu. Giá trị `0` là số đo thực khi API trả về 0.

| Cột | Đơn vị / ý nghĩa |
| --- | --- |
| `timestamp_utc` | ISO 8601 UTC với `+00:00` hoặc `Z` |
| `session_id` | UUID v4, 32 ký tự hex |
| `scenario` | Hoạt động dự kiến của phiên do người thu thập đặt |
| `label` | Nhãn dự kiến `unknown`, `normal` hoặc `anomaly` |
| `sample_interval_s` | Thời gian thực giữa hai lần lấy mẫu theo đồng hồ monotonic, tính bằng giây |
| `cpu_percent` | CPU toàn máy, 0–100% |
| `ram_percent` | RAM sử dụng, 0–100% |
| `ram_available_bytes` | RAM khả dụng, byte |
| `swap_percent` | Swap sử dụng, 0–100% |
| `disk_read_bytes_s`, `disk_write_bytes_s` | Tốc độ đọc, ghi tổng hợp, byte/giây |
| `net_recv_bytes_s`, `net_sent_bytes_s` | Tốc độ nhận, gửi tổng hợp, byte/giây |
| `process_count` | Tổng số tiến trình |
| `cpu_frequency` | Tần số hiện tại do hệ điều hành báo, MHz |
| `system_load` | Load average một phút nếu hệ điều hành hỗ trợ |
| `disk_usage_percent` | Phần trăm đã dùng của phân vùng lưu CSV |
| `cpu_temperature` | Nhiệt độ lớn nhất trong nhóm cảm biến CPU được nhận diện, °C |
| `gpu_utilization`, `gpu_memory_usage`, `gpu_temperature` | Trường tùy chọn dự kiến theo %, MiB, °C. Collector hiện tại để trống |
| `counter_reset_fields` | Tên cột tốc độ có bộ đếm giảm, phân cách bằng `\|` |
| `unavailable_fields` | Tên trường tùy chọn vắng ở mẫu hiện tại, phân cách bằng `\|` |

Collector bỏ giá trị CPU khởi tạo. Tốc độ bằng hiệu hai bộ đếm gốc liên tiếp chia số giây thực tế. Nếu một lần đọc lỗi, cột tốc độ cần đủ hai lần đọc hợp lệ trước khi có lại giá trị. Bộ đếm giảm được đánh dấu và mẫu kế tiếp dùng mốc bộ đếm mới. Phép đo hiện dùng bộ đếm tổng hợp nên chỉ nhận biết lần giảm quan sát được ở tổng. Tên tiến trình, PID riêng, nội dung mạng và định danh phần cứng không được lưu.

### Metadata phiên

Mỗi `session_<UTC>_<UUID>.csv` có JSON cùng tên. Metadata ghi `session_id`, `device_id` phi định danh, `source_type`, `platform`, `start_time_utc`, `end_time_utc`, `scenario`, `intended_label`, `label_status`, `sample_interval_s`, `sample_count`, `duration_s`, `schema_version`, `collector_version`, `notes`, giới hạn đã yêu cầu và lý do dừng.

- JSON được ghi với `status=running` lúc bắt đầu, rồi chốt cạnh CSV khi kết thúc. Một bản ghi còn `running` trong báo cáo ngoại tuyến có thể là phiên đang chạy hoặc phiên bị ngắt trước khi chốt.
- `label_status` ban đầu là `unknown` hoặc `pending_review`. Báo cáo chất lượng lưu số mẫu theo nhãn đã xác minh, dựa vào nhật ký.
- `real_local` dành cho hoạt động đo trên máy cá nhân đã xác minh. `controlled_local` là phép đo trên máy cá nhân trong bài thử chủ động đã cho phép. Báo cáo nhóm theo hệ điều hành.
- `sandbox_smoke_test` là dữ liệu kiểm tra luồng thu thập, gồm phiên thử có chủ đích hoặc môi trường chưa xác minh. `synthetic_test` là fixture tạo trong thư mục tạm của kiểm thử. Hai nguồn này nằm ngoài thống kê local thực.
- CSV v0.1 vẫn đọc được để kiểm tra giá trị. Cần xác minh nguồn và metadata riêng trước khi dùng telemetry cũ. Cột reset chưa có trong v0.1.

### Nhật ký sự kiện và nhãn

Mỗi sự kiện là một JSON trong `events/` bên cạnh CSV, có `session_id`, `event_start`, `event_end`, `scenario`, `label`, `source_type`, `verification_method`, `notes` và `phase`. Giờ dùng UTC và khoảng là `[event_start, event_end)`. Hai sự kiện có thể tiếp giáp. Khoảng chồng lấn, ngoài phiên, sai nguồn hoặc thiếu giờ được báo lỗi. Khoảng hợp lệ không chứa mẫu được báo riêng.

| Nhãn theo mẫu | Căn cứ |
| --- | --- |
| `normal` | Hoạt động dự kiến có nhật ký đã xác nhận. Có thể mã hóa thành 0 ở giai đoạn sau |
| `anomaly` | Sự kiện bất thường có bối cảnh và thời gian đã xác nhận. Có thể mã hóa thành 1 |
| `unknown` | Mẫu nằm ngoài khoảng đã xác minh hoặc còn thiếu căn cứ, kể cả baseline và phục hồi chưa rà soát |

Ground truth đến từ nhật ký độc lập. Mức tải, nhãn dự kiến trên CSV và điểm bất thường từ mô hình không quyết định ground truth. Các trường nhận dạng, nhãn, kịch bản và timestamp thô được giữ cho truy vết.

## SMD

`train/` và `test/` chứa tệp ASCII không header, 38 số hữu hạn phân cách bằng dấu phẩy mỗi dòng. Từng tệp mang tên `machine-<nhóm>-<chỉ số>.txt`. Tệp cùng tên trong `test_label/` có một giá trị nhị phân trên mỗi dòng, căn theo thứ tự mẫu test. `interpretation_label/` có các dòng dạng `start-end:dimension,dimension,...` theo chỉ số của nguồn. Train, test và nhãn gốc được giữ theo máy và cột gốc. Phụ lục A mô tả chu kỳ SMD một phút. Tệp gốc chỉ lưu thứ tự mẫu. [Bài báo SMD](https://netman.aiops.org/wp-content/uploads/2019/08/OmniAnomaly_camera-ready.pdf#page=10)
