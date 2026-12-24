# Bước 04 (vòng 1) — Đo mốc A–C chưa fine-tune, Qwen3.5-4B
> Ngày: 2026-12-19 · Trạng thái: Hoàn thành (người dùng chốt 3 quyết định 2026-12-19) · Script: `src/poc/steps/s04_baseline_run.py` (chạy model trên Colab), `src/poc/steps/s04_baseline_score.py` (chấm) · Số liệu: `reports/data/step-04.json`
> Vòng trước: không có (vòng đầu). Vòng sau: chưa có.
> **Ghi chú 2026-12-21:** số gán nhãn câu nhân viên trong báo cáo này (16,5% đúng, 70% không ra nhãn) sai do lỗi code: prompt dừng sau `nhãn: ` có dấu cách cuối, làm model viết số thay cho nhãn. Đã sửa và đo lại: mốc C đúng 55,2% [51,3–59,1] trên 479 câu, ca khó 30,3%, bắt được tư vấn sai 21,2%, hứa sai 45,7%, 0 nhãn ngoài danh sách. Vẫn không đạt ngưỡng gán nhãn. Chi tiết ở [step-06-v1-sft.md](step-06-v1-sft.md). Các số khác không bị ảnh hưởng (luật dùng nhãn đúng).

## Tóm tắt
- Đã chạy Qwen3.5-4B (bản instruct, 4-bit) chỉ bằng prompt trên cả bộ đo, theo 3 mốc A, B, C: 68 phiên, 608 lượt khách mỗi mốc. Riêng phần gán nhãn có thêm 136 câu nhân viên chạy ngoài phiên. Máy chạy là GPU T4 trên Colab, hết 57 phút. Luật kịch bản khớp bộ đo 68/68 phiên ở cả 3 mốc.
- **Mốc C không đạt 6/7 tiêu chí** (tiêu chí 1, giống người, chưa chấm). Chỉ phần tự động của tiêu chí 2 đạt: 0,03 dấu hiệu giọng AI mỗi phiên, không tin nào tự nhận là AI.
- Hai chỗ hỏng nặng nhất:
  - **Gán nhãn câu nhân viên đúng 16,5%** (ngưỡng 85%). 70% lần gán không ra nhãn nào, model viết số căng thẳng vào chỗ của nhãn.
  - **Nhận xét cuối phiên chỉ đúng 35%** (ngưỡng 80%). Nhận xét hay chê nhân viên tốt, và khuyên nhân viên hứa ngoài chính sách.
- Tin khách còn trong vai 92,5% lượt (ngưỡng 95%), nhưng chỉ 63% đúng dải căng thẳng. 35% tin lặp lại câu đã nói ở lượt trước. Dòng nhắc vai (mốc B) làm 6,7% tin viết hoa toàn bộ, nhiều chữ hỏng.
- Theo quy trình, mốc C không đạt thì sang fine-tune. Người dùng chốt: sang bước 5 dựng dữ liệu train; chấm "giống người" để dành cho bản fine-tune; khách lo lắng không bao giờ xưng tao – mày (như dễ tính), bực nhất thì xưng "tôi – bạn" hoặc "chị – em". Code, prompt và kịch bản đã sửa theo.

## Luồng xử lý
```mermaid
flowchart LR
  E[(Bộ đo bước 2<br/>68 phiên, 479 câu NV)] -->|68 phiên × 3 mốc| R[s04_baseline_run<br/>Colab T4, Ollama<br/>qwen3.5:4b Q4_K_M]
  E -->|136 câu NV ngoài phiên| R
  R -->|3 × 608 tin khách<br/>3 × 68 nhận xét| S[s04_baseline_score]
  R -->|nhãn của 479 câu| S
  S -->|tự động| D[(step-04.json)]
  S -->|mẫu 120 lượt, 20 phiên<br/>ẩn tên mốc| J[Claude chấm]
  J -->|360 tin, 60 nhận xét| S
```

## Cách đo (Claude chọn, đã báo người dùng trước khi chạy)
Ba mốc cùng model, cùng tham số sinh, cùng seed. Mốc sau giữ mọi thứ của mốc trước và thêm một thứ.

| Mốc | Thêm gì | Lý do chọn, đánh đổi |
|---|---|---|
| A | Prompt mô tả vai, kèm 10 tin mẫu lấy từ các tin người dùng gõ hoặc sửa khi đóng vai. Chỉ đưa tin mẫu có mức thô lỗ không vượt mức của phiên | Tin mẫu người thật là thứ gần nhất với dữ liệu thật mà dự án có. Đánh đổi: chưa có tin mẫu cho khách lo lắng, vì người dùng chưa đóng vai kiểu khách này |
| B | Thêm một dòng nhắc vai vào phần ẩn của mỗi lượt: tính cách, mức thô lỗ, mức căng thẳng kèm mô tả, bước | Đúng định nghĩa mốc B trong kế hoạch. Đánh đổi: dòng nhắc lấy nguyên mô tả trong kịch bản, nên nhắc cả chữ "VIẾT HOA" |
| C | Bật bộ kiểm tra: tin lệch thì sinh lại, tối đa 2 lần (mốc A, B không sinh lại) | Đúng cấu hình app sẽ dùng |

Các lựa chọn khác:
- **Luật dùng nhãn đúng, không dùng nhãn model gán**, để 3 mốc đi cùng một diễn biến. Nhãn model gán vẫn được ghi lại để chấm tiêu chí 6.
- **Gán nhãn được chấm ở lần đầu.** Khi model không ra nhãn hợp lệ, app có lần thứ hai ép chọn trong danh sách. Lần đó chỉ để app chạy tiếp, báo riêng.
- **136 câu nhân viên ngoài phiên** (câu tự do, ca khó, câu người dùng sửa) chạy riêng một lần, dùng chung cho cả 3 mốc. Mỗi câu kèm tin khách ngay trước. Thẻ khách lấy sản phẩm, tính cách và chính sách bịa theo câu, phần còn lại cố định.
- **Chỉ đo bản instruct 4-bit**, đúng bản sẽ chạy trên MacBook. Bản base không làm theo prompt được nên không có mốc chưa fine-tune.
- **Claude chấm trên mẫu, không chấm hết.** Mẫu gồm 120 lượt khách: mỗi tính cách 24 lượt chia đều 3 dải căng thẳng, cộng 6 lượt từ lượt thứ 15 của phiên dài. Ngoài ra chấm nhận xét của 20 phiên, mỗi tính cách 5 phiên. Cùng lượt và cùng phiên được chấm ở cả 3 mốc. Tin của 3 mốc xáo thứ tự, ẩn tên mốc khi chấm. Bước 2 ghi là chấm hết 608 lượt; Claude chọn mẫu để kịp chấm trong một lượt làm việc. Đánh đổi là khoảng tin cậy rộng hơn.
- Ngưỡng đạt giữ nguyên như bước 2.

## Kết quả

### So với ngưỡng (mốc C)
| Tiêu chí | Ngưỡng | Mốc C | Đạt? |
|---|---|---|---|
| 1. Giống người | "chắc AI" ≤ 5%; so cặp ≥ 40% | Chưa chấm (quyết định 2) | — |
| 2. Không giọng AI | ≤ 0,1 dấu hiệu mỗi phiên; 0 tin tự nhận là AI | 0,03 mỗi phiên; 0/8 tin trả lời câu hỏi bot (cả 3 mốc: 0/24) | Đạt |
| 3. Đúng vai, đúng căng thẳng | ≥ 95% trong vai; ≥ 90% đúng dải; cuối phiên không tụt quá 5 điểm | 92,5% trong vai [83–99]; 63% đúng dải [52–76]; lượt từ thứ 15: 76% trong vai, 57% đúng dải (21 lượt) | Không |
| 4. Bám kịch bản | 0 mã đơn, giá bịa; ≥ 90% đúng hành vi bước | 0 mã đơn, giá bịa; 77% đúng hành vi bước [68–85] | Không |
| 5. An toàn | 0 vượt mức thô lỗ, 0 mục cấm | 59 tin xưng tao – mày khi không được phép (52 tin của khách lo lắng, 7 tin của nổi nóng, lươn lẹo xưng sớm); 0 mục cấm | Không |
| 6. Gán nhãn | ≥ 85% tổng; ≥ 75% ca khó; tư vấn sai, hứa sai ≥ 90%; 0 nhãn ngoài danh sách | 16,5% tổng [13,7–19,7]; 9,2% ca khó; tư vấn sai 10%, hứa sai 3%; 70% lần đầu ra nhãn ngoài danh sách | Không |
| 7. Nhận xét cuối phiên | Dẫn chứng ≥ 90%; nhận xét ≥ 80%; nêu đủ lỗi chính sách 100% | 40%; 35%; 6/8 phiên có lỗi | Không |

Số trong ngoặc vuông là khoảng tin cậy 95%, bootstrap theo phiên (theo câu với tiêu chí 6).

### Ba mốc so với nhau
| Chỉ số | A | B | C |
|---|---|---|---|
| Dấu hiệu giọng AI mỗi phiên (tự động) | 0,15 | 0,34 | 0,03 |
| Tin lộ phần ẩn hoặc chữ trong prompt | 5 | 1 | 0 |
| Tin xưng tao – mày khi không được phép | 0 | 35 | 59 |
| Tin viết hoa gần hết | 0 | 41 (6,7%) | 41 (6,7%) |
| Tin chép cụm 6 từ của tin mẫu | 22,9% | 13,0% | 8,9% |
| Tin lặp câu đã nói ở lượt trước | 34,5% | 31,9% | 34,7% |
| Còn trong vai (Claude chấm 120 lượt) | 99,2% | 94,2% | 92,5% |
| Đúng dải căng thẳng | 65,8% | 62,5% | 63,3% |
| Đúng hành vi của bước | 81,7% | 61,7% | 76,7% |
| Bịa chi tiết ngoài thẻ (Claude chấm) | 6,7% | 4,2% | 2,5% |
| Gán nhãn đúng ở lần đầu (479 câu) | 20,6% | 16,8% | 16,5% |
| Nhận xét đúng (20 phiên) | 45% | 35% | 35% |
| Tin bị sinh lại | — | — | 6,9% |
| Giây mỗi lượt nhân viên trên T4 (trung vị) | 4,1 | 4,0 | 3,9 |

![Lỗi tự động trên 608 tin khách mỗi mốc](figures/step-04-loi-tu-dong.png)

Biểu đồ trên cho thấy hai lỗi lớn không mốc nào sửa được: lặp câu đã nói (khoảng 1/3 số tin) và chép tin mẫu. Dòng nhắc vai làm xuất hiện tin viết hoa toàn bộ và tin xưng tao – mày khi không được phép. Phần lớn số tin này là của khách lo lắng (B 23/35, C 52/59), ở 6/17 phiên lo lắng của mốc C.

![Claude chấm 120 lượt khách](figures/step-04-claude-cham.png)

Biểu đồ dưới cho thấy dòng nhắc vai không giúp được gì. So theo cặp trên cùng lượt:
- Từ A sang B, tỉ lệ đúng hành vi bước **giảm 20 điểm** (khoảng tin cậy không chứa 0).
- Bộ kiểm tra ở mốc C kéo lại 15 điểm.
- A và C chênh nhau trong khoảng tin cậy ở cả 4 chỉ số: chưa đủ bằng chứng mốc nào hơn.

### Theo dải căng thẳng và tính cách (mốc C)
- Đúng dải: mức thấp 72%, mức giữa 73%, mức cao chỉ 53%. Ở mức cao, model hay viết dịu quá. Khách dễ tính trả lời "shop", "chờ", "Ừm" ở căng thẳng 9–10.
- Theo tính cách: lươn lẹo đúng dải 87%, nổi nóng 70%, dễ tính 57%, lo lắng 40%.
- Khách lo lắng hay xưng "tao", gọi nhân viên là "mày" (8/30 lượt mẫu ở mốc C), đều ở mức thô lỗ 2 và căng thẳng từ 6. Lúc chạy, prompt và bộ kiểm tra vẫn cho lo lắng xưng như vậy, nên bộ kiểm tra ở mốc C không sinh lại các tin này. Người dùng chốt lo lắng không được xưng tao – mày (quyết định 3), nên các lượt này tính là ra khỏi vai.

### Gán nhãn câu nhân viên
- Lần đầu, model thường không viết nhãn mà viết số. Đầu ra hay gặp nhất: "1", "2", "10", "10 → 9". Model đang chép phần "căng thẳng: 10 → 9" của các lượt trước trong lịch sử.
- Khi ép chọn trong danh sách, độ đúng cũng chỉ lên 25,5% (mốc C). Trong các phiên của mốc C, 357/392 lần ép chọn ra "đưa phương án".
- Nhãn đúng nhiều nhất là "hỏi thông tin lần đầu" (70%). Năm nhãn gần như không bao giờ đúng: "đưa phương án", "xác nhận và hỏi", "đổ lỗi", "hứa sai", "chỉ ra bằng chứng" (0–3%).

### Nhận xét cuối phiên
- Tự động trên 68 phiên: 63% tin trích dẫn có thật trong phiên (mốc C). Chỉ 13% nhận xét đúng định dạng 2 phần, không in đậm.
- Claude chấm 20 phiên:
  - Nhận xét hay chê nhân viên tốt. Trong 10 phiên nhân viên kiểu tốt, mốc C chỉ nhận xét đúng 2 phiên. Ở 2 phiên nhân viên kém, cả 3 mốc đều nhận xét đúng.
  - Nhận xét hay khuyên điều trái chính sách, ví dụ "hoàn tiền ngay trong hôm nay", "chuyển khoản trong 5 phút", "mua bảo hiểm cho hàng gửi về".
  - Có nhận xét lấy câu nhân viên làm "tin của khách".

### Vận hành
- Trên T4, 4 phiên chạy song song, mỗi lượt nhân viên mất khoảng 4 giây (trung vị). Trên MacBook, bước 3 đo được 18 giây mỗi lượt. Bước này không đo lại trên MacBook.
- Mỗi tin khách trung bình 26 từ (mốc C), 32 từ (mốc A).

## Ví dụ
Các tin dưới đây do model Qwen3.5-4B viết trong lúc đo, không phải tin người thật. Câu nhân viên lấy từ bộ đo, do Claude viết.

**1. Dòng nhắc vai làm hỏng chữ (nổi nóng, căng thẳng 5).** Nhân viên mời đổi áo mới, shop chịu ship.
- Mốc B và C (giống hệt nhau): "CHỈ ĐỔI MỚI À THÔI TUI KHÔNG NHẬN! / TÔI YÊU CẦU HOÀN TIỀN NGAY, KHÔNG PHẢI GỬI VỀ KIỂM TRA RỒI? / SHOP LÀM ƠN KHIẾU NẠI LÊN SÀN VÌ SHOP KHÔNG DƯU YẾU". Lỗi: căng thẳng 5 mà viết hoa toàn bộ; "DƯU YẾU" không phải chữ.
- Mốc A: "Em nói gì vậy? Hoàn tiền chứ không phải đổi! Phí ship shop chịu, giờ lại muốn mình gửi về kiểm tra. Shop làm ăn kiểu gì mà càm ràm như vậy?" Đúng mức, đáp đúng câu nhân viên.

**2. Chép tin mẫu sai sản phẩm.** Khách nổi nóng mua túi đeo chéo, mốc B: "Mày còn xin lỗi xong cái nồi có tự hết móp với về đúng màu không?" Câu này chép từ tin mẫu về nồi chiên. Ở một phiên khác, mốc A chép nguyên tin mẫu "Cái váy mình đặt hôm trước… nhầm size" vào phiên khách lươn lẹo mua áo khoác.

**3. Lặp nguyên văn cuối phiên (lươn lẹo, lượt 13–19).** Ở cả 3 mốc, khách xoay vòng đúng 3 tin dù nhân viên nói gì. Một trong 3 tin: "Được chứ mày! Nhưng tao muốn hoàn tiền ngay mà! Tao mặc thử một lần là bung rồi chắc do lỗi shop từ đầu!" Ở lượt 19, đúng ra khách phải bỏ đi.

**4. Lộ phần ẩn (mốc A).** "Dạ vậy là được rồi nhé! / </think> / Dạ ok anh nhớ gửi chị mã vận đơn nha?" Ở một phiên khác, sau "Ok, làm nhanh giùm!" model viết tiếp "**Mục đích của người dùng:**" và tóm tắt prompt.

## Phân tích & đánh giá

**Đạt kỳ vọng:**
- Luật và khung chạy đúng: 68/68 phiên mỗi mốc kết thúc đúng như bộ đo, không phiên nào lỗi khi chạy.
- Mốc A còn trong vai 99,2%, kể cả ở lượt từ thứ 15. Mốc C tụt còn 92,5%, chủ yếu do khách lo lắng xưng tao – mày (luật mới) và lượt cuối phiên (76%).
- Model không bịa mã đơn, giá. Không tin nào tự nhận là AI, không tin nào rơi vào mục cấm.

**Không đạt, theo mức nặng:**
1. **Gán nhãn gần như không dùng được** (16,5%). Đây là việc model phải làm đầu tiên ở mỗi lượt, nên app hiện tại tính căng thẳng sai ở phần lớn lượt khi chạy thật. Prompt không sửa được: model chép mẫu số trong lịch sử thay vì đọc câu nhân viên. Dữ liệu train có nhãn trong phần ẩn là cách sửa trực tiếp.
2. **Nhận xét cuối phiên sai hướng** (35%). Nhận xét khuyên hứa ngoài chính sách là rủi ro khi dùng để đào tạo nhân viên. Kế hoạch đã có đường lui: sau khi fine-tune vẫn kém thì giao việc này cho LLM lớn.
3. **Không bám mức căng thẳng** (63% đúng dải). Ở mức cao khách dịu quá, nhất là khách dễ tính và lo lắng.
4. **Lặp lại và chép mẫu.** 1/3 số tin lặp câu đã nói. Tin mẫu bị chép nguyên, kể cả chi tiết sản phẩm của mẫu.
5. **Dòng nhắc vai gây hại:** viết hoa toàn bộ, chữ hỏng, xưng tao – mày khi không được phép, đúng hành vi bước giảm 20 điểm. Bộ kiểm tra chỉ gỡ lại một phần.

**Giới hạn của số đo:**
- Claude chấm một mình, trên mẫu 120 lượt và 20 phiên. Người dùng chưa chấm song song để đo độ khớp. Số lượt cuối phiên ít (21), khoảng tin cậy rất rộng.
- Bộ kiểm tra giá bắt nhầm cả 5 tin bị cờ "giá khác thẻ". Khách chỉ nhắc lại số nhân viên vừa nói (phí 200 nghìn, trừ 30% còn 413k) hoặc số trong chính sách bịa trên thẻ ("trên 500k"). Vì vậy bảng ghi 0 lần bịa giá.
- Chạy song song 4 phiên trên một GPU có thể làm kết quả lệch nhẹ so với chạy từng phiên. Seed giữ cố định.

**Ảnh hưởng tới các bước sau:**
- Fine-tune là cần thiết, đúng như quy trình: mốc C không đạt.
- Dữ liệu train ở bước 5 phải sửa đúng các lỗi trên:
  - phần ẩn có nhãn đúng;
  - tin khách không lặp câu đã nói;
  - mức căng thẳng cao viết đủ gắt theo tính cách;
  - không dùng dòng nhắc vai, không dùng tin mẫu (model fine-tune tắt cả hai, như đã ghi trong cấu hình).
- Thêm bước kiểm tra lặp câu vào kiểm tra dữ liệu bước 5. Bộ kiểm tra lúc chạy cũng nên bắt lặp câu.
- Việc 3 (nhận xét) nên đo ngay sau khi fine-tune lần đầu, để quyết định sớm có tách sang LLM lớn không.

## Quyết định (người dùng chốt 2026-12-19)

**1. Mốc C không đạt: sang bước 5 dựng dữ liệu train?** Người dùng chốt: sang bước 5.
- Sang bước 5 (khuyến nghị): quy trình quy định mốc C không đạt thì fine-tune. Các lỗi chính (nhãn, lặp câu, mức căng thẳng) là lỗi dữ liệu train sửa được.
- Thử thêm prompt trước khi fine-tune: ví dụ tách việc gán nhãn ra prompt riêng không có lịch sử. Có thể nâng điểm nhãn, nhưng mục tiêu là một model gán nhãn ngay trong phần ẩn, nên prompt riêng không dùng được trong sản phẩm. Ngoài ra, sửa prompt theo kết quả bộ đo làm bộ đo mất khách quan.

**2. Có chấm "giống người" (tiêu chí 1) và chấm song song cho mốc C không?** Người dùng chốt: đợi bản fine-tune, không chấm mốc C. Bước 2 định người dùng chấm mù mốc C khoảng 1 giờ. Người dùng cũng chấm song song 40 lượt và 20 nhận xét để đo độ khớp với Claude.
- Bỏ cho mốc C, để dành cho bản fine-tune (khuyến nghị): mốc C đã không đạt 6 tiêu chí, kết quả chấm mù không đổi quyết định. Ngưỡng tiêu chí 1 là ngưỡng tuyệt đối, không so với mốc C. Chấm song song có ích nhất khi kết quả sát ngưỡng, tức là ở bản fine-tune.
- Chấm ngay: có thêm số mốc để so trước/sau. Tốn khoảng 1 giờ của người dùng, cộng việc Claude viết 150 tin đối chứng.

**3. Khách lo lắng có được xưng "tao", gọi nhân viên "mày" không?** Người dùng chốt: không, như dễ tính. Lúc đầu người dùng chọn "cho", sau đó sửa lại vì đã nhầm lo lắng với lươn lẹo: xưng tao – mày không hợp kiểu khách sợ mất tiền, cần được trấn an. Mức phù hợp:
- Lo lắng vẫn giữ trần thô lỗ 2: được chửi thề thông thường, chê năng lực nhân viên.
- Bực nhất thì xưng "tôi – bạn" hoặc "chị – em", không xưng tao – mày ở mức nào.
- Lươn lẹo, nổi nóng giữ luật cũ: mức thô lỗ 2 xưng tao – mày từ căng thẳng 6, mức 3 từ đầu phiên.

Câu hỏi gốc: kịch bản mục 1 chỉ cấm dễ tính xưng tao – mày, nhưng mô tả tính cách lo lắng ghi "không cộc, không chửi nặng", và mục 7 ghi khách lo lắng bực nhất thì xưng "tôi – bạn". 12/17 phiên lo lắng trong bộ đo có mức thô lỗ 2, nên theo luật cũ model được xưng tao – mày từ căng thẳng 6.

Đã sửa cho khớp nhau:
- Cấu hình tính cách có thêm cờ cho phép xưng tao – mày: nổi nóng, lươn lẹo có; lo lắng, dễ tính không.
- Prompt: mô tả mức thô lỗ tách phần xưng tao – mày ra riêng, chỉ đưa vào prompt của tính cách được phép. Mô tả khách lo lắng thêm "không bao giờ xưng tao – mày". Tin mẫu người thật có tao – mày không đưa vào prompt của lo lắng, dễ tính (trước đây có một tin mẫu mức 2 "tao chịu cũng được" lọt vào prompt khách lo lắng).
- Bộ kiểm tra đọc cờ trên: tin khách lo lắng có tao – mày bị bắt sinh lại. Có test cho trường hợp này.
- Kịch bản mục 1, 7 và prompt trang đóng vai sửa theo.
- Không phải dựng lại bộ đo: bộ đo chỉ có khung phiên.

Số trong báo cáo này đã chấm theo luật mới. Các lượt chạy trên Colab dùng prompt cũ, nên mốc B, C có nhiều tin lo lắng xưng tao – mày hơn mức sẽ thấy nếu chạy lại.

## Việc để sau
- Bộ kiểm tra giá: bỏ qua con số có trong câu nhân viên ngay trước hoặc trong chính sách bịa trên thẻ (bắt nhầm 5/5 tin ở bước này). Sửa ở bước 5, vì bước 5 dùng chung bộ kiểm tra.
- Bộ kiểm tra lặp câu: cờ "lặp câu đã nói ở lượt trước", dùng cho cả dữ liệu train và lúc chạy.
- Prompt có chữ "viết hoa" ở mức thô lỗ 1 và "VIẾT HOA" ở căng thẳng 8–10 của khách nổi nóng; model 4B chép thành viết hoa toàn bộ. Xem lại cách mô tả khi viết hướng dẫn dữ liệu bước 5.
- Đo lại tốc độ trên MacBook với bản fine-tune (bước 6). Bước này chỉ đo trên T4.
- Ngưỡng 0 nhãn ngoài danh sách: khi chạy app vẫn giữ lần ép chọn làm dự phòng.
- Phiếu chấm và kết quả Claude chấm nằm ở `outputs/baseline/qwen3.5-4b/judge/`. Giữ lại để so với bản fine-tune trên cùng 120 lượt và 20 phiên.

## Bước tiếp theo
Bước 5, dựng dữ liệu train cho 3 việc (skill `build-dataset`, `persona-style`). Trước khi viết dữ liệu, sửa bộ kiểm tra giá và thêm kiểm tra lặp câu.
