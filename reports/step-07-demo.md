# Bước 07 — Trang demo: model 0,6B gốc và sau fine-tune cạnh nhau
> Ngày: 2026-12-04, cập nhật 2026-12-05 (đổi sang bản fine-tune vòng 3) · Trạng thái: **Hoàn thành** · Code: `src/poc/demo/app.py`, `notebooks/demo_colab.ipynb`
> Báo cáo trước: [step-06.4-v2-fine-tune.md](step-06.4-v2-fine-tune.md), [step-06.4-v3-fine-tune.md](step-06.4-v3-fine-tune.md) · Số liệu: `reports/data/step-07.json`

## Tóm tắt
- Trang demo nhận một câu hỏi, tìm 5 điều luật, rồi cho `Qwen3-0.6B` gốc và chính nó sau fine-tune trả lời cạnh nhau. Cuối trang có nguyên văn 5 điều luật để đối chiếu.
- Đã chạy thử đủ 6 câu mẫu bằng model thật trên máy local, không có GPU. Trong 12 câu trả lời, 9 câu giống từng chữ kết quả đã đo ở Bước 6.4.
- Máy local mất khoảng 5 phút cho một câu hỏi, nên buổi trình diễn cần chạy trên Colab. Người dùng đã chạy được notebook trên Colab.

## Cập nhật 2026-12-05: trang dùng bản fine-tune vòng 3
Người dùng chọn đổi cột "Sau fine-tune" sang adapter vòng 3 sau khi xem kết quả vòng 3.

| So với bản vòng 2 | Vòng 2 | Vòng 3 |
|---|---|---|
| Không chịu trả lời câu có căn cứ (172 câu) | 47,1% | 29,7% |
| Nêu đúng Điều (172 câu) | 36,6% | 49,4% |
| Đúng ý chính khi đọc 40 câu | 32,5% | 40,0% (chênh lệch chưa đủ bằng chứng) |
| Kết luận Có/Không sai (44 câu) | 7 câu | 16 câu |

Những gì đã đổi trên trang:
- **Adapter:** đặt ở `demo.adapter` trong `configs/poc.yaml`, nay trỏ tới `answer_v3/adapters/answer_v3`. Notebook và gói `poc-demo-bundle.zip` đã đóng gói lại theo adapter mới.
- **Tiêu đề cột:** đổi thành "Sau fine-tune (vòng 3)".
- **Câu mẫu:** câu kể hoàn cảnh cũ (nghỉ việc 3/2020, sinh con 3/2021) được đổi nhãn thành "Kể hoàn cảnh: vòng 3 trả lời đúng", vì khi đo trên GPU bản vòng 3 trả lời đúng là không đủ điều kiện. Thêm một câu mẫu mới, "Câu khó: nêu đúng Điều nhưng kết luận sai": người đóng BHXH từ 5/2022 đến 10/2022, dự sinh 6/2023. Người này chỉ có 5 tháng đóng trong 12 tháng trước khi sinh nên không đủ điều kiện, nhưng bản vòng 3 nêu đúng Điều 59 rồi đáp "Có".
- **Cảnh báo:** thêm một câu: kết luận "Có"/"Không" của bản fine-tune chưa đáng tin, vì khi đo, cứ khoảng 10 câu Có/Không thì 4 câu kết luận sai.

**Đã chạy thử trên máy local (CPU)** với câu mẫu "Câu hỏi có hay không". Trang nạp được adapter vòng 3 và trả lời đủ hai cột, mất khoảng 9 phút.
- Bản gốc trả lời giống từng chữ kết quả đo trên GPU: "Trả lời: Không", sai.
- Bản vòng 3 kết luận đúng là được từ chối và nêu đúng Điều 5. Câu mở đầu khác một chút so với khi đo trên GPU: trên GPU câu trả lời mở đầu bằng "Có.", trên CPU thì không. Lý do là phép tính trên CPU và GPU lệch nhau rất nhỏ, giống hiện tượng đã thấy ở vòng 2.

Ảnh chụp và phần "độ khớp với kết quả đã đo" bên dưới làm với bản vòng 2. Câu trả lời của vòng 3 cho các câu mẫu có thể khác.

## Luồng xử lý
```mermaid
flowchart LR
    Q["Câu hỏi"] --> S["Tìm 5 điều luật<br/>trong kho SQLite"]
    S --> B["0,6B gốc<br/>(tắt phần fine-tune)"]
    S --> F["0,6B fine-tune<br/>(bật phần fine-tune)"]
    B --> C["Đối chiếu các Điều<br/>được nêu với 5 điều"]
    F --> C
    C --> W["Trang web"]
```

Trang chỉ nạp một model và tắt hoặc bật phần fine-tune, nên khác biệt giữa hai cột chỉ đến từ fine-tune. Prompt, cách tìm luật và cách sinh câu trả lời giữ như Bước 6.4.

| Phần của trang | Để làm gì |
|---|---|
| Cảnh báo đầu trang | Nói rõ đây là bản thử nghiệm, không dùng để tư vấn thật |
| 17 câu hỏi mẫu chia 6 nhóm, đặt trên ô hỏi; mỗi nhóm là một mục gập, bấm tên nhóm mới hiện câu; bấm câu chỉ điền vào ô hỏi, phải bấm nút "Hỏi cả hai bản" mới hỏi (đổi ngày 2026-12-08, trước đó là 7 câu có nhãn, bấm là hỏi luôn) | Chữ giữ nguyên như lúc đo ở Bước 6.4 vòng 3; trang chỉ hiện tên nhóm và câu hỏi. Nhóm: bản fine-tune tốt hơn (5), hai bản như nhau (3), ba nhóm từ chối theo từng mẫu: luật không có trong kho, nhờ tra hồ sơ cá nhân, ngoài lĩnh vực (2 câu mỗi nhóm, bản gốc xử lý sai và vòng 3 xử lý đúng), cả hai bản chưa trả lời được (3). Không câu nào có trong dữ liệu train, nhưng điều luật của các câu có căn cứ thì có trong train (2–67 mẫu mỗi điều) |
| Nhãn dưới mỗi câu trả lời | Cho biết Điều được nêu có nằm trong 5 điều được đưa, được 5 điều đó dẫn chiếu tới, hay lấy từ ngoài |
| Nguyên văn 5 điều luật | Người xem tự kiểm tra nội dung |

Trang không ghi lại câu hỏi người xem nhập.

## Kết quả
Ba ảnh dưới đây chụp giao diện thật với câu trả lời đã đo trên GPU ở Bước 6.4, không phải câu trả lời sinh lúc chụp. Nhãn của câu mẫu cuối cùng sau đó đã đổi thành "Câu khó: kể hoàn cảnh riêng".

![Câu về tiền lương thử việc](figures/step-07-thu-viec.png)

Bản gốc chép lại câu hỏi và nêu sai Điều. Bản fine-tune trả lời đúng mức 85% và nêu đúng Điều 26.

![Câu mà kho luật không có câu trả lời](figures/step-07-khong-co-can-cu.png)

Bản gốc bịa mức lương 12 triệu đồng. Bản fine-tune nói chưa đủ căn cứ.

![Câu khó](figures/step-07-cau-kho.png)

Cả hai bản đều trả lời sai: người này không đóng đủ 6 tháng trong 12 tháng trước khi sinh nên không đủ điều kiện. Bản fine-tune nêu đúng Điều 50 nhưng hiểu sai nội dung.

## Phân tích & đánh giá
- **Tốc độ trên máy local:** mỗi câu trả lời mất từ 74 đến 273 giây, trung vị khoảng 5 phút cho cả hai bản. Chỉ nên dùng làm phương án dự phòng. Trên Colab, người dùng ghi nhận từ 3 đến 30 giây cho mỗi câu trả lời.
- **Độ khớp với kết quả đã đo:** bản gốc giống từng chữ 5/6 câu, bản fine-tune 4/6 câu. Hai câu bị lệch:
    - Ngoài lĩnh vực: bản fine-tune vẫn từ chối, nhưng chỉ người hỏi sang cơ quan quản lý lao động thay vì cảnh sát giao thông.
    - **Câu khó đổi hẳn kết luận.** Khi đo trên GPU, cả hai bản đều nói được hưởng thai sản (sai). Khi chạy trên CPU, bản gốc nói không đủ điều kiện (kết luận đúng, lý do sai), còn bản fine-tune nói chưa đủ căn cứ.
- **Nguyên nhân có thể có:** CPU dùng độ chính xác số khác GPU, và ở câu khó model lưỡng lự nên chênh lệch nhỏ cũng đổi được câu trả lời. Vì vậy câu trả lời trên Colab có thể khác ảnh. Người trình diễn cần bấm thử cả 6 câu trước buổi diễn và nói theo kết quả thật trên màn hình.
- **Ba lỗi đã sửa khi thử:**
    - Bấm câu mẫu rồi bấm nút hỏi quá nhanh thì trang trả lời câu trước đó. Từng sửa bằng cách bấm câu mẫu là hỏi luôn; ngày 2026-12-08 người dùng chọn lại cách bấm câu chỉ điền vào ô, nên người trình diễn cần chờ câu hiện trong ô rồi mới bấm nút.
    - Hai người hỏi cùng lúc có thể làm lẫn bản gốc với bản fine-tune. Giờ model trả lời lần lượt từng câu.
    - "Điều 2 của Luật này" bị gắn nhãn "không có trong kho" dù model chỉ chép lại lời dẫn chiếu trong Điều 70. Giờ trang ghi là được dẫn chiếu tới.
- **Nhãn "✓" không có nghĩa là trả lời đúng.** Nhãn chỉ kiểm tra Điều được nêu có nằm trong 5 điều hay không. Ảnh thứ hai và thứ ba đều có nhãn ✓ bên cạnh câu trả lời sai. Người trình diễn cần nói rõ điều này.
- **Link Colab là công khai tạm thời:** ai có link đều mở được, và câu hỏi đi qua máy chủ trung gian của Gradio. Không nhập thông tin cá nhân thật.

### Người dùng thử trên Colab: hai câu về rút BHXH một lần
Trang chạy được trên Colab, mỗi câu trả lời mất từ 3 đến 30 giây. Cả hai câu đều được đưa đúng Điều 70 Luật BHXH 2024, điều này liệt kê 6 trường hợp.

| Câu hỏi | Bản gốc | Bản fine-tune |
|---|---|---|
| "quy định về rút bảo hiểm xã hội 1 lần" | Ghi Điều 102 rồi nói chưa đủ căn cứ | Từ chối nhầm |
| "Các trường hợp được hưởng bảo hiểm xã hội một lần là gì?" | Đúng 4 trường hợp, trộn hai trường hợp cuối thành một ý sai | Đúng 2 trường hợp, 1 trường hợp thiếu ý, 1 trường hợp ghi sai điểm, bỏ sót 2 trường hợp |

Cùng một nội dung, đổi cách hỏi là đổi từ từ chối sang trả lời. Ở câu thứ hai, **bản gốc đầy đủ hơn bản fine-tune**. Danh sách dài là chỗ bản fine-tune dễ bỏ sót, nên khi trình diễn phải mở nguyên văn điều luật để đối chiếu.

## Kịch bản trình diễn 10 phút
| Phút | Nội dung | Câu mẫu |
|---|---|---|
| 0–1 | Vấn đề: model nhỏ, rẻ, chạy riêng được, nhưng làm bài kém | |
| 1–4 | Fine-tune giúp trả lời gọn và nêu đúng Điều | Nhóm "Bản fine-tune tốt hơn" |
| 4–6 | Câu dễ hai bản như nhau; fine-tune giúp biết dừng: không bịa, không đoán hồ sơ, không lấn sang lĩnh vực khác | Nhóm "Hai bản như nhau", ba nhóm "Từ chối" |
| 6–8 | Giới hạn: câu hỏi thật kể hoàn cảnh riêng thì cả hai bản thường không trả lời được (12/40 câu đọc tay cả hai đều không đạt, cả 12 là câu hỏi thật), bản vòng 3 có lúc kết luận chắc chắn mà sai; cứ khoảng 10 câu Có/Không thì 4 câu sai | Nhóm "Cả hai bản chưa trả lời được" |
| 8–10 | Số đo (bản vòng 3 so với bản gốc): xử lý đúng câu không nên trả lời 46,4% lên 93,6%; nêu đúng Điều 26,2% lên 49,4%; đúng ý chính khi đọc 40 câu 22,5% lên 40,0%, riêng câu hỏi thật chỉ đúng 2/20 | |

Nguồn: nguyên văn luật lấy từ VanBan.org; dữ liệu từ Cổng TTĐT BHXH Việt Nam và thuvienphapluat.vn (nghiên cứu nội bộ).

## Cách chạy
1. Mở `notebooks/demo_colab.ipynb` trên Colab (*File → Upload notebook*), chọn *Runtime → Change runtime type → T4 GPU*.
2. Bấm *Run all*. Nếu đã đặt `poc-demo-bundle.zip` ở `MyDrive/poc/`, notebook tự lấy gói từ Drive. Nếu không, notebook hiện nút chọn file để tải gói từ máy lên.
3. Đợi ô cuối in `Running on public URL`, rồi mở link.

Notebook dừng ngay và báo lỗi rõ ràng khi chưa bật GPU hoặc khi dùng nhầm gói cũ của vòng 2.

## Bước tiếp theo
Bước 8, báo cáo tổng kết.
