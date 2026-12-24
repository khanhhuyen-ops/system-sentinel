# Data schema v0.1
| Cột | Đơn vị / ý nghĩa |
| --- | --- |
| timestamp_utc | ISO 8601 UTC |
| session_id | UUID phiên |
| scenario | tên kịch bản do người thu thập đặt |
| label | unknown / normal / anomaly; nhãn của kịch bản, cần xác minh |
| sample_interval_s | giây thực tế giữa các lần lấy mẫu |
| cpu_percent | % CPU toàn hệ thống |
| ram_percent | % RAM sử dụng |
| ram_available_bytes | byte RAM khả dụng |
| swap_percent | % swap sử dụng |
| disk_read_bytes_s / disk_write_bytes_s | byte/giây (hiệu bộ đếm / thời gian) |
| net_recv_bytes_s / net_sent_bytes_s | byte/giây (hiệu bộ đếm / thời gian) |
| process_count | tổng số PID tại thời điểm lấy mẫu |

Một bản ghi là một mẫu tài nguyên toàn máy, không phải từng tiến trình. Các cột nhận dạng, scenario, label không được dùng làm feature. Dữ liệu thiếu không mặc định thành 0. Tách các phiên theo hoạt động dự kiến và ghi nhật ký nếu trạng thái thay đổi. Chưa có mô phỏng bất thường trong phiên bản khởi tạo.
