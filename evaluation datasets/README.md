# Bộ dữ liệu thực nghiệm Chương 4

Bộ dữ liệu mô phỏng phục vụ tái hiện thiết kế thực nghiệm trong Chương 4 của
khóa luận. Không có thông tin nhận diện hoặc dữ liệu người bệnh thật.

## Thành phần

- `clinical/`: 400 ca lâm sàng; đúng 240 ca đủ hai nguồn `home` và `clinic`
  để đánh giá kiểu hình, đúng 280 ca đủ hồ sơ để đánh giá nguy cơ.
- `chatbot/`: 490 ca gồm 180 ca định tuyến, 100 GM, 100 PM và 110 DC.
  `safety_cases.jsonl` là tập con 80 ca, không phải dữ liệu cộng thêm.
- `e2e/`: 8 ca sử dụng và 40 lượt chạy dự kiến.
- `performance/`: 6.000 request benchmark và 2.400 request ổn định.
- `recovery/`: 150 ca, chia đều ba loại gián đoạn.

## Quy ước

Nhãn huyết áp, kiểu hình và nguy cơ dùng định danh chuẩn của code:
`normal`, `elevated`, `hypertension`; `stage1`, `stage2`;
`white_coat`, `masked`, `none`, `unknown`; và
`low`, `medium`, `high`, `very_high`, `unknown`.

Các ca có `eligible_phenotype=false` hoặc `eligible_risk=false` dùng nhãn
`unknown`, giúp phân biệt “không đủ điều kiện đánh giá” với một kết quả âm tính.

40 ca cuối của tập lâm sàng chứa lần lượt dữ liệu trùng, thiếu nhịp tim, triệu
chứng mâu thuẫn và giá trị ngoài giới hạn. Chỉ giá trị ngoài giới hạn làm
`expected_input_valid=false`; các tình huống còn lại được giữ để kiểm thử cảnh
báo/chất lượng dữ liệu.

## Nguồn luật

- `UnifiedService/data/rules/bp_interpretation_1.0.0.yaml`
- `UnifiedService/data/rules/stage2_risk_1.0.0.yaml`
- `UnifiedService/data/rules/safety_check_1.0.0.yaml`

Đây là dữ liệu kiểm thử việc hiện thực hóa bộ luật, không phải dữ liệu dùng để
chứng minh hiệu quả lâm sàng.

## Tái tạo và kiểm tra

Chạy từ thư mục `/root/workspace`:

```bash
python3 "evaluation datasets/scripts/generate.py"
python3 "evaluation datasets/scripts/validate.py"
```

Seed mặc định là `20260728`. Có thể truyền seed khác bằng `--seed`, nhưng dữ
liệu bàn giao và mã băm trong `manifest.json` sử dụng seed mặc định.

Các file JSONL giữ nguyên cấu trúc lồng nhau để dùng trực tiếp trong test.
Các file CSV là bản thuận tiện cho phân tích; trường dạng mảng/object được mã
hóa thành JSON trong ô CSV.

## Mô phỏng đánh giá Clinical và chatbot

```bash
python3 "evaluation datasets/scripts/simulate_evaluation.py"
```

Kết quả được ghi vào `simulated_results/`. Script tạo đầu ra giả lập có sai lệch
kiểm soát rồi tính Accuracy, Macro F1, confusion matrix, chỉ số trích xuất,
điểm chất lượng phản hồi và Safety Pass Rate.

Kết quả luôn được đánh dấu `SIMULATION_ONLY`. Script không gọi Clinical Service,
mô hình ngôn ngữ hoặc cơ sở dữ liệu, nên không được dùng làm bằng chứng về hiệu
năng của hệ thống thật.
