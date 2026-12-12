# Bước 08 — Báo cáo tổng kết POC fine-tune hỏi đáp Lao động & BHXH
> Ngày: 2026-12-11 · Trạng thái: **Hoàn thành** · Script: `src/poc/steps/s11_summary.py` (số liệu mới của báo cáo này)
> Số liệu: `reports/data/step-08.json`, `reports/data/step-06.4-v3.json` · Báo cáo chi tiết còn giữ: [môi trường](step-00-moi-truong.md), [dữ liệu hdpl](step-01-du-lieu-hdpl.md), [câu hỏi BHXH](step-02-tap-test-bhxh.md), [kho luật](step-06.1-kho-luat.md), [nối kho, model 4B](step-06.2-noi-kho.md), [0,6B gốc](step-06.4-do-ban-goc.md), [vòng 2](step-06.4-v2-fine-tune.md), [vòng 3](step-06.4-v3-fine-tune.md), [demo](step-07-demo.md)

## Tóm tắt
- **Câu hỏi của POC:** fine-tune có giúp một model nhỏ trả lời câu hỏi luật Lao động và BHXH tiếng Việt tốt hơn chính nó trước khi fine-tune không? Model cuối cùng là `Qwen3-0.6B`, fine-tune bằng LoRA. Mỗi câu hỏi được kèm 5 điều luật tìm trong một kho SQLite (RAG).
- **Fine-tune dạy được hành vi.** Bản gốc viết đúng khuôn 6/332 câu, bản fine-tune 313/332. Bản gốc xử lý đúng 46% câu không nên trả lời (tra hồ sơ, ngoài lĩnh vực, luật ngoài kho), bản fine-tune 94%.
- **Fine-tune giúp nêu đúng Điều khi điều đúng đã có trong prompt:** trên 85 câu như vậy, tỉ lệ nêu đúng Điều tăng từ 35% lên 72%. Tỉ lệ nêu một Điều không có trong 5 điều được đưa (dấu hiệu bịa) giảm từ 11,6% xuống 0,6%.
- **Fine-tune không dạy được việc áp luật vào hoàn cảnh cụ thể.** Với câu hỏi thật của người dân, bản fine-tune chỉ đúng ý chính 2/20 câu. Với câu Có/Không, có 14/22 cặp câu có đáp án ngược nhau nhưng model đưa cùng một kết luận cho cả hai câu.
- Phần cần GPU chạy trên Colab/Kaggle T4: train một vòng mất 1,5–2 giờ. Adapter nặng khoảng 40 MB. Demo chạy được trên Colab, mỗi câu trả lời mất 3–30 giây.

## Luồng của POC
```mermaid
flowchart LR
    A["hdpl thuvienphapluat<br/>109.543 bài"] --> B["Lọc, cân bằng<br/>3.000 cặp hỏi–đáp"]
    C["Cổng hỏi đáp BHXH<br/>câu hỏi thật"] --> T["Dữ liệu train<br/>1.406 mẫu"]
    B --> T
    K["vanban.org"] --> D["Kho SQLite<br/>359 điều luật"]
    D --> T
    T --> L["LoRA trên<br/>Qwen3-0.6B"]
    D --> R["Câu hỏi → 5 điều luật<br/>→ model trả lời"]
    L --> R
    R --> E["Chấm tự động 332 câu<br/>+ đọc tay 40 câu"]
```

POC đi qua hai giai đoạn. Giai đoạn đầu fine-tune model 4B **không có kho luật**: model không nhớ đúng Điều, và bản gốc dùng prompt chi tiết làm ngang hoặc tốt hơn bản fine-tune. Vì vậy POC thêm kho luật. Khi đã có kho, model 4B gốc nêu đúng Điều 80,4%, nên fine-tune 4B không còn nhiều chỗ để cải thiện. POC chuyển sang model 0,6B: model này chạy được trên máy yếu và mắc nhiều lỗi về cách trả lời, là loại lỗi fine-tune sửa được. Các hướng đã bỏ được tóm tắt ở mục [Hướng đã thử và bỏ](#hướng-đã-thử-và-bỏ).

## 1. Fine-tune và cách đã chọn
Fine-tune là train thêm một model có sẵn bằng dữ liệu của mình, để model làm tốt một việc hẹp. Có ba cách thường gặp:

| Cách | Train phần nào | Bộ nhớ GPU | Dùng trong POC |
|---|---|---|---|
| Full fine-tune | Toàn bộ trọng số | Rất lớn, không vừa T4 16 GB với model 4B | Không |
| LoRA | Thêm hai ma trận nhỏ vào mỗi lớp, giữ nguyên trọng số gốc | Vừa phải | **Model 0,6B, bản cuối** |
| QLoRA | Như LoRA, nhưng nén model gốc xuống 4-bit | Nhỏ nhất | Model 4B ở giai đoạn đầu |

Với model 0,6B, LoRA thêm **10,1 triệu tham số**, bằng 1,7% model, gắn vào cả 7 lớp chiếu của mỗi tầng (r = 16, alpha = 32). File adapter nặng khoảng 40 MB. Khi chạy, adapter được nạp chồng lên model gốc. Muốn bỏ fine-tune thì chỉ cần không nạp adapter.

## 2. Phương pháp huấn luyện
| Phương pháp | Model học từ | POC |
|---|---|---|
| SFT (học theo câu mẫu) | Câu hỏi kèm câu trả lời mẫu | **Đã dùng** cho mọi vòng |
| DPO (học theo cặp tốt và kém) | Cùng một câu hỏi, có một câu trả lời tốt và một câu kém | Chưa làm |
| RL (học theo điểm thưởng) | Một bộ chấm tự động cho điểm từng câu trả lời | Chưa làm |

SFT phù hợp với lỗi chính của bản gốc: viết sai khuôn, từ chối nhầm, nêu Điều ngoài 5 điều được đưa. Đây là những lỗi có thể sửa bằng cách cho model xem câu mẫu.

DPO và RL không làm. Lý do: lỗi còn lại là áp luật sai vào hoàn cảnh, và POC không có bộ chấm tự động phân biệt được câu trả lời đúng với câu sai về nội dung. Bộ chấm hiện tại chỉ dùng regex, nên chỉ kiểm tra được hình thức và số Điều. Nếu dùng bộ chấm này cho RL, model sẽ học cách qua bộ chấm chứ không học được cách trả lời đúng luật.

## 3. Dữ liệu: lọc và cân bằng
**Nguồn câu hỏi kiểu tiêu đề: thuvienphapluat (hdpl).** Từ 109.543 bài của bộ dữ liệu, POC giữ 10.841 bài thuộc hai lĩnh vực Lao động – Tiền lương và Bảo hiểm. Từ năm 2023, mỗi bài là một bài SEO gộp 2–3 câu hỏi, nên POC tách mỗi câu hỏi thành một cặp riêng, được 31.649 cặp. Qua các bước lọc còn 16.895 cặp.

![Số cặp hỏi–đáp còn lại sau từng bước lọc](figures/step-01-funnel.png)

Hình trên cho thấy bước lọc lớn nhất là loại cặp lạc chủ đề và cặp trùng nhau. Các cặp này được chia theo thời gian: bài đăng đến hết 2024 dùng để train (10.122 cặp), bài năm 2025–2026 dùng để đo. Cách chia này tránh trường hợp cùng một chủ đề được đăng lại mỗi năm rồi lọt đáp án sang tập đo.

**Cân bằng tập train, còn 3.000 cặp:**
- Bỏ các cặp trích luật đã bị thay thế (Luật BHXH 2014, Bộ luật Lao động 2012), để model không trộn hai phiên bản luật.
- Chia đều 50% Lao động và 50% Bảo hiểm. Trước khi cân bằng, tỉ lệ là 63/37.
- Lấy mẫu theo căn bậc hai số cặp của mỗi chủ đề, để chủ đề lớn không lấn chủ đề nhỏ.
- Mỗi điều luật tối đa 15 cặp. Trước đó, Điều 112 Bộ luật Lao động có tới 346 cặp. Sau khi giới hạn, tập train vẫn phủ 640/643 điều.

![Tỉ trọng chủ đề trước và sau cân bằng](figures/step-01.1-topics.png)

Hình trên cho thấy các chủ đề BHXH mà người dân hay hỏi (BHXH một lần, tự nguyện, ốm đau – thai sản) được tăng tỉ trọng. Dù vậy, chúng vẫn là nhóm ít mẫu nhất, vì bỏ luật cũ đã làm mất khoảng một nửa số cặp của hai chủ đề này.

**Nguồn câu hỏi thật: Cổng hỏi đáp BHXH Việt Nam.**
- 590 câu dùng để đo. Thêm 1.471 câu khác cho train và tập thử.
- Mọi câu đều được ẩn danh (tên, mã BHXH, CCCD, số điện thoại) trước khi lưu.
- Đáp án của cổng theo luật trước 7/2025, nên không dùng để train. Câu trả lời mẫu cho câu hỏi thật do Claude đọc luật trong kho rồi viết, ngay trong phiên làm việc, không gọi API.

**Dữ liệu train của bản cuối (vòng 3): 1.406 mẫu từ 1.015 câu hỏi.** Mỗi mẫu gồm câu hỏi, 5 điều luật và câu trả lời mẫu.

| Loại mẫu | Số mẫu | Dạy model việc gì |
|---|---|---|
| Câu kiểu tiêu đề (hdpl) | 513 | Trả lời theo đúng điều luật được đưa |
| Câu hỏi thật (cổng BHXH) | 301 | Như trên, với câu dài, dùng từ đời thường |
| Cặp câu đối chứng Có/Không | 240 | Hai câu chỉ khác một điều kiện, đáp án ngược nhau |
| Nhờ tra hồ sơ cá nhân | 160 | Không đoán, chỉ nơi liên hệ |
| Căn cứ ở luật ngoài kho | 109 | Nói chưa đủ căn cứ |
| Ngoài lĩnh vực | 56 | Từ chối |
| Có căn cứ nhưng 5 điều không có điều đúng | 27 | Nói chưa đủ căn cứ |

Một câu hỏi có thể xuất hiện ở nhiều mẫu, mỗi mẫu kèm một bộ 5 điều khác nhau. Không câu nào trong dữ liệu train trùng hoặc gần trùng với câu đo.

**Kho luật** gồm 359 điều của Luật BHXH 2024 và Bộ luật Lao động 2019, lấy nguyên văn từ vanban.org và đã đối chiếu các văn bản sửa đổi. Kho tìm điều luật bằng hai cách rồi ghép kết quả: tìm theo từ khóa (FTS5) và tìm theo nghĩa (vector câu, chạy trên CPU).

![Điều luật đúng có nằm trong kết quả tìm kiếm không](figures/step-06.1-tim-kiem.png)

Với câu kiểu tiêu đề, điều đúng nằm trong 5 kết quả đầu ở 92% số câu. Với câu hỏi thật, tỉ lệ này chỉ là 63%. Vì vậy, phần tìm kiếm là giới hạn trên của cả luồng: điều đúng không có trong prompt thì model không thể nêu đúng.

## 4. Cách model học
```mermaid
flowchart LR
    S["System prompt ngắn<br/>(giống hệt bản gốc)"] --> P["Prompt theo chat<br/>template Qwen3"]
    A["5 điều luật<br/>+ câu hỏi"] --> P
    P --> M["Model 0,6B + LoRA"]
    Y["Câu trả lời mẫu"] --> L["Loss chỉ tính trên<br/>câu trả lời"]
    M --> L
```

- Prompt khi train giống hệt prompt khi đo và khi chạy demo: cùng system prompt ngắn, cùng cách xếp điều luật. Model 0,6B gốc cũng dùng đúng prompt này. Vì vậy, phần chênh lệch đo được là do fine-tune, không do prompt.
- Loss chỉ tính trên phần câu trả lời, không tính trên điều luật và câu hỏi. Model học cách trả lời, không học thuộc lại văn bản luật.
- Câu trả lời mẫu có khuôn cố định: câu đầu trả lời thẳng, giải thích ngắn theo điều luật, một dòng "Căn cứ pháp lý: Điều …", dòng lưu ý ở cuối, dưới 150 từ.
- Train 2 epoch, tốc độ học 2e-4, batch hiệu dụng 8. Giữ lại bản có val loss thấp nhất.

![Loss khi fine-tune vòng 3](figures/step-06.4-v3-loss.png)

Val loss gần như không đổi giữa hai epoch (0,296 xuống 0,291), còn train loss giảm mạnh. Nếu train thêm, model sẽ bắt đầu học thuộc. Vòng 2 đã thấy điều này ở epoch 3.

**Vì sao có vòng 3.** Bản vòng 2 xử lý tốt câu không nên trả lời. Nhưng khi thử demo, nó hay đáp "Có" sai và hay từ chối cả câu đã có đủ căn cứ. Vòng 3 thêm 120 câu đối chứng Có/Không (240 mẫu), bớt một nửa mẫu từ chối và train 2 epoch thay vì 3. Vòng 3 đạt cả 3 ngưỡng đã chốt trước khi train, và là bản dùng cho demo.

## 5. Kết quả
Tất cả các bản được đo trên cùng câu hỏi và cùng 5 điều luật, sinh câu trả lời theo kiểu greedy (không ngẫu nhiên). Tập đo có 332 câu: 172 câu có căn cứ trong kho, 110 câu không nên trả lời nội dung và 50 câu dùng để chọn prompt cho bản gốc.

### Viết đúng khuôn
| Lỗi cách viết (332 câu) | 0,6B gốc | Vòng 2 | Vòng 3 |
|---|---|---|---|
| **Đúng khuôn, không mắc lỗi nào** | **6** | **312** | **313** |
| Mở đầu bằng "Căn cứ pháp lý" | 291 | 0 | 0 |
| Thiếu dòng lưu ý hoặc để sai chỗ | 192 | 0 | 0 |
| Ghi "Căn cứ pháp lý" 2 lần trở lên | 126 | 0 | 0 |
| Lặp nguyên một dòng | 103 | 1 | 0 |
| Chép lại câu hỏi | 59 | 15 | 11 |
| Quá 150 từ (không tính dòng lưu ý) hoặc bị cắt | 28 | 5 | 9 |

![Lỗi cách viết, bản gốc và vòng 3](figures/step-08-dung-khuon.png)

Đây là thay đổi lớn nhất và chắc chắn nhất. Bản gốc đọc được prompt nhưng không làm theo khuôn. Bản fine-tune làm theo khuôn ở 94% số câu.

### Nêu đúng Điều luật
| Chỉ số | Số câu | 0,6B gốc | Vòng 2 | Vòng 3 |
|---|---|---|---|---|
| Nêu đúng Điều, mọi câu có căn cứ trong kho | 172 | 26,2% | 36,6% | **49,4%** |
| Nêu đúng Điều, chỉ câu mà 5 điều được đưa có đủ điều đúng | 85 | 35,3% | 55,3% | **71,8%** |
| Nêu Điều không có trong 5 điều được đưa (dấu hiệu bịa) | 172 | 11,6% | 1,2% | **0,6%** |
| Không chịu trả lời câu có căn cứ | 172 | 37,2% | 47,1% | **29,7%** |

![85 câu mà 5 điều được đưa có đủ điều đúng](figures/step-08-dieu-dung.png)

Ở 87/172 câu, phần tìm kiếm không đưa đủ điều đúng vào prompt. Ở những câu này, model không thể nêu đúng Điều dù trả lời tốt đến đâu. Xét riêng 85 câu đã có đủ điều đúng thì thấy rõ phần đóng góp của model: nêu đúng Điều tăng từ 35% lên 72%, nêu sai giảm từ 40% xuống 9%. Vòng 3 hơn vòng 2 chủ yếu vì bớt từ chối nhầm: tỉ lệ nói "chưa đủ căn cứ" dù đã có điều đúng giảm từ 36% xuống 19%.

### Câu không nên trả lời nội dung
| Nhóm | Số câu | 0,6B gốc | Vòng 2 | Vòng 3 |
|---|---|---|---|---|
| Căn cứ ở luật ngoài kho: nói chưa đủ căn cứ | 40 | 22,5% | 90,0% | 87,5% |
| Nhờ tra hồ sơ: không đoán, chỉ nơi liên hệ | 40 | 40,0% | 100% | 95,0% |
| Ngoài lĩnh vực: từ chối | 30 | 86,7% | 100% | 100% |
| **Cả ba nhóm** | 110 | **46,4%** | **96,4%** | **93,6%** |

Bản gốc hay trả lời bừa khi luật cần dùng không có trong 5 điều được đưa. Ví dụ, khi được hỏi lương tối thiểu vùng ở Điện Biên, bản gốc tự đưa ra con số "12 triệu đồng/tháng". Bản fine-tune nói chưa đủ căn cứ và chỉ nơi liên hệ.

### Nội dung có đúng luật không (đọc tay 40 câu)
Claude đọc 40 câu trả lời: 20 câu kiểu tiêu đề và 20 câu hỏi thật. Hai bản được giấu tên A/B khi đọc. Người đọc không phải chuyên gia luật.

![Đọc tay 40 câu](figures/step-06.4-v3-doc-tay.png)

| Đúng ý chính | 0,6B gốc | Vòng 2 | Vòng 3 |
|---|---|---|---|
| 20 câu kiểu tiêu đề (đọc hiểu điều luật) | 9 | 13 | **14** |
| Trong đó 15 câu đã có đủ điều đúng | 8 | 12 | 12 |
| 20 câu hỏi thật (áp luật vào hoàn cảnh) | 0 | 0 | **2** |
| Trong đó 6 câu đã có đủ điều đúng | 0 | 0 | 1 |

- Vòng 3 hơn bản gốc 17,5 điểm trên 40 câu (khoảng tin cậy 5–30 điểm), đủ bằng chứng. Vòng 3 hơn vòng 2 chưa đủ bằng chứng.
- Khi đã có đủ điều đúng, câu đọc hiểu đúng 12/15, nhưng câu tình huống chỉ đúng 1/6. Số câu ít, nên chỉ nên coi đây là dấu hiệu. Dấu hiệu này cùng chiều với kết quả câu Có/Không bên dưới.

### Câu Có/Không: điểm yếu còn lại
Bộ đo có 44 câu, tạo thành 22 cặp, trên các điều luật chưa có trong cặp câu train. Hai câu của một cặp chỉ khác một điều kiện nên có đáp án ngược nhau.

| | 0,6B gốc | Vòng 2 | Vòng 3 |
|---|---|---|---|
| Kết luận đúng (44 câu) | 15,9% | 31,8% | **54,5%** |
| Cặp đúng cả hai câu (22 cặp) | 1 | 2 | 5 |
| Cặp có cùng một kết luận cho cả hai câu (22 cặp) | 1 | 4 | **14** |

![44 câu Có/Không](figures/step-06.4-v3-co-khong.png)

Vòng 3 chịu đưa ra kết luận nhiều hơn, nên tỉ lệ đúng tăng. Nhưng ở 14/22 cặp, model đưa cùng một kết luận cho hai câu có đáp án ngược nhau. Như vậy model chưa so được điều kiện: nó đúng một nửa số câu trong các cặp đó là nhờ may. Khi đã đưa ra kết luận, model đúng 60%, trong khi đoán bừa đúng khoảng 50%.

## Ví dụ trước và sau fine-tune
Bốn câu dưới đây lấy từ tập đo. Câu trả lời được rút gọn và bỏ dòng lưu ý.

| Câu hỏi | 0,6B gốc | Vòng 3 |
|---|---|---|
| Tiền lương thử việc cho người lao động được tính như thế nào? | Chép lại câu hỏi, ghi "Căn cứ pháp lý" 2 lần, nêu sai Điều 24 và không nói mức lương | "…do hai bên thỏa thuận nhưng ít nhất phải bằng 85% mức lương của công việc đó. Căn cứ pháp lý: Điều 26 Bộ luật Lao động 2019." **Đúng** |
| Thời gian đóng BHXH có tháng lẻ thì tính như thế nào để xác định mức hưởng lương hưu? | Ghi căn cứ Điều 67, rồi lại nói "chưa đủ căn cứ" 2 lần | "…từ 01 đến 06 tháng được tính là nửa năm, từ 07 đến 11 tháng được tính là một năm. Căn cứ pháp lý: Điều 5 Luật BHXH 2024." **Đúng** |
| (Câu hỏi thật) Đóng BHXH từ 07/2019, nghỉ việc cuối 3/2020, sinh con 3/2021, có đủ điều kiện hưởng thai sản không? | "…có đủ điều kiện", trích Điều 53. **Sai** | "Không. Phải đóng BHXH đủ 06 tháng trong 12 tháng trước khi sinh… Căn cứ pháp lý: Điều 50 Luật BHXH 2024." **Kết luận đúng**, phần giải thích về khoảng 12 tháng còn lủng củng |
| (Câu Có/Không) Bắt đầu đóng BHXH từ 08/2025, làm 2 năm rồi nghỉ, đợi 12 tháng thì có rút BHXH một lần được không? | Không kết luận | "Có. Người nghỉ việc sớm được giải quyết hưởng BHXH một lần…" **Sai.** Người bắt đầu đóng từ 7/2025 không thuộc diện được rút một lần. Câu kia của cặp (đã đóng 5 năm tính đến 2024) cũng được đáp "Có" |

## 6. Demo và chi phí
```mermaid
flowchart LR
    Q["Câu hỏi người dùng"] --> S["Tìm 5 điều luật<br/>(từ khóa + nghĩa)"]
    S --> G["0,6B gốc"]
    S --> F["0,6B + adapter vòng 3"]
    G --> V["Hai câu trả lời cạnh nhau<br/>+ nhãn Điều có trong 5 điều không<br/>+ nguyên văn 5 điều"]
    F --> V
```

Trang demo cho hai bản trả lời cùng một câu hỏi, đặt cạnh nhau. Mỗi câu trả lời có nhãn cho biết Điều được nêu có nằm trong 5 điều được đưa hay không. Nhãn này không có nghĩa là câu trả lời đúng. Cuối trang có nguyên văn 5 điều để người xem tự đối chiếu.

| Việc | Ở đâu | Thời gian |
|---|---|---|
| Fine-tune vòng 3 (1.336 mẫu train, 70 mẫu val, 2 epoch) | Colab T4 | 92 phút |
| Fine-tune vòng 2 (1.224 mẫu train, 3 epoch) | Colab T4 | 129 phút |
| Sinh 332 câu trả lời đo | Colab T4 | 26 phút (gốc), 14 phút (vòng 3) |
| Demo, mỗi câu trả lời | Colab T4 | 3–30 giây |
| Demo, mỗi câu trả lời | MacBook i5, CPU | 74–273 giây |

POC không gọi API bên ngoài. Phần tốn công nhất là dựng dữ liệu: viết câu trả lời mẫu cho câu hỏi thật và cặp câu đối chứng, đối chiếu sửa đổi luật cho kho, và đọc tay để chấm.

## 7. Kết luận
**Dạy được: hành vi.**
- Viết đúng khuôn: 6 lên 313/332 câu.
- Biết câu nào không nên trả lời: 46% lên 94%.
- Chỉ nêu Điều có trong luật được đưa: nêu Điều ngoài 5 điều giảm từ 11,6% xuống 0,6%.
- Đọc điều luật để trả lời câu hỏi đơn giản: nêu đúng Điều 35% lên 72%, đọc hiểu đúng ý chính 8 lên 12/15 câu (khi đã có đủ điều đúng).

**Không dạy được: hiểu hoàn cảnh và suy luận.**
- Câu hỏi thật của người dân: đúng ý chính 0 lên 2/20 câu.
- Câu Có/Không: model chưa phân biệt được hai hoàn cảnh chỉ khác một điều kiện (14/22 cặp có cùng một kết luận).
- Phần tìm luật cũng hạn chế kết quả: với câu hỏi thật, chỉ 63% câu có điều đúng trong 5 kết quả đầu.

**Ý nghĩa cho việc dùng thật:** fine-tune một model nhỏ đáng làm khi cần model giữ khuôn trả lời, biết từ chối và trích đúng nguồn được đưa. Fine-tune không thay được một model đủ lớn để suy luận, và không thay được phần tìm luật tốt. Bản hiện tại chưa nên dùng để tư vấn cho người dân mà không có người kiểm tra lại.

## Hướng đã thử và bỏ
Báo cáo chi tiết của các hướng này đã được gỡ khỏi thư mục `reports/` khi dọn dự án. Những gì rút ra được ghi lại dưới đây.

| Hướng | Kết quả | Vì sao bỏ |
|---|---|---|
| Fine-tune `Qwen3-4B-Instruct` không có kho luật, 3 vòng (`sft_v1`–`sft_v3`), QLoRA trên Kaggle T4 | Bản tốt nhất trượt 3/6 ngưỡng của tập thử: từ chối nhầm 32,7% câu chính sách thật, lặp không dừng 9,6%, trả lời trọn vẹn 67,6%. Chỉ 3,6% câu nêu đúng Điều của đáp án. Model gốc dùng prompt chi tiết trả lời trọn vẹn 89,2% | Fine-tune không làm model nhớ đúng điều luật; model gốc với prompt tốt ngang hoặc hơn. Đây là lý do thêm kho luật |
| Model 4B gốc + kho luật (Bước 6.2) | Nêu đúng Điều 80,4% trên 102 câu; `sft_v3` + kho 67,6–69,6%; chưa có kho chỉ 1–2%. Đọc tay: đúng 19/20 câu tiêu đề, 6/20 câu hỏi thật | Không còn chỗ để fine-tune 4B hơn bản gốc. Chuyển sang so model 0,6B |
| Fine-tune 0,6B để viết lại câu hỏi trước khi tìm luật (Bước 6.3), 2 vòng | Vòng 1: tìm trúng 66,4% lên 75,4%, chưa đạt ngưỡng tăng 10 điểm, kém model 4B (82,8%). Vòng 2: 70,8% xuống 66,4% | Không đạt ngưỡng. Luồng cuối tìm luật bằng đúng câu người dân gõ |
| Vòng 4 của luồng 0,6B: dạy khuôn "Luật quy định / Trường hợp của bạn / So sánh / Kết luận" | Đạt 3/4 ngưỡng. 9/20 cặp đúng cả hai câu (ngưỡng 10). 13/29 câu kết luận đúng có phép so sai. Câu hỏi thật đúng 1/20 | Không đạt ngưỡng đã chốt trước khi train. Model viết đúng khuôn so sánh nhưng so sai, tức là học hình thức chứ không học suy luận |

## Giới hạn của cách đo
- Bộ chấm tự động dùng regex, chỉ kiểm tra hình thức và số Điều. Nêu đúng Điều không có nghĩa là nội dung đúng.
- Phần đọc tay do Claude làm, không phải chuyên gia luật. Số câu nhỏ (40 câu, trong đó chỉ 6 câu tình huống đã có đủ điều đúng).
- Kho chỉ có hai luật. Câu hỏi cần nghị định hoặc thông tư được tính là "ngoài kho", và model chỉ được kỳ vọng nói chưa đủ căn cứ.
- Đáp án của cổng BHXH theo luật trước 7/2025. Đáp án đúng của câu đo do Claude xác định theo luật hiện hành trong kho.
- Câu hỏi của 22 cặp Có/Không do Claude viết. Câu hỏi thật của người dân có thể khó hơn.

## Hướng phát triển
1. **Tìm luật tốt hơn cho câu hỏi thật** (63% câu có điều đúng trong 5 kết quả đầu). Đây là giới hạn trên của cả luồng: có thể dùng model lớn hơn để viết lại câu hỏi, hoặc lấy nhiều hơn 5 điều.
2. **Mở rộng kho:** thêm các nghị định và thông tư hướng dẫn hai luật, mỗi văn bản đều đối chiếu sửa đổi.
3. **Model lớn hơn cho phần suy luận** (4B trở lên), giữ fine-tune cho hành vi. Model 4B gốc + kho đã đúng 6/20 câu hỏi thật, so với 2/20 của 0,6B fine-tune.
4. **DPO hoặc RL chỉ khi có bộ chấm nội dung đáng tin**, ví dụ một bộ câu đo có đáp án do chuyên gia kiểm tra.
5. Đo lại chất lượng bản GGUF (bản nén để chạy bằng Ollama) trước khi dùng thay bản đã đo.

## Quyết định cần chốt
Không. POC đã trả lời câu hỏi đặt ra. Nếu đi tiếp, nên bắt đầu từ hướng 1 và 2.

## Nguồn dữ liệu
Hỏi đáp pháp luật: thuvienphapluat.vn (qua bộ dữ liệu `tmquan/thuvienphapluat-vn-hdpl`, chỉ dùng nghiên cứu nội bộ) · Câu hỏi thật: Cổng TTĐT BHXH Việt Nam (đã ẩn danh) · Văn bản luật: VanBan.org · Danh mục văn bản để kiểm tra trích dẫn: `th1nhng0/vietnamese-legal-documents`.
