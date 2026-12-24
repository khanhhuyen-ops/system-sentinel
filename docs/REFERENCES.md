# Tài liệu tham khảo

## Nguồn đã đối chiếu trong M1

- Ya Su và cộng sự, *Robust Anomaly Detection for Multivariate Time Series through Stochastic Recurrent Neural Network*, KDD 2019. Bảng 4 mô tả quy mô và tỷ lệ nhãn tham chiếu của SMD. [Bài báo tác giả](https://netman.aiops.org/wp-content/uploads/2019/08/OmniAnomaly_camera-ready.pdf)
- README của OmniAnomaly mô tả bốn thư mục, ba nhóm máy và chính sách chia train/test. Tệp `LICENSE` riêng trong SMD nêu giấy phép MIT và được lưu theo dữ liệu tải về. [README đã ghim phiên bản](https://github.com/NetManAIOps/OmniAnomaly/blob/7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4/README.md) · [Giấy phép SMD](https://github.com/NetManAIOps/OmniAnomaly/blob/7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4/ServerMachineDataset/LICENSE)
- Tài liệu psutil cho biết lần đọc khởi tạo của `cpu_percent(interval=None)` cần bỏ qua. Collector dùng `nowrap=False` để có thể quan sát bộ đếm giảm. [API psutil](https://psutil.readthedocs.io/stable/)
- Các dự án tham khảo cách tổ chức dữ liệu giám sát và tài nguyên hệ thống. [system-resource-monitor](https://github.com/Vyogami/system-resource-monitor) · [Spare Cores Resource Tracker](https://github.com/SpareCores/resource-tracker) · [Netdata](https://github.com/netdata/netdata) · [Realtime System Anomaly Detection](https://github.com/Argho009/realtime-system-anomaly-detection)

## Nguồn cho các mốc sau

Chủ động viết thuật toán dựa trên nguyên lý. Kiểm tra giấy phép trước mọi lần tái sử dụng mã.

- https://github.com/Argho009/realtime-system-anomaly-detection — kiến trúc, temporal features.
- https://github.com/SoKierkegaard/process-anomaly-detector — giám sát tiến trình và giao diện.
- https://github.com/raheshcse/system-health-monitor — tích hợp ứng dụng.
- https://github.com/netdata/netdata/blob/master/src/ml/README.md — K-Means trong observability.
- https://github.com/giampaolo/psutil — collector.
- https://github.com/tugot17/K-Means-Algorithm-From-Scratch — K-Means.
- https://github.com/damjankuznar/pylof — LOF (GPL-2.0, không sao chép).
- https://github.com/xhan0909/isolation_forest — Isolation Forest tự cài đặt.
- https://github.com/tianqwang/isolation-forest-from-scratch — đối chiếu.
- https://github.com/Numenta/NAB — benchmark bổ sung.
