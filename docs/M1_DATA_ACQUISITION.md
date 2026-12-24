# M1 — Thu thập dữ liệu

M1 bao gồm Ngày 1–3. Đầu ra là bản SMD xác minh theo phiên bản nguồn, telemetry thụ động có metadata và nhật ký, công cụ kiểm tra chất lượng và quy trình thử tải có giới hạn.

## Dataset và môi trường

| Nguồn | Dữ liệu hiện có | Dùng cho |
| --- | --- | --- |
| SMD | 112 tệp dữ liệu từ 28 máy chủ, tải theo commit nguồn đã ghim | Benchmark trên từng máy chủ |
| `real_local` | Một phiên `coding` gồm 30 mẫu trên Dell G15 5530 chạy Windows 11 Home | Xác minh collector trên máy thật trong môi trường hiện có |
| `controlled_local` | Chưa có phiên được phép chạy | Telemetry đo trong kịch bản chủ động đã xác nhận |
| `sandbox_smoke_test` | Một phiên 10 mẫu trên host kiểm thử. Lưu tại `data/raw/smoke/` | Xác minh CLI và pipeline ghi tệp |
| `synthetic_test` | Fixture nhỏ trong thư mục tạm khi chạy unit test | Kiểm tra logic, dữ liệu hỏng và trường hợp biên |

Đợt kiểm tra ngày 24/12/2026 dùng PowerShell, Windows 11 build 22621, Python 3.14.6 trong `.venv` và psutil 7.2.2. Nhận dạng Dell G15 dựa vào hãng, model máy và sự hiện diện của pin qua CIM. Metadata dùng bí danh `sentinel-dell01`. Môi trường hiện tại chưa có bản phân phối Ubuntu trong WSL. Các mẫu Windows được báo riêng theo trường `platform`. Dữ liệu mục tiêu trên Ubuntu vẫn cần thu trực tiếp trên laptop.

## Tải và xác minh SMD

Nguồn chính thức là `NetManAIOps/OmniAnomaly` tại commit `7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4`. README và bài báo KDD 2019 mô tả dữ liệu khoảng năm tuần, 28 máy chia thành ba nhóm, train là phần trước và test là phần sau trên từng máy. Thư mục SMD có giấy phép MIT riêng. Thông báo bản quyền gốc được giữ cùng dữ liệu. [README nguồn](https://github.com/NetManAIOps/OmniAnomaly/blob/7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4/README.md) · [Giấy phép SMD](https://github.com/NetManAIOps/OmniAnomaly/blob/7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4/ServerMachineDataset/LICENSE)

`download_smd.py` đọc danh mục tệp tại commit đã pin qua GitHub API. Script tải qua HTTPS các tệp trong `ServerMachineDataset/` và bản README nguồn. Dung lượng và Git blob ID của từng tệp được đối chiếu với danh mục, sau đó ghi SHA-256 vào manifest. Mỗi yêu cầu có tối đa ba lần thử, với timeout socket 60 giây. Dữ liệu đi vào thư mục tạm cạnh đích và chỉ được chuyển vào `data/external/SMD/` khi đủ toàn bộ tệp. Khi đích đã có bản hợp lệ, script xác minh lại tại chỗ. Đích dở dang hoặc sai checksum được giữ nguyên để người dùng đối chiếu.

`validate_smd.py` đọc toàn bộ dữ liệu để kiểm tra cấu trúc, sự tương ứng theo máy, số cột, số dòng, giá trị hữu hạn, miền nhãn và chỉ số ở tệp diễn giải. Các kết quả được ghi ra JSON. Tỷ lệ lớp test chỉ phục vụ đối chiếu chất lượng. Giữ mọi split chính thức. Tập chạy nhanh cố định là `machine-1-1`, `machine-2-1` và `machine-3-1`, lấy một máy có chỉ số nhỏ nhất trong mỗi nhóm. Ba tệp train này khoảng 27,7 MB, thuận tiện cho lần chạy phát triển trên CPU. Quy tắc được ghi vào cấu hình trước khi đọc nhãn.

Tái lập từ thư mục gốc sau khi cài `requirements.txt`.

```bash
python scripts/download_smd.py
python scripts/validate_smd.py
```

Nếu máy đích không kết nối được GitHub, chạy hai lệnh ở một máy có mạng rồi chép nguyên thư mục `data/external/SMD/`, gồm cả `LICENSE`, `SOURCE_README.md` và `manifest.json`, sang máy đích. Chạy `validate_smd.py` trên máy đích để kiểm tra lại. Có thể đối chiếu tệp cụ thể với cây nguồn ở đúng commit. [Cây SMD chính thức](https://github.com/NetManAIOps/OmniAnomaly/tree/7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4/ServerMachineDataset)

## Thu telemetry thụ động

Collector dùng UTC cho timestamp và đồng hồ monotonic cho chu kỳ, thời lượng và tốc độ I/O. Mặc định lấy mẫu mỗi 2 giây, flush từng dòng, kiểm tra dung lượng trống và lưu CSV cùng JSON metadata theo phiên. Xem [định dạng và đơn vị](DATA_SCHEMA.md).

### Các lệnh đã chạy trên Windows

```powershell
.\.venv\Scripts\sentinel-collect.exe --count 10 --scenario smoke_test
.\.venv\Scripts\sentinel-collect.exe --count 30 --scenario coding --source-type real_local --device-id sentinel-dell01 --output-dir data/raw/windows --notes 'Passive verification during System Sentinel development on the Dell G15; no verified label.'
.\.venv\Scripts\python.exe scripts/validate_local_data.py
```

### Tiếp tục thu trên Ubuntu

Cài môi trường theo [README](../README.md) và chạy trong khi hoạt động thật diễn ra. Mỗi lần chạy tạo một phiên độc lập. Dùng bí danh khác nếu đổi máy.

```bash
sentinel-collect --count 10 --scenario smoke_test
sentinel-collect --source-type real_local --device-id sentinel-dell01 --output-dir data/raw/linux --scenario coding --duration 7200
python scripts/validate_local_data.py
```

Các lệnh dùng cùng CLI đã kiểm tra trên Windows. Cần chạy trên Ubuntu để xác minh hệ điều hành mục tiêu. `--duration` tính theo giây, và `Ctrl+C` chốt phiên sớm. Terminal in đường dẫn và số dòng đã lưu. Đổi `--scenario` để thu các hoạt động khác trong lịch làm việc thực tế.

| Scenario | Hoạt động ghi nhận |
| --- | --- |
| `idle` | Để máy nghỉ trong một khoảng riêng |
| `browsing` | Lướt web thông thường |
| `video` | Xem video |
| `coding` | Lập trình trên VS Code hoặc công cụ đang dùng |
| `compiling` | Biên dịch chương trình theo công việc thật |
| `ml_workload` | Chạy tác vụ ML đã dự kiến |
| `multitasking` | Dùng nhiều ứng dụng đồng thời |
| `mixed_usage` | Chuyển qua lại giữa các hoạt động |

Mục tiêu là khoảng 10 giờ phân bố qua nhiều phiên, tương đương khoảng 18.000 mẫu lý thuyết ở chu kỳ 2 giây. Ưu tiên phiên đa dạng và nhật ký rõ hơn việc kéo dài một phiên nghỉ.

## Xác minh nhãn và nhật ký

Trước khi thu, `--scenario` mô tả hoạt động. Có thể dùng `--label normal` để ghi dự kiến sau khi hiểu bối cảnh. Sau khi thu, ghi riêng kết quả rà soát bằng `record_local_event.py`. Nếu có chứng cứ cho cả phiên, có thể để công cụ dùng giờ bắt đầu và kết thúc từ metadata.

```bash
read -r -p 'Dán đường dẫn CSV đã kết thúc: ' session_csv
python scripts/record_local_event.py --session "$session_csv" --label normal --method 'Đã rà soát nhật ký làm việc và xác nhận hoạt động dự kiến'
python scripts/validate_local_data.py
```

Dùng `--start` và `--end` bằng UTC khi chỉ một khoảng đã được rà soát. `--label anomaly` yêu cầu hai mốc rõ ràng. Nếu còn thiếu căn cứ, dùng `unknown`. Phiên Windows hiện có một mục nhật ký `unknown` đã đối chiếu đủ 30 mẫu.

## Thử tải có kiểm soát

| Scenario | Giới hạn tải chủ động |
| --- | --- |
| `cpu_spike` | Một worker, vòng quay CPU có ngân sách tối đa 35 ms mỗi 100 ms |
| `memory_burst` | Tối đa 32 MiB vùng dữ liệu RAM chủ động ngoài overhead Python |
| `disk_io_burst` | Một tệp tạm, tối đa 16 MiB ghi và 16 MiB đọc. Đọc có thể đi qua cache hệ điều hành |
| `mixed_resources` | Một worker dùng đồng thời ba giới hạn trên |

Thời lượng đặt được từ 4–20 giây, mặc định 8 giây. Công cụ xem trước theo mặc định. Nhánh thực thi đòi hỏi `--execute` và một phiên `controlled_local` đang chạy trên máy được phép. Phải có ít nhất hai mẫu baseline. Công cụ kiểm tra CPU, RAM còn trống và dung lượng đĩa khi có I/O, giới hạn timeout của worker và dọn tệp tạm. CPU phải dưới 80% ở lần kiểm tra. RAM yêu cầu 512 MiB dư ngoài payload. Bài thử đĩa giữ 256 MiB dư ngoài dung lượng tệp. Khi có lỗi hoặc hủy, khoảng tải còn quan sát được giữ `unknown`.

Xem trước với một trong bốn tên kịch bản.

```bash
python scripts/simulate_scenarios.py cpu_spike
```

Sau khi chủ máy xác nhận cho phép thử, mở phiên thu riêng ở terminal thứ nhất.

```bash
sentinel-collect --source-type controlled_local --device-id sentinel-dell01 --output-dir data/raw/linux --scenario cpu_spike --duration 120
```

Đợi ít nhất hai lần lấy mẫu và chạy ở terminal thứ hai. Dán đường dẫn CSV đang chạy mà collector đã in.

```bash
read -r -p 'Dán đường dẫn CSV controlled đang chạy: ' controlled_csv
python scripts/simulate_scenarios.py cpu_spike --seconds 8 --session "$controlled_csv" --execute
```

Để collector chạy qua giai đoạn phục hồi đến khi công cụ thử trả kết quả. Sau đó nhấn `Ctrl+C` ở terminal collector và chạy `python scripts/validate_local_data.py`. Nếu cần hủy tải, nhấn `Ctrl+C` ở terminal đang chạy kịch bản trước. Nhật ký dùng giờ UTC do worker và collector ghi. Baseline và phục hồi giữ `unknown`. Chỉ khoảng thực thi thành công được đánh dấu `anomaly`, và trình kiểm tra đối chiếu khoảng đó với các mẫu thực sự thu được.

Đợt M1 hiện tại đã kiểm tra bản xem trước và các nhánh an toàn bằng unit test. Dữ liệu chủ động còn chờ xác nhận và một phiên trên môi trường mục tiêu.
