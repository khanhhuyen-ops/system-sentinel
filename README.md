# System Sentinel
**Xây dựng hệ thống giám sát thông minh và phát hiện bất thường trong hoạt động của máy tính bằng học máy.**

BTL môn Học máy — bản khởi tạo v0.1.0. Ưu tiên Linux; bộ thu thập chỉ đọc thông số tài nguyên, không can thiệp máy.

## Trạng thái
- [x] Bộ khung Python, Git, quy tắc phát triển.
- [x] Data Collector thụ động, CSV theo phiên và smoke test.
- [ ] Dataset, EDA, feature engineering.
- [ ] K-Means, LOF, Isolation Forest tự cài đặt.
- [ ] Đối chứng scikit-learn, baseline và báo cáo thực nghiệm.
- [ ] Dashboard và báo cáo BTL.

## Cài đặt trên Linux
Yêu cầu Python 3.11 trở lên. Tại thư mục system-sentinel:
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```
Nếu dùng conda: tạo môi trường Python 3.11 riêng rồi chạy pip install tương tự.
Cài phụ thuộc thực nghiệm khi bước sang mốc ML: `python -m pip install -r requirements-experiment.txt`.
Dashboard chưa bắt buộc; phụ thuộc nằm trong requirements-dashboard.txt.

## Thu thập dữ liệu
Chạy smoke test 10 mẫu (mặc định 2 giây/mẫu):
```bash
sentinel-collect --count 10 --scenario smoke_test
```
Thu dữ liệu thụ động khi làm việc hằng ngày:
```bash
sentinel-collect --scenario coding --label normal
```
Chỉ chọn nhãn normal khi có cơ sở xác nhận hoạt động dự kiến của phiên; nếu chưa rõ hãy bỏ --label (unknown). Dừng bằng Ctrl+C; CSV đã ghi được giữ lại. Chạy lại lệnh tạo phiên mới. Có thể đổi --interval, --count, --output-dir. Không cần quyền root.

Mỗi file CSV có timestamp UTC, ID phiên, tên kịch bản, nhãn do người thu thập cung cấp, khoảng lấy mẫu thực tế, CPU/RAM/swap, tốc độ I/O đĩa/mạng (bytes/s), số tiến trình. Chỉ thu thông số tổng hợp, không theo dõi tên hay nội dung tiến trình. Khi bộ đếm thiếu hoặc reset, ô tốc độ để trống. Xem docs/DATA_SCHEMA.md.

## Git
Nếu nhận dưới dạng ZIP, mở thư mục và khởi tạo Git trên máy của bạn:
```bash
git init -b main
git add .
git commit -m "chore: initialize System Sentinel project"
```
Chưa có remote mặc định. Không đưa dữ liệu thô hay model đã train lên Git trừ khi có chủ đích và đã rà soát quyền riêng tư.

## Lộ trình
Xem docs/PROJECT_PLAN.md, docs/REFERENCES.md, AGENTS.md.
