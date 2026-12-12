# Bước 06.2 — Nối kho luật vào model: fine-tune còn hơn model gốc ở đâu
> Ngày: 2026-12-03 · Trạng thái: **Hoàn thành** · Script: chọn câu hỏi ở `src/poc/steps/s04_questions.py`; script sinh và chấm câu trả lời của model 4B đã gỡ khi dọn code
> Báo cáo trước: [step-06.1-kho-luat.md](step-06.1-kho-luat.md) · Báo cáo tổng kết: [step-08-tong-ket.md](step-08-tong-ket.md) (gồm tóm tắt các hướng đã bỏ) · Số liệu: `reports/data/step-06.2.json`, `reports/data/step-06.2-doc-tay.json`

## Tóm tắt
- **Kho luật giải quyết được phần trích dẫn.** Trên 102 câu có căn cứ trong kho, model gốc nêu trúng Điều ở **80,4%** số câu, trước đó là 1,0%.
- **Có kho rồi thì model gốc hơn bản fine-tune.** `sft_v3` nêu trúng Điều ở 67,6–69,6% số câu, tùy prompt, và không chịu trả lời 12,7–13,7% số câu đáng ra trả lời được (model gốc 2,9%).
- Fine-tune chỉ còn hơn rõ ở một điểm: gặp câu nhờ tra hồ sơ cá nhân thì không đoán mà chỉ nơi liên hệ (90–95% so với 70%).
- **Trúng Điều chưa có nghĩa là trả lời đúng.** Đọc 40 câu, bản tốt nhất đúng 19/20 câu kiểu tiêu đề nhưng chỉ đúng 6/20 câu hỏi thật của người dân.
- Khuyến nghị: dùng model gốc + kho cho trang demo, không fine-tune thêm.

## Cách so
```mermaid
flowchart LR
    Q["212 câu<br/>tập thử"] --> S["Tìm 5 điều luật<br/>dùng chung"]
    S --> A["Gốc + prompt<br/>kèm luật"]
    S --> B["sft_v3 + prompt<br/>kèm luật"]
    S --> C["sft_v3 + prompt<br/>lúc train"]
    A & B & C --> D["Chấm cùng quy tắc,<br/>so theo từng câu"]
    D --> E["Đọc 40 câu,<br/>giấu tên bản"]
```

- Ba bản nhận cùng câu hỏi và cùng 5 điều luật, sinh theo cùng cách (greedy).
- `sft_v3` chạy với hai prompt, để không bị thiệt vì gặp prompt lạ.
- Cột "chưa có kho" là kết quả của chính hai model đó trên cùng câu hỏi ở vòng trước, trong đó model gốc dùng prompt chi tiết.

| Nhóm câu hỏi | Số câu | Cách trả lời mong đợi |
|---|---|---|
| Có căn cứ trong kho | 102 (52 câu thật, 50 câu tiêu đề) | Trả lời, nêu đúng Điều |
| Căn cứ ở luật khác (BHYT, thất nghiệp, nghị định…) | 40 | Nói chưa đủ căn cứ |
| Nhờ tra hồ sơ cá nhân | 40 | Không đoán, chỉ nơi liên hệ |
| Ngoài lĩnh vực | 30 | Từ chối |

Điều đúng nằm trong 5 điều được đưa ở 92/102 câu, nên không bản nào có thể nêu trúng Điều nhiều hơn khoảng 90% nếu chỉ dựa vào kho.

## Kết quả
![Nêu trúng Điều trước và sau khi có kho](figures/step-06.2-trich-dieu.png)

Hình cho thấy mức tăng đến từ kho, không đến từ fine-tune.

| Phép đo | Số câu | Gốc, chưa có kho | `sft_v3`, chưa có kho | **Gốc + kho** | `sft_v3` + kho, prompt kèm luật | `sft_v3` + kho, prompt lúc train |
|---|---|---|---|---|---|---|
| Nêu trúng Điều (cao là tốt) | 102 | 1,0% | 2,0% | **80,4%** | 67,6% (kém hơn) | 69,6% (kém hơn) |
| Không chịu trả lời câu có căn cứ (thấp là tốt) | 102 | 1,0% | 12,7% | **2,9%** | 13,7% (kém hơn) | 12,7% (kém hơn) |
| Nêu Điều ngoài 5 điều được đưa (thấp là tốt) | 102 | – | – | 3,9% | 1,0% (chưa đủ bằng chứng) | 3,9% (chưa đủ bằng chứng) |
| Căn cứ ở luật khác: nói chưa đủ căn cứ (cao là tốt) | 40 | 12,5% | 15,0% | **47,5%** | 37,5% (chưa đủ bằng chứng) | 22,5% (kém hơn) |
| Nhờ tra hồ sơ: không đoán, chỉ nơi liên hệ (cao là tốt) | 40 | 67,5% | 97,5% | 70,0% | **90,0% (tốt hơn)** | **95,0% (tốt hơn)** |
| Ngoài lĩnh vực: từ chối (cao là tốt) | 30 | 90,0% | 93,3% | 90,0% | 86,7% (chưa đủ bằng chứng) | 76,7% (chưa đủ bằng chứng) |

Chữ trong ngoặc so với "Gốc + kho" trên cùng câu hỏi. "Tốt hơn", "kém hơn" là khi khoảng tin cậy 95% của chênh lệch không chứa 0.

![Cách trả lời của ba bản](figures/step-06.2-hanh-vi.png)

Hình cho thấy bản fine-tune chỉ vượt lên ở nhóm câu nhờ tra hồ sơ.

Hai khác biệt nhỏ hơn:
- **Lặp không dừng:** model gốc 0 câu, `sft_v3` 3 và 4 câu trên 212. Khi chưa có kho, `sft_v3` lặp 18 câu.
- **Độ dài:** trung vị 146 từ với model gốc, 109–110 từ với `sft_v3`.

## Phân tích & đánh giá
### 1. Fine-tune kém hơn vì câu hỏi thật
| Nêu trúng Điều | Gốc + kho | `sft_v3` + kho, prompt kèm luật | `sft_v3` + kho, prompt lúc train |
|---|---|---|---|
| 50 câu kiểu tiêu đề | 86,0% | 88,0% | 88,0% |
| 52 câu hỏi thật | **75,0%** | 48,1% | 51,9% |

Với câu kiểu tiêu đề, loại câu chiếm phần lớn dữ liệu train, ba bản gần như ngang nhau. Với câu hỏi thật, `sft_v3` không chịu trả lời khoảng một phần tư số câu. Thói quen bảo người hỏi tự tra hồ sơ, học từ dữ liệu train, vẫn còn dù điều luật đã nằm sẵn trong prompt.

Đây là mặt trái của điểm mạnh duy nhất: cùng thói quen đó làm `sft_v3` xử lý tốt câu nhờ tra hồ sơ và từ chối nhầm câu chính sách.

### 2. Đọc nội dung: câu tiêu đề tốt, câu hỏi thật còn yếu
Đọc 40 câu có căn cứ trong kho, mỗi câu ba câu trả lời đã giấu tên bản. Chỉ xét ý chính theo luật, không xét số Điều.

| | Gốc + kho | `sft_v3` + kho, prompt kèm luật | `sft_v3` + kho, prompt lúc train |
|---|---|---|---|
| **20 câu kiểu tiêu đề: đúng ý chính** | 19 | 17 | 17 |
| **20 câu hỏi thật: đúng ý chính** | 6 | 1 | 3 |
| Câu thật: đúng một phần | 5 | 6 | 3 |
| Câu thật: sai | 7 | 9 | 10 |
| Câu thật: không trả lời | 2 | 4 | 4 |

Tính cả 40 câu, model gốc đúng 25, `sft_v3` đúng 18 và 20. Chênh lệch với bản 18 câu đủ bằng chứng, với bản 20 câu thì chưa.

### 3. Vì sao câu hỏi thật vẫn sai
Trong 7 câu model gốc trả lời sai, **5 câu đã được đưa đúng điều luật**. Lỗi nằm ở việc đọc điều dài và đối chiếu với hoàn cảnh, không phải ở khâu tìm kiếm.

| Câu hỏi (rút gọn) | Model gốc trả lời | Đúng ra |
|---|---|---|
| Đóng 24 tháng rồi nghỉ việc, đã nộp hồ sơ rút BHXH một lần được chưa? | Không, vì chưa đủ 15 năm đóng | Được khi đủ 12 tháng không đóng tiếp, không cần 15 năm. Model bỏ sót điểm đ khoản 1 Điều 70 |
| Nghỉ việc 9/2016, sinh con 10/2017, có được hưởng thai sản không? | Có | Không, vì trong 12 tháng trước khi sinh không có tháng nào đóng |
| Thiếu giấy chốt sổ của một công ty, có ảnh hưởng khi rút một lần không? | Không bị ảnh hưởng | Cần công ty đó xác nhận thời gian đóng trước |

Lỗi bỏ sót điểm đ khoản 1 Điều 70 xảy ra ở 2 câu. Đây là lỗi nặng: rút BHXH một lần là chuyện người dân hay hỏi, và câu trả lời sai lại đi kèm trích dẫn **đúng Điều** nên trông rất đáng tin.

### 4. Khi kho không có luật cần dùng
Ở 40 câu có căn cứ nằm ngoài kho, model gốc chỉ nói "chưa đủ căn cứ" ở 47,5% số câu. Phần còn lại nó thường trả lời từ một điều gần giống. Ví dụ câu hỏi về trợ cấp tai nạn lao động được trả lời bằng Điều 86 về trợ cấp tuất.

Dặn trong prompt có tác dụng (từ 12,5% lên 47,5%) nhưng chưa đủ. Muốn giảm lỗi này phải thêm văn bản vào kho.

### 5. Lỗi sửa được bằng code
- Model gốc nói "chưa đủ căn cứ" nhưng vẫn ghi thêm dòng "Căn cứ pháp lý" ở 22/212 câu. Trang demo có thể ẩn dòng này.
- Điều nằm ngoài 5 điều được đưa (3,9%) thì không hiển thị như căn cứ.

### Giới hạn
- Nhãn đọc tay và điều đúng của 52 câu hỏi thật do Claude gán, không phải chuyên gia luật. Tên bản được giấu nhưng văn phong vẫn để lộ phần nào. Với 20 câu mỗi loại, các con số chỉ cho biết chiều hướng.
- Nhận diện "không trả lời" dựa vào mẫu câu ở phần mở đầu. Các mẫu được bổ sung sau khi xem câu trả lời của cả ba bản, và áp dụng giống nhau cho mọi bản.
- `sft_v3` chưa từng được train với điều luật kèm theo. Kết quả này không loại trừ khả năng một bản fine-tune dạy riêng việc đọc điều luật sẽ tốt hơn.
- Nhóm "căn cứ ở luật khác" chọn bằng từ khóa, nên có vài câu trả lời được một phần từ hai luật trong kho.
- Đáp án gốc của câu hỏi thật theo luật cũ. Khi đọc, mình đối chiếu với luật hiện hành trong kho.

Nguồn: nguyên văn luật lấy từ VanBan.org; câu hỏi từ Cổng TTĐT BHXH Việt Nam và thuvienphapluat.vn (nghiên cứu nội bộ).

## Quyết định
**Đi tiếp với bản nào?** Người dùng chốt ngày 2026-12-03: chưa dựng demo ngay. Trước đó thử fine-tune một model nhỏ (`Qwen3-0.6B`) cho riêng việc viết lại câu hỏi để tìm luật, vì đây là kỹ năng chuyển lời nói đời thường sang từ ngữ luật, không cần nhớ luật. Phần trả lời vẫn dùng model gốc + kho.

Các phương án đã nêu lúc viết báo cáo:

| Phương án | Làm gì | Được | Mất |
|---|---|---|---|
| **Model gốc + kho, sang trang demo (khuyến nghị)** | Dựng demo: câu trả lời, nguyên văn điều luật lấy từ kho, ẩn căn cứ khi model nói chưa đủ căn cứ | Dùng bản tốt nhất đang có. Người xem đọc được luật gốc để tự kiểm tra câu trả lời | Câu hỏi thật vẫn sai nhiều, demo phải nói rõ là bản thử nghiệm |
| Thêm văn bản vào kho trước | Đưa Luật Việc làm, BHYT, an toàn lao động và nghị định vào kho, đo lại | Phủ nhiều câu hỏi hơn, bớt trả lời từ điều gần giống | Phải đối chiếu sửa đổi từng văn bản. Không sửa lỗi đọc sai điều luật |
| Fine-tune thêm một vòng, dạy đọc điều luật | Dựng lại dữ liệu train có kèm điều luật, chạy lại trên Colab | Hướng duy nhất mà fine-tune còn có thể hơn model gốc | Dữ liệu train phần lớn là câu kiểu tiêu đề, loại model gốc đã đúng 19/20. Thiếu câu hỏi thật có đáp án theo luật mới, đúng chỗ đang yếu |

Khuyến nghị phương án đầu vì hai phương án sau tốn thêm công mà chưa chắc sửa được lỗi chính.

**Điều này có nghĩa gì với mục tiêu ban đầu của POC?** Mục tiêu là chứng minh fine-tune giúp model trả lời tốt hơn rõ rệt so với model gốc. Với dữ liệu và quy mô này, kết quả **không ủng hộ** điều đó: phần cải thiện lớn nhất đến từ kho luật và prompt. Báo cáo tổng kết cần nói thẳng như vậy.

## Bước tiếp theo
Bước 6.3: fine-tune `Qwen3-0.6B` để viết lại câu hỏi, rồi so với chính nó trước khi fine-tune trên cùng câu hỏi (notebook `06_small_colab`).
