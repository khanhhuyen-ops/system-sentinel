# PROJECT_PLAN.md — System Sentinel | Lộ trình 14 ngày

> Đề tài BTL ML: Xây dựng hệ thống giám sát thông minh và phát hiện bất thường trong hoạt động của máy tính bằng học máy (Machine Learning-Based System Monitoring and Anomaly Detection).
>
> Bắt đầu từ bộ khung starter hiện có, ưu tiên dataset và thuật toán from scratch; tuân thủ AGENTS.md tại root. Kế hoạch là thứ tự triển khai, không phải yêu cầu chờ đủ 14 ngày. Ước lượng 3–5 giờ chủ động mỗi ngày, thu thập dữ liệu nền khi có điều kiện; tiến độ có thể thay đổi theo dữ liệu, tài nguyên và rubric giảng viên.

## 1. Mục tiêu và câu hỏi nghiên cứu

- RQ1: Phát hiện bất thường bằng ML có cải thiện so với ngưỡng cố định/baseline trên dataset đã xác định không?
- RQ2: K-Means, LOF, Isolation Forest có khác biệt thế nào về khả năng phát hiện, cảnh báo nhầm và tốc độ?
- RQ3: Phiên bản tự triển khai so với Scikit-learn về chất lượng, tính nhất quán và hiệu năng như thế nào?
- RQ4: Temporal Feature Engineering có cải thiện kết quả so với thông số tức thời không?

Phạm vi bắt buộc: dataset SMD + dữ liệu laptop thực tế, 3 cặp scratch/sklearn, rule-based baseline, đánh giá độc lập, ablation F0/F1, dashboard dùng mô hình scratch tốt nhất phù hợp local, tài liệu báo cáo/vấn đáp.

## 2. Trạng thái khởi tạo và chiến lược tiến độ

Bộ starter đã có collector đọc CPU/RAM/Swap/Disk/Network/process count, cấu hình TOML, test cơ bản, cấu trúc module và requirements. Các kết quả smoke test trước đây chỉ áp dụng cho môi trường tạo starter; chạy lại trước khi xác nhận trên laptop.

| Mốc | Ngày | Đầu ra cần nghiệm thu |
|---|---|---|
| M1 | 1–3 | Dataset SMD, collector ổn định, dữ liệu local có nhật ký và nhãn đáng tin cậy |
| M2 | 4–5 | EDA, data quality, split, data/feature pipeline |
| M3 | 6–9 | K-Means, LOF, Isolation Forest scratch + kiểm thử + sklearn counterpart |
| M4 | 10–11 | Benchmark, ablation, lựa chọn model, artifact và biểu đồ |
| M5 | 12 | Ứng dụng Streamlit, live/replay rõ ràng |
| M6 | 13–14 | QA, tái lập thực nghiệm, báo cáo, slide, demo, vấn đáp |

**Ưu tiên khi có nguy cơ trễ:** độ đúng thuật toán, dataset và đánh giá luôn trước UI; giảm trang/phần tùy chọn, số máy benchmark hoặc số seed theo tiêu chí công khai. Không bỏ test, data quality hoặc bịa số liệu. Nếu dữ liệu local chưa đủ, tiếp tục phần độc lập trên SMD và test nhỏ, giữ trạng thái local chưa hoàn thành.

## 3. Kế hoạch chi tiết từng ngày

### Day 1 — Kiểm tra dự án, chuẩn bị thu thập và dataset SMD

**Mục tiêu:** xác lập môi trường có thể chạy lại, nguồn dữ liệu chính thức và collector thụ động.

- [ ] Đọc AGENTS, README, plan và references; kiểm tra git status.
- [ ] Kiểm tra Python >=3.11, tạo/kiểm tra môi trường cô lập, cài dependencies cần cho giai đoạn.
- [ ] Chạy lại unit test collector, kiểm tra schema, tốc độ, timestamp và xử lý Ctrl+C.
- [ ] Tạo công cụ tải SMD từ nguồn chính thức (kiểm tra điều kiện sử dụng, không tải file ngoài mục tiêu tùy tiện).
- [ ] Kiểm tra cấu trúc train/test/test_label, kích thước file, chiều dữ liệu, bản ghi bất thường.
- [ ] Tạo data manifest và tiêu chí chọn máy benchmark phù hợp khả năng máy; không dùng kết quả test để chọn.
- [ ] Chuẩn bị câu lệnh thu dữ liệu local, nhật ký phiên và PROGRESS.md.

**Output:** script tải/kiểm tra dataset, manifest nguồn và checksum nếu khả thi, hướng dẫn collector, log smoke test.
**Gate:** collector có test pass hoặc blocker đã xác định; SMD có nguồn hợp lệ và pipeline đọc đúng file hoặc ghi rõ chưa tải được.
**Commit gợi ý:** feat(data): initialize dataset acquisition and collection workflow.

### Day 2 — Thu thập dữ liệu bình thường

- [ ] Thu các phiên idle, browsing, xem video, VS Code, compile, Python/ML và multitasking nếu thực sự thực hiện.
- [ ] Ghi ID phiên, scenario, thời gian, điều kiện hoạt động, nhãn dựa vào nhật ký.
- [ ] Kiểm tra timestamp, khoảng lấy mẫu, duplicate, sensor unavailable, counter reset và độ dài phiên.
- [ ] Sửa collector khi phát hiện lỗi; không thu thông tin riêng tư.
- [ ] Tiếp tục thu nền trong các ngày tiếp theo. Mục tiêu khoảng 10 giờ trở lên trên nhiều phiên, không tạo mẫu giả cho đủ số.

**Output:** CSV local tách phiên, session journal, thống kê số mẫu/thời lượng, collector test.
**Gate:** có ít nhất một phiên hợp lệ thực sự từ laptop trước khi coi local collector đã được xác minh. Nếu chưa truy cập laptop, ghi pending và cung cấp lệnh chạy cho người dùng; dữ liệu sandbox chỉ dùng smoke test.

### Day 3 — Tình huống kiểm thử bất thường và xác minh nhãn

- [ ] Xác định kịch bản kiểm soát tải CPU/RAM, I/O, thay đổi đồng thời tài nguyên; mô tả hành vi ngoài dự kiến.
- [ ] Viết công cụ kiểm thử có giới hạn tài nguyên/thời gian và hủy an toàn. Mặc định không chạy tải gây ảnh hưởng trước khi có người dùng xác nhận.
- [ ] Thu các phiên đã được phép và ghi chính xác thời điểm bắt đầu/kết thúc, điều kiện, nguồn simulated/observed.
- [ ] Rà soát nhãn normal/anomaly/unknown theo nhật ký và bối cảnh. Tải cao không tự động là anomaly.
- [ ] Kiểm tra tỷ lệ lớp, số phiên độc lập và độ đa dạng. Thu bổ sung khi thiếu.
- [ ] Hoàn thiện data-quality report; không xem nhãn test SMD để tối ưu cấu hình.

**Output:** kịch bản an toàn, session labels và báo cáo chất lượng local.
**Gate M1:** nguồn và dữ liệu đã xác minh, khác biệt giữa local, SMD và mô phỏng được ghi rõ. Nếu nhãn/local chưa đủ, chỉ đánh dấu phần đó BLOCKED; vẫn làm M2/M3 trên dữ liệu có sẵn.

### Day 4 — Exploratory Data Analysis

- [ ] Viết notebook 01_eda gọi module src, chạy trên SMD và local riêng biệt.
- [ ] Thống kê mẫu, missing, duplicate, min/max, phân vị, tỷ lệ lớp khi có nhãn phù hợp.
- [ ] Histogram, boxplot, correlation matrix, time series, biến động trong từng phiên.
- [ ] So sánh các kịch bản trên tập phát triển có nhãn; không sử dụng test để quyết định feature/hyperparameter.
- [ ] Đánh giá schema/unit, phân phối theo máy/phiên, khả năng mất cân bằng và giả định train bình thường.

**Output:** notebook EDA, hình ảnh/summary tái lập, nhận xét dữ liệu và giới hạn.
**Gate:** EDA chạy không phụ thuộc dữ liệu test trong quá trình lựa chọn tiếp theo.

### Day 5 — Preprocessing, split và Feature Engineering

- [ ] Tách train/validation/test theo thời gian hoặc phiên; giữ test chính thức của SMD.
- [ ] Với SMD chưa có nhãn train, định nghĩa calibration không giám sát; với local dùng validation đã gắn nhãn nếu khả thi.
- [ ] Fit scaler và transform cần học chỉ bằng train; xác định chính sách missing, outlier input, zero variance.
- [ ] F0: instant features. F1: rolling mean/std/min/max, diff/rate, lag có ý nghĩa.
- [ ] Tạo causal rolling window theo sampling rate và từng phiên; purge ranh giới split, loại warm-up hợp lý.
- [ ] Lưu schema, split/mapping timestamp, scaler và feature version. F0/F1 phải có tập đánh giá timestamp giao nhau để ablation công bằng.
- [ ] Test data leakage, feature order, thiếu dữ liệu, timestamp out-of-order, cửa sổ đầu phiên.

**Output:** feature pipeline trong src, config, split manifest, processed data, test preprocessing.
**Gate M2:** fit/transform không truy cập test; cửa sổ causal, schema xác định, split tái lập. Không tiếp tục huấn luyện chính thức nếu chưa qua gate.

### Day 6 — K-Means From Scratch

- [ ] Triển khai init, Euclidean distances, assignments, centroid update, empty cluster, convergence/tol, inertia, random_state.
- [ ] Anomaly score = khoảng cách đến tâm gần nhất; thiết lập threshold theo calibration.
- [ ] Test bằng dữ liệu nhỏ/tâm cụm có thể tính tay, kiểm tra shape và k hợp lệ.
- [ ] Viết sklearn counterpart, cùng số cụm và thiết lập tương đương.
- [ ] So sánh điểm score/centroid (cho phép hoán vị ID cụm), không dùng test để fine-tune.

**Output:** kmeans scratch, wrapper đối chứng, unit tests, kiểm chứng nhỏ và docstring công thức.
**Gate:** test logic hội tụ, điểm ngoại lai, seed và trường hợp biên đạt.

### Day 7 — LOF From Scratch

- [ ] Triển khai distances, k-neighbors, k-distance, reachability distance, LRD, LOF.
- [ ] Hỗ trợ novelty scoring trên mẫu mới với train reference cố định.
- [ ] Xử lý tie policy, duplicate, zero distance, k/shape không hợp lệ.
- [ ] Thiết kế chunk/batch hoặc reference subset đã định trước để tránh N x N vượt RAM.
- [ ] Viết sklearn LOF(novelty=True) counterpart, cùng k/reference/metric.
- [ ] Kiểm chứng trên các cụm mật độ khác nhau, mẫu mới và trường hợp trùng.

**Output:** lof scratch + sklearn wrapper, test, ghi chú complexity, kết quả đối chứng nhỏ.
**Gate:** score mẫu mới hợp lệ, không dùng query để thay train reference; điểm cao hơn cho điểm cục bộ bất thường trong test thiết kế.

### Day 8 — Isolation Tree From Scratch

- [ ] Thiết kế internal/external node.
- [ ] Chọn đặc trưng có biến thiên và split ngẫu nhiên.
- [ ] Xây dựng tree bằng đệ quy với height limit/early termination.
- [ ] Lưu leaf size, tính path length và correction c(n).
- [ ] Test tree nhỏ, tính tay path, dữ liệu hằng số/duplicate và sample size nhỏ.
- [ ] Ghi công thức và complexity phục vụ vấn đáp.

**Output:** isolation_tree module, unit test và minh họa đường đi trên tập test nhỏ.
**Gate:** xây cây không lặp vô hạn, path length/correction hợp lý.

### Day 9 — Isolation Forest From Scratch

- [ ] Xây ensemble nhiều tree, sub-sampling, n_estimators, max_samples và seed.
- [ ] Tính expected path length và score theo thuật toán gốc; tái sử dụng Isolation Tree.
- [ ] Khóa threshold dựa trên calibration, dự đoán 0/1.
- [ ] Viết sklearn counterpart; thống nhất chiều anomaly score.
- [ ] Test deterministic seed, dữ liệu nhiều chiều, biên và inference mẫu mới.
- [ ] Hoàn thiện baseline rule-based, cố định ngưỡng trước test.

**Output:** 3 cặp mô hình scratch/sklearn, rule-based baseline, test thuật toán.
**Gate M3:** các module scratch không dùng thư viện ML thay logic; API fit/anomaly_score/predict đồng nhất; test logic pass hoặc ghi rõ hạn chế cần sửa trước benchmark.

### Day 10 — Benchmark E0–E6

- [ ] Xác nhận config, feature set, seed, split/reference trước test.
- [ ] Fit từng mô hình trên từng dataset độc lập.
- [ ] Lựa chọn tham số/ngưỡng chỉ trên validation/calibration; nếu có nhãn thiếu, khai báo phương thức không giám sát.
- [ ] Đánh giá test độc lập và lưu output trực tiếp bằng script.
- [ ] Tính Precision, Recall, F1, FPR, AP/PR-AUC, ROC-AUC nếu hợp lệ; confusion matrix, training/inference time.
- [ ] Chạy nhiều seed nếu tài nguyên cho phép; ghi N/A nếu thiếu lớp, ghi giới hạn nếu chỉ một seed.
- [ ] Lưu metrics, config, phiên bản môi trường, số mẫu, split ID, seed, runtime.

**Output:** script train/evaluate, notebook đối chứng, metrics files, figures, lưu log.
**Gate:** từng số liệu có thể truy về run và dataset cụ thể; không bịa số hay dùng test cho tuning.

### Day 11 — E7 Ablation Study, phân tích và đóng băng model

- [ ] So sánh F0 với F1 trên cùng split/reference và timestamp hợp lệ chung, ít nhất cho mô hình scratch trọng tâm; mở rộng nếu đủ tài nguyên.
- [ ] Phân tích false positives, false negatives, case CPU cao bình thường, giới hạn nhãn và nguồn dữ liệu.
- [ ] Phân tích trade-off chất lượng, latency, memory giữa scratch/sklearn.
- [ ] Chọn model scratch local dựa trên validation và điều kiện chạy thực tế; ghi rõ khi chỉ là lựa chọn tạm thời.
- [ ] Lưu feature schema/scaler/window, threshold, model, seed, version và config.
- [ ] Xây test load artifact → transform → inference, replay tập mẫu chưa học.
- [ ] Hoàn thiện hình ảnh và bảng đánh giá dùng cho báo cáo.

**Output:** ablation metrics, selected-model manifest, artifact và test inference.
**Gate M4:** model local đã fit/validate nếu có đủ dữ liệu; nếu thiếu local, dashboard chỉ được replay hoặc unavailable, không gọi SMD model là local. Các metric thực nghiệm không thay đổi tùy hứng sau khi đóng băng.

### Day 12 — Dashboard Streamlit + Plotly

- [ ] Xây pipeline collector/CSV reader → feature transform → saved scratch model → score → alert.
- [ ] Overview: CPU/RAM/Disk/Network, biểu đồ, trạng thái collector/model và cảnh báo.
- [ ] Anomaly Detection: chuỗi score, threshold, highlight thời điểm bất thường và đặc trưng biến động đáng kể (không khẳng định nguyên nhân gốc).
- [ ] Alert History: timestamp, score, severity, filter, export CSV, lịch sử giới hạn.
- [ ] Model Evaluation: tải bảng/biểu đồ từ artifact thật, phân biệt dataset và phiên bản.
- [ ] Replay Mode có nhãn rõ; xử lý warm-up, disconnected, stale data, missing model/schema mismatch.
- [ ] Kiểm tra UI desktop và tình huống không có dữ liệu. Ưu tiên đơn giản, theme nhẹ.

**Output:** dashboard chạy local, hướng dẫn launch, integration test luồng dự đoán.
**Gate M5:** ứng dụng không dùng dữ liệu giả để che lỗi; model/metrics thực sự được load, trạng thái thiếu dữ liệu hiển thị đúng.

### Day 13 — QA, kiểm thử local và tái lập

- [ ] Chạy toàn bộ test, sửa lỗi tái hiện được.
- [ ] Kiểm thử collector và inference trên laptop nếu người dùng có thể chạy; thử normal, controlled test được xác nhận và replay.
- [ ] Kiểm tra false alerts, stale stream, lỗi schema, process/permission edge case và recovery.
- [ ] Đo tốc độ cập nhật/dự đoán so với chu kỳ lấy mẫu, ghi overhead nếu đo được.
- [ ] Kiểm thử cài đặt sạch, lệnh tải dữ liệu, pipeline train/evaluate và dashboard launch.
- [ ] Rà soát Git, dependency, .gitignore, privacy và tài liệu. Không đẩy raw data/model lớn lên remote.
- [ ] Ghi lỗi chưa giải quyết và cách tái hiện.

**Output:** QA checklist, test log, hướng dẫn tái lập, bug fixes, kết quả đo thực tế.
**Gate:** không còn lỗi blocker đã biết đối với luồng demo bắt buộc, hoặc nêu chính xác giới hạn nếu chưa xử lý được.

### Day 14 — Báo cáo, slide và chuẩn bị bảo vệ

- [ ] Soạn báo cáo: đặt vấn đề, lý thuyết, dữ liệu, thiết kế scratch, thực nghiệm, ablation, ứng dụng, hạn chế, kết luận.
- [ ] Trích dẫn bài báo và nguồn repo đã thực sự dùng; kiểm tra giấy phép.
- [ ] Trình bày công thức, pseudocode và giải thích mã nguồn K-Means, LOF, Isolation Tree/Forest.
- [ ] Tạo slide hoặc nguồn nội dung slide, bảng và hình từ artifact thực tế.
- [ ] Kịch bản demo ngắn có live nếu đã xác minh hoặc replay nếu không có local data/model.
- [ ] Chuẩn bị câu hỏi vấn đáp: tự cài đặt, LOF novelty, c(n), tiền xử lý, split, data leakage, anomaly score/threshold, FPR, class imbalance, ablation.
- [ ] Hoàn thiện README, PROGRESS, release checklist và phạm vi đã hoàn thành.
- [ ] Kiểm tra lại yêu cầu giảng viên nếu rubric đã được cung cấp.

**Output:** báo cáo, slide/nội dung slide, kịch bản demo, câu hỏi vấn đáp, repository sẵn để bàn giao.
**Gate M6:** toàn bộ bằng chứng và artifact có thật; báo cáo chỉ kết luận những gì được hỗ trợ bởi thực nghiệm. Nếu thiếu tiêu chí nào phải ghi “chưa hoàn thành”, không tuyên bố 100%.

## 4. Ma trận thực nghiệm chính

| ID | Model | Triển khai | Feature |
|---|---|---|---|
| E0 | Rule-based | Tự cài đặt, không ML | F0, ngưỡng cố định/quantile calibration xác định trước |
| E1 | K-Means | Python/NumPy scratch | F0 |
| E2 | K-Means | sklearn | F0 |
| E3 | LOF novelty | Python/NumPy scratch | F0 |
| E4 | LOF novelty | sklearn novelty=True | F0 |
| E5 | Isolation Forest | Python/NumPy scratch | F0 |
| E6 | Isolation Forest | sklearn | F0 |
| E7 | Ablation | Ít nhất mô hình scratch trọng tâm; mở rộng các cặp nếu đủ tài nguyên | F0 vs F1 |

Chạy SMD và local độc lập. Nếu có thể, chạy nhiều seed, ghi mean/std và số lần chạy. Threshold và lựa chọn model phải được khóa trước test. Test dùng báo cáo cuối, không phải vòng chọn tham số. Baseline SMD dùng các ngưỡng có thể áp dụng với feature của SMD, không giả định tên cột CPU/RAM.

**Bảng kết quả mỗi experiment:** dataset, machine/session set, split ID, feature version, n_train, n_test, n_anomaly_test (nếu có nhãn), algorithm/version, seed, parameters, threshold policy/value, precision, recall, F1, FPR, AP/PR-AUC definition, ROC-AUC, fit_time_s, inference_time_ms, batch_size, status, limitations. Nếu chưa chạy thì NOT_RUN; nếu bị chặn thì BLOCKED, không điền số giả.

## 5. Định nghĩa Done cuối kỳ

- [ ] Nguồn SMD và local rõ ràng, manifest hợp lệ; dữ liệu local được xác minh trên máy thật.
- [ ] EDA có thể chạy lại, tách split không leakage, schema và window causal.
- [ ] 3 mô hình scratch Python/NumPy có unit test và giải thích nguyên lý.
- [ ] 3 phiên bản sklearn và baseline đối chứng độc lập.
- [ ] E0–E6, E7 có kết quả thật hoặc ghi rõ phần thiếu; đánh giá cả hai dataset nếu khả thi.
- [ ] Artifact local model có đủ preprocessing/schema/threshold và load được.
- [ ] Dashboard sử dụng model scratch tương thích; phân biệt live với replay, xử lý warm-up và lỗi.
- [ ] README, lệnh cài đặt/chạy/test/train/evaluate đã xác minh.
- [ ] Báo cáo, slide hoặc nguồn nội dung slide, demo, vấn đáp.
- [ ] Không chứa raw data nhạy cảm, secrets, môi trường ảo hoặc output khổng lồ trên Git.
- [ ] PROGRESS.md, source references, test logs và giới hạn thực nghiệm đã cập nhật.

## 6. Cách Codex báo cáo tiến độ

Mỗi phiên cập nhật PROGRESS.md theo cấu trúc:

- Giai đoạn/ngày và trạng thái: NOT_STARTED | IN_PROGRESS | BLOCKED | DONE.
- Checklist đã hoàn thành và gate đã đạt/chưa đạt.
- File/module thay đổi.
- Lệnh thực hiện và kết quả test thực tế.
- Dataset/metric/figures và vị trí artifact (nếu có).
- Blocker, rủi ro, giới hạn hoặc quyết định cần người dùng xác nhận.
- Commit (nếu đã tạo) và công việc tiếp theo.

Khi người dùng chỉ yêu cầu “Thực hiện Day N” hoặc “Thực hiện Mốc M”, thực thi đúng phạm vi đó, không vội hoàn thành toàn bộ dự án. Khi tất cả mốc được yêu cầu, tự tiến hành theo thứ tự và gate.

## 7. Nguồn tham khảo chính

Chi tiết tại docs/REFERENCES.md; các link chính:

- Dataset SMD: https://github.com/NetManAIOps/OmniAnomaly/tree/master/ServerMachineDataset
- Benchmark tùy chọn: https://github.com/Numenta/NAB
- Telemetry: https://github.com/giampaolo/psutil
- Kiến trúc: https://github.com/Argho009/realtime-system-anomaly-detection
- K-Means ứng dụng monitoring: https://github.com/netdata/netdata/blob/master/src/ml/README.md
- K-Means scratch: https://github.com/tugot17/K-Means-Algorithm-From-Scratch
- LOF reference: https://github.com/damjankuznar/pylof
- Isolation Forest reference: https://github.com/xhan0909/isolation_forest

Tài liệu tham khảo phục vụ hiểu thuật toán và ứng dụng; không sao chép mã nguồn có sẵn rồi coi là tự cài đặt. Kiểm tra quyền sử dụng và trích nguồn thực sự sử dụng.

**Hành động đầu tiên: Day 1.** Chạy kiểm tra starter, chuẩn bị tải và xác minh SMD, xác minh collector, bắt đầu dữ liệu local khi có máy thật. Đừng nhảy sang dashboard.
