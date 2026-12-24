# AGENTS.md — System Sentinel

> Quy tắc bắt buộc cho Codex và các coding agent. Phạm vi: toàn bộ repository. Kế hoạch thực thi chi tiết tại `docs/PROJECT_PLAN.md`.

## 1. Bối cảnh và mục tiêu

- Đề tài BTL môn Học máy: **Xây dựng hệ thống giám sát thông minh và phát hiện bất thường trong hoạt động của máy tính bằng học máy**.
- Tên tiếng Anh: Machine Learning-Based System Monitoring and Anomaly Detection.
- Thời gian mục tiêu: 14 ngày, triển khai theo từng giai đoạn có đầu ra và tiêu chí nghiệm thu.
- Mục tiêu chính: hiểu, tự cài đặt, kiểm chứng và đánh giá thuật toán ML; ứng dụng chỉ minh chứng khả năng đưa mô hình vào thực tế.
- Môi trường: Linux/Ubuntu, Python >= 3.11, virtualenv hoặc Conda, chạy CPU, không yêu cầu API trả phí.
- Phạm vi bắt buộc: thu thập dữ liệu thật + SMD, EDA/preprocessing, K-Means/LOF/Isolation Forest from scratch, baseline, đối chứng sklearn, thực nghiệm temporal features, và dashboard sử dụng mô hình scratch.
- Không mở rộng sang Deep Learning, dự báo sự cố, tự động sửa sự cố, quản trị đa máy hoặc an ninh mạng nếu chưa hoàn thành phạm vi chính.

## 2. Cách bắt đầu mỗi phiên làm việc

1. Đọc file này, `docs/PROJECT_PLAN.md`, `README.md`, `docs/REFERENCES.md` và `PROGRESS.md` nếu có.
2. Kiểm tra cây thư mục, Git status/diff, dependency, môi trường chạy và test hiện tại. Tôn trọng các thay đổi của người dùng.
3. Xác định giai đoạn đang được yêu cầu và giai đoạn gần nhất đã được nghiệm thu. Không khởi tạo lại dự án hoặc bỏ qua mã nguồn tốt hiện có.
4. Chia tác vụ thành thay đổi nhỏ, có thể test; triển khai thật, không chỉ viết kế hoạch hay pseudo-code.
5. Chạy kiểm thử, xác minh output và cập nhật PROGRESS.md. Nếu người dùng chỉ yêu cầu một giai đoạn, dừng ở tiêu chí nghiệm thu của giai đoạn đó.
6. Nếu được yêu cầu triển khai toàn bộ, tự chuyển sang giai đoạn tiếp theo sau khi đạt điều kiện; không cần đợi đúng ngày lịch. Các việc độc lập có thể chạy sớm, nhưng không bỏ qua dependency và quality gate.
7. Nếu bị chặn bởi quyền truy cập, dữ liệu, tài nguyên hoặc thao tác cần người dùng xác nhận, báo chính xác blocker, cung cấp câu lệnh/hướng dẫn, tiếp tục phần độc lập. Không giả định đã giải quyết.

## 3. Kiến trúc và trách nhiệm mã nguồn

Giữ cấu trúc starter hiện có, bổ sung từng phần khi đến giai đoạn phù hợp:

- `configs/`: cấu hình collector, dữ liệu, mô hình, thực nghiệm.
- `data/raw/`, `data/external/`, `data/processed/`: dữ liệu local, công khai, đã xử lý.
- `src/sentinel/collection/`: collector thụ động và I/O telemetry.
- `src/sentinel/features/`: biến đổi dữ liệu, cửa sổ theo thời gian và scaler.
- `src/sentinel/models/scratch/`: mô hình tự triển khai, không phụ thuộc thư viện ML.
- `src/sentinel/models/sklearn_models/`: mô hình đối chứng.
- `src/sentinel/evaluation/`: metric, benchmark, visualization.
- `src/sentinel/detection/`: load artifact, inference, cảnh báo và lịch sử.
- `scripts/`, `notebooks/`, `dashboard/`, `tests/`, `artifacts/`, `docs/`.

Tránh logic trùng lặp giữa notebook, CLI và dashboard: thuật toán, preprocessing và evaluation nằm trong src; notebook/script gọi lại các module này. Các module nhận config/seed, không hard-code đường dẫn máy cá nhân.

## 4. Data integrity, quyền riêng tư và an toàn

### Hai nguồn dữ liệu độc lập

- **SMD:** nguồn chính thức https://github.com/NetManAIOps/OmniAnomaly/tree/master/ServerMachineDataset. Giữ nguyên tập test và test_label; không dùng test_label để chọn máy, tham số, đặc trưng hoặc ngưỡng.
- **Local:** dùng psutil thu thông số tài nguyên tổng hợp của laptop Linux; mỗi phiên có ID, timestamp UTC, scenario và nhãn dựa trên nhật ký đã xác minh. Ưu tiên dữ liệu đa dạng, khoảng 10 giờ trở lên nếu khả thi.
- Hai dataset có schema, tần suất và mức tổng hợp khác nhau. Huấn luyện/đánh giá riêng, không dùng model SMD để dự đoán local nếu schema không tương thích.
- Download dataset có manifest nguồn, phiên bản/hash nếu có, kích thước, split policy và tiêu chí chọn máy cố định trước khi xem kết quả. Kiểm tra điều kiện sử dụng. Không ghi dữ liệu raw lớn vào Git.

### Thu thập thực tế

- Collector chỉ đọc tài nguyên (không cần root); mặc định 2 giây/mẫu, CSV theo phiên, có thể cấu hình và dừng an toàn.
- Dùng hiệu bộ đếm chia thời gian thực tế cho disk/network rate. Cảm biến không hỗ trợ, counter reset hoặc dữ liệu mất phải được phản ánh là thiếu, không tự coi là 0.
- Ghi rõ nguồn thiết bị/môi trường bằng ID phi định danh. Telemetry từ cloud/sandbox không được gọi là dữ liệu laptop của người dùng.
- Không thu tên tài khoản, nội dung tiến trình, command line, nội dung mạng, URL riêng tư, credentials hoặc log nhạy cảm.
- Dữ liệu mô phỏng/synthetic chỉ dùng cho test thuật toán hoặc kịch bản kiểm soát, phải gắn nhãn rõ; không báo cáo là sự cố tự nhiên.
- Kịch bản bất thường chủ động chỉ chạy trên máy được phép sau xác nhận của người dùng, có giới hạn tài nguyên/thời gian, guard và cơ chế hủy. Không tự stress CPU/RAM/disk, không làm đầy ổ đĩa, không tạo lưu lượng bất ngờ đến hệ thống khác.
- Mức CPU cao trong lúc train/compile có thể là bình thường. Nhãn local không được suy ra từ chính model/threshold sẽ đánh giá. Nếu chưa có căn cứ, dùng unknown; không tính ground-truth metric trên các mẫu unknown.

## 5. Quy tắc Machine Learning From Scratch

### Phân tách bắt buộc

- K-Means, LOF novelty và Isolation Forest trong `models/scratch/` tự triển khai logic cốt lõi bằng Python chuẩn + NumPy.
- Không import/call sklearn, PyOD, SciPy clustering/neighbors/model, mô hình pretrained hoặc API ML để thực hiện thay logic scratch.
- Rule-based baseline không gọi ML. Thư viện khác được phép cho chức năng ngoài algorithm core: pandas cho dữ liệu, psutil cho collector, matplotlib/plotly cho hình, sklearn cho đối chứng và metric độc lập.
- Không sao chép nguyên thuật toán từ repository tham khảo. Đọc nguyên lý/bài báo, tự triển khai và ghi nguồn. Khi dùng lại bất kỳ đoạn mã nào được phép, ghi rõ nguồn và giấy phép; không gọi mã sao chép là tự cài đặt.

### Giao diện chung

- `fit(X_train)`: học từ tập train hợp lệ.
- `anomaly_score(X)`: điểm số hữu hạn; điểm càng lớn càng bất thường.
- `predict(X)`: 0 = bình thường, 1 = bất thường; áp dụng threshold đã quyết định trước khi test.
- Kiểm tra shape, dữ liệu hữu hạn, trạng thái fit, tham số và feature count. Thông báo lỗi rõ ràng.
- Seed có thể cấu hình, test có thể tái lập. Không silently thay đổi dữ liệu đầu vào.

### Yêu cầu thuật toán

- **K-Means:** khởi tạo, assignment theo Euclidean, centroid update, xử lý cụm rỗng, max_iter/tol, inertia, anomaly score là khoảng cách đến tâm gần nhất; kiểm tra cả trường hợp điểm trùng.
- **LOF:** k-distance, k-neighbors, reachability distance, local reachability density, tỷ số mật độ; hỗ trợ đánh giá điểm mới trên reference train cố định; xử lý k không hợp lệ, điểm trùng, zero distance và tie policy. Không tạo ma trận N x N vượt ngân sách RAM, dùng chunk/batch hoặc tập reference đã định trước. Nếu giới hạn reference, đối chứng phải dùng cùng tập đó.
- **Isolation Forest:** sub-sampling, chọn đặc trưng ngẫu nhiên có khoảng biến thiên, split value, internal/external node, height limit, early termination, path length với leaf correction c(n), ensemble và anomaly score đúng quy ước. Xử lý constant feature, số mẫu nhỏ và điểm trùng.
- **Sklearn counterpart:** KMeans, LocalOutlierFactor(novelty=True), IsolationForest. Chuẩn hóa dấu điểm để “cao = bất thường”; không giả vờ hai cài đặt phải giống bitwise.

## 6. Preprocessing, split và chống data leakage

- Với local: ưu tiên split theo phiên độc lập và thứ tự thời gian, hướng tới 60/20/20 nếu đủ phiên. Với SMD: tôn trọng train/test chính thức, tách calibration/validation từ train theo thời gian.
- Khi dữ liệu train SMD không có ground truth, dùng phương thức chọn threshold không giám sát đã định trước (ví dụ quantile trên calibration hoặc giả định contamination được ghi rõ); không dùng nhãn test để tối ưu. Nếu không có validation label, không báo cáo F1 validation.
- Chỉ fit scaler, transform cần học, model trên train. Chọn tham số và threshold bằng validation/calibration phù hợp, khóa trước test. Nếu train giả định bình thường, ghi rõ và không tuyên bố đã biết ground truth khi không có nhãn.
- Không dùng label, scenario, session ID, hoặc timestamp thô làm feature.
- Temporal features chỉ dùng mẫu hiện tại/quá khứ, không lấy tương lai, không trộn qua ranh giới phiên. Cửa sổ không giao nhau giữa train/validation/test; có khoảng purge khi cần. Xử lý warm-up theo quy tắc rõ.
- So sánh F0 (instantaneous) và F1 (temporal) trên các timestamp hợp lệ chung và cùng split; cửa sổ theo tần suất của từng dataset.
- Missing values, counter reset, zero variance và scaling phải có test.
- Lưu feature schema, thứ tự cột, units, scaler, window, threshold, model, seed và version/config cùng artifact. Inference phải từ chối schema không hợp lệ; không fit bằng dữ liệu live.

## 7. Thực nghiệm và báo cáo kết quả

Xem ma trận E0–E7 tại PROJECT_PLAN. Quy tắc:

- Cùng split, feature set, tham số tương đương, tập reference và phương pháp threshold cho scratch/library. Ghi rõ sai khác triển khai.
- Ghi Precision, Recall, F1, FPR, Average Precision hoặc PR-AUC (định nghĩa rõ), ROC-AUC nếu hợp lệ, training time và inference time. Với lớp vắng hoặc metric không xác định, ghi N/A, không bịa số.
- Nếu được, đo nhiều seed và báo trung bình ± độ lệch chuẩn; nếu chỉ chạy một seed, ghi giới hạn. Không chọn seed đẹp nhất.
- Ghi số mẫu, số bất thường, split ID, cấu hình, seed, thời gian và phiên bản môi trường. Đo runtime cùng điều kiện/batch, tách fit và infer.
- Đầu ra thật tại artifacts/metrics và artifacts/figures; không hard-code kết quả vào notebook hoặc dashboard.
- Điểm theo mẫu là kết quả chính; event recall/độ trễ phát hiện là bổ sung. Không dùng point adjustment làm kết quả chính. Không dùng test để lặp tinh chỉnh.
- Đánh giá cảnh báo nhầm, trường hợp thất bại, giới hạn dataset, hiệu năng. Không tuyên bố phát hiện mọi sự cố hoặc tấn công.
- Chọn mô hình triển khai trên validation/calibration phù hợp, không chọn bằng điểm test. Nếu chưa đủ nhãn, ghi lựa chọn tạm thời và giới hạn.

## 8. Ứng dụng System Sentinel

- Chỉ bắt đầu dashboard sau khi pipeline offline và model artifact tối thiểu đã được kiểm chứng.
- Streamlit + Plotly; UI phù hợp mục tiêu demo, tránh mở rộng frontend không cần thiết.
- Overview, Anomaly Detection, Alert History, Model Evaluation.
- Real-time pipeline dùng đúng model scratch local, schema/scaler đã lưu và đặc trưng causal. Nếu chưa có local model, dùng Replay Mode có nhãn rõ hoặc trạng thái unavailable; không đánh đồng với live.
- Hiển thị warming up, stale/disconnected, missing artifact, lỗi schema, trạng thái alert đúng thực tế.
- Lưu lịch sử cảnh báo, có giới hạn dữ liệu/độ dài lịch sử. Mức cảnh báo cần có policy minh bạch, không tự gọi đó là chẩn đoán hay nguyên nhân gốc.
- Không tự sửa hệ thống hay kill process. Cảnh báo chỉ mang tính hỗ trợ.

## 9. Kiểm thử và nghiệm thu

Dùng unittest/pytest nếu có cấu hình sẵn. Có test nhỏ xác định bằng tay trước khi benchmark, test trường hợp lỗi, test tái lập seed và test tích hợp dữ liệu → feature → model → score → alert. Không chỉnh test chỉ để pass sai.

Mỗi giai đoạn cần:
- Mã nguồn thật, chạy được (hoặc ghi blocker chính xác).
- Test và lệnh tái lập.
- Artifact/check log thực tế phù hợp giai đoạn.
- README/PROGRESS.md cập nhật.
- Không tuyên bố hoàn thành nếu thiếu tiêu chí nghiệm thu.

## 10. Git và quản lý tài liệu

- Không xóa dữ liệu hoặc ghi đè thay đổi chưa commit của người dùng. Nếu repository chưa có Git, hướng dẫn hoặc khởi tạo Git local phù hợp.
- Giữ nhánh hiện tại hoặc tạo nhánh dev/feature an toàn theo yêu cầu người dùng. Không force push, reset --hard, xóa nhánh hay tạo remote/push khi chưa được cho phép.
- Commit theo milestone nhỏ, ví dụ feat(data), feat(ml), experiment, feat(dashboard), docs. Không commit môi trường ảo, raw dataset/PII/model lớn, secrets.
- PROGRESS.md mỗi mốc gồm: trạng thái, task/tiêu chí hoàn thành, file thay đổi, lệnh chạy, số mẫu/metric thật (nếu có), blocker, quyết định, mốc tiếp theo.
- Tài liệu Markdown ưu tiên tiếng Việt dễ vấn đáp, code/identifier tiếng Anh rõ ràng. Docstring giải thích công thức, input/output, edge cases và complexity.
- References: docs/REFERENCES.md; bổ sung bài báo và nguồn đã thực sự đọc.

## 11. Điều kiện thực thi ngay

Bắt đầu tại Day 1 trong `docs/PROJECT_PLAN.md`: kiểm tra dự án, chuẩn bị dataset SMD và chạy xác minh collector. Nếu ở môi trường không phải laptop người dùng, cung cấp lệnh thu thập local thay vì thu dữ liệu cloud rồi báo là dữ liệu thật. Không làm dashboard trước khi data/ML đạt gate.
