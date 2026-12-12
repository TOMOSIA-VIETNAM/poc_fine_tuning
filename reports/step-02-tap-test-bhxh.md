# Bước 02 — Tập test thực tế từ cổng hỏi đáp BHXH
> Ngày: 2026-11-30 · Trạng thái: Hoàn thành (đã chốt: Test 2 chỉ chấm hành vi; dùng toàn bộ tập phụ) · Script: `src/poc/steps/s02_collect_bhxh.py` · Số liệu: `reports/data/step-02.json`, `reports/data/step-02-review-labels.json`
>
> Nguồn: Cổng TTĐT BHXH Việt Nam (baohiemxahoi.gov.vn/hoidap). Chỉ dùng trang công khai, tải ≤ 1 request/giây.

## Tóm tắt
- Đã thu **590 câu hỏi thật đã có trả lời** (gửi từ 01/2019 đến 04/2025), lấy đều 60 câu mỗi lĩnh vực. Riêng lĩnh vực Tai nạn lao động chỉ có 50 câu. Tải mất 26 phút, không có lỗi.
- Phân loại theo kiểu câu trả lời:
  - **264 câu giải thích chính sách**: dùng làm Test 2 chính.
  - **293 câu tra hồ sơ cá nhân** và **33 câu chuyển nơi khác**: dùng làm tập phụ để đo xem model có biết chỉ đường thay vì trả lời bừa không.
- Đã ẩn danh **910 chỗ** chứa thông tin cá nhân, nằm trong 301 câu (51%). Mã số BHXH và họ tên chiếm nhiều nhất. Sau khi ẩn danh, bộ quét không còn thấy dãy số dài, email hay tên nào sót.
- Có hai khác biệt lớn so với dữ liệu train:
  - Câu hỏi thật dài gấp khoảng 4 lần (trung vị 70 từ, hdpl 18 từ) và viết tắt, sai chính tả nhiều.
  - Đáp án của BHXH dựa trên **luật trước 7/2025**: 32% câu chính sách ghi rõ Luật BHXH 2014. Trong khi đó, tập train đã bỏ hết các cặp trích Luật BHXH 2014. Vì vậy **không thể chấm Test 2 theo kiểu "giống đáp án"**. Đây là quyết định cần chốt.

## Luồng xử lý
```mermaid
flowchart LR
    A["Cổng hỏi đáp BHXH<br/>10 lĩnh vực<br/>lọc 01/2019–05/2025"] -- "330 trang danh sách<br/>chọn ngẫu nhiên" --> B["590 câu đã trả lời<br/>(≤ 2 câu/trang)"]
    B -- "bản thô → data/raw/bhxh" --> C["Ẩn danh<br/>910 chỗ thay token"]
    C --> D["Phân loại bằng regex"]
    D --> E["Test 2 chính<br/>264 câu chính sách"]
    D --> F["Tập phụ chỉ đường<br/>293 tra hồ sơ + 33 chuyển nơi khác"]
```

Cách lấy mẫu: với mỗi lĩnh vực, chọn ngẫu nhiên các trang danh sách đã lọc theo thời gian. Mỗi trang lấy tối đa 2 câu "Đã trả lời" để mẫu rải đều theo thời gian, không dồn vào vài ngày. Server trả mỗi trang mất khoảng 4 giây, nên script chạy 3 luồng song song nhưng dùng chung một bộ giãn cách, đảm bảo tốc độ gửi vẫn ≤ 1 request/giây. Các trang đã tải được lưu làm cache, nên chạy lại script không phải gửi request mới.

## Dữ liệu trước và sau khi xử lý
Ví dụ là câu hỏi `165508` (Ốm đau, thai sản; gửi 12/6/2023), thuộc nhóm tra hồ sơ.

```mermaid
flowchart LR
    H["Trang chi tiết HTML<br/>~75 KB"] -- "bóc theo nhãn<br/>'Người gửi:', 'Nội dung câu hỏi:'…" --> P["Bản thô<br/>(chỉ ở data/raw)"]
    P -- "nối dòng gãy" --> J["Câu hỏi, câu trả lời<br/>thành đoạn văn"]
    J -- "thay thông tin cá nhân<br/>bằng token" --> A["Bản ẩn danh"]
    A -- "regex trên câu trả lời" --> C["+ kiểu câu trả lời<br/>+ cờ trích luật"]
    C --> O["bhxh_test.parquet<br/>1 dòng"]
```

**Trước: trang HTML sau khi script bóc các ô.** Trang có khoảng 75 KB HTML, gồm cả menu, danh sách câu hỏi khác và chân trang. Script chỉ lấy các ô sau nhãn "Người gửi:", "Lĩnh vực:", "Trạng thái:", "Ngày gửi:", "Ngày trả lời:", "Nội dung câu hỏi:", "Câu trả lời:", và bỏ hết từ "DANH MỤC HỎI ĐÁP" trở xuống. Bản này chứa thông tin cá nhân thật nên chỉ nằm trong `data/raw/`. Dưới đây các giá trị cá nhân được thay bằng «…» **trong báo cáo**:

```json
{
  "sender": "«họ tên người gửi»",
  "field": "Ốm đau, thai sản",
  "status": "Đã trả lời",
  "asked": "12/06/2023",
  "answered": "23/06/2023",
  "question": [
    "Tôi tên «họ tên», số BHXH «10 chữ số»",
    "Tôi sinh con ngày 25.04.2023",
    "Vài ngày sau tôi đã nop đủ hồ sơ đề nghị hưởng tiền thai sản cho công ty",
    "Nhưng đến nay tôi chưa thấy thông tin hưởng thai sản cập nhật trên VSSID",
    "Vậy hồ sơ của tôi đã được duyệt chưa và khi nào được chi trả ạ ?"
  ],
  "answer": [
    "Qua tra cứu, hồ sơ đề nghị hưởng chế độ thai sản của bạn đã được xét duyệt với mã quyết toán «11 chữ số», thời gian hưởng từ 25/04/2023 đến 24/10/2023 và được chi trả qua tài khoản «số tài khoản» của đơn vị sử dụng lao động. Đề nghị bạn liên hệ với đơn vị - nơi bạn đang làm việc để được hỗ trợ"
  ]
}
```

**Sau: một dòng trong `data/processed/bhxh_test.parquet`.** Thông tin cá nhân được thay bằng token trong ngoặc vuông. Ô `sender` bị bỏ, nhưng tên người gửi vẫn được dùng để tìm và thay tên đó trong câu hỏi, câu trả lời:

```json
{
  "id": "165508",
  "url": "https://baohiemxahoi.gov.vn/hoidap/Pages/default.aspx?ItemID=165508",
  "category_id": 3,
  "category": "Ốm đau, thai sản",
  "asked_date": "2023-06-12",
  "answered_date": "2023-06-23",
  "question": "Tôi tên [TÊN], số BHXH [MÃ_BHXH] Tôi sinh con ngày 25.04.2023 Vài ngày sau tôi đã nop đủ hồ sơ đề nghị hưởng tiền thai sản cho công ty Nhưng đến nay tôi chưa thấy thông tin hưởng thai sản cập nhật trên VSSID Vậy hồ sơ của tôi đã được duyệt chưa và khi nào được chi trả ạ ?",
  "answer": "Qua tra cứu, hồ sơ đề nghị hưởng chế độ thai sản của bạn đã được xét duyệt với mã quyết toán [MÃ_KHÁC], thời gian hưởng từ 25/04/2023 đến 24/10/2023 và được chi trả qua tài khoản [STK] của đơn vị sử dụng lao động. Đề nghị bạn liên hệ với đơn vị - nơi bạn đang làm việc để được hỗ trợ",
  "answer_type": "tra_ho_so",
  "type_rule": "personal_data",
  "needs_review": false,
  "question_words": 61,
  "answer_words": 63,
  "days_to_answer": 11,
  "has_legal_ref": false,
  "cites_old_law": false
}
```

| Trường | Lấy từ đâu / làm gì |
|---|---|
| `question`, `answer` | Nối các dòng gãy thành đoạn, rồi thay thông tin cá nhân bằng token `[TÊN]`, `[MÃ_BHXH]`, `[CCCD]`, `[SĐT]`, `[EMAIL]`, `[STK]`, `[SỐ_HỒ_SƠ]`, `[MÃ_KHÁC]`… |
| `answer_type` | Kiểu câu trả lời: `chinh_sach`, `tra_ho_so` hoặc `chuyen_noi_khac` |
| `type_rule` | Luật regex nào đã quyết định kiểu. Ở ví dụ: `personal_data`, vì câu trả lời có "Qua tra cứu" và token `[STK]` |
| `needs_review` | `true` khi câu bị xếp vào `chinh_sach` mà không khớp luật nào (59 câu) |
| `has_legal_ref`, `cites_old_law` | Câu trả lời có trích văn bản luật không; có ghi rõ Luật BHXH 2014 không |
| `days_to_answer` | Số ngày từ lúc gửi tới lúc trả lời; chỉ để thống kê |

Với một câu chính sách, ví dụ câu `20576`, các cờ khác hẳn: `answer_type: "chinh_sach"`, `type_rule: "legal_ref"`, `has_legal_ref: true` và `cites_old_law: true`, vì câu trả lời mở đầu bằng "Khoản 2 Điều 31 Luật BHXH năm 2014…".

## Kết quả

### Cơ cấu theo lĩnh vực và kiểu câu trả lời
![Số câu theo lĩnh vực và kiểu câu trả lời](figures/step-02-categories.png)

Gần một nửa số câu là nhờ tra hồ sơ cá nhân, đặc biệt ở các lĩnh vực "Sổ BHXH – Thẻ BHYT" (46/60), "Câu hỏi khác" (38/60) và "Ốm đau, thai sản" (38/60). Câu chính sách nhiều nhất ở Hưu trí (37) và Tai nạn lao động (34).

| Kiểu câu trả lời | Số câu | Luật phân loại khớp | Độ dài câu trả lời (trung vị) |
|---|---:|---|---:|
| Giải thích chính sách | 264 | có trích văn bản: 205 · không khớp luật nào, gắn cờ xem lại: 59 | 248 từ |
| Tra hồ sơ cá nhân | 293 | có dữ liệu cá nhân / "qua tra cứu…": 214 · "không có cơ sở tra cứu" vì thiếu mã số: 79 | 200 từ |
| Chuyển nơi khác | 33 | ngắn, chỉ có địa chỉ liên hệ: 24 · "không thuộc thẩm quyền": 9 | 50 từ |

### Kiểm tra tay việc phân loại (Claude đọc toàn văn từng câu)
| Vòng | Mẫu | Khớp |
|---|---|---:|
| 1, trước khi sửa luật | 10 câu mỗi kiểu, script chọn | 25/30 |
| 2, sau khi sửa luật | 10 câu mỗi kiểu, mẫu mới không trùng vòng 1 | 29/30 |

Các lỗi ở vòng 1 dẫn tới ba lần sửa luật:
- Câu "Do bạn không cung cấp… nên **chưa có** cơ sở để tra cứu" bị xếp vào chính sách → bổ sung "chưa có / không thể tra cứu".
- Cụm "cơ sở dữ liệu" nằm trong một câu giải thích chung về thẻ BHYT, khiến câu đó bị xếp nhầm vào tra hồ sơ → chỉ nhận khi có "trên/theo/qua cơ sở dữ liệu".
- Thêm mẫu "đã liên hệ với bạn qua số điện thoại" vào nhóm tra hồ sơ.

Ở vòng 2, cả 10 câu được xếp vào "chính sách" đều đúng, kể cả 2 câu thuộc nhóm gắn cờ xem lại. Đây là nhóm quan trọng nhất vì là Test 2 chính. Lỗi duy nhất của vòng 2 là nhầm giữa "chuyển nơi khác" và "tra hồ sơ", và luật đã được sửa xong. Hai nhóm này đều thuộc tập phụ và có cùng đáp án mong đợi (chỉ đường), nên nhầm lẫn giữa chúng ảnh hưởng ít.

### Ẩn danh
![Thông tin cá nhân đã ẩn danh](figures/step-02-pii.png)

Người dân thường ghi kèm mã số BHXH, CCCD, ngày sinh để nhờ tra cứu, và câu trả lời của BHXH cũng nhắc lại các thông tin này. Vì vậy ẩn danh được áp dụng cho **cả câu hỏi lẫn câu trả lời**. Ví dụ sau khi ẩn danh:

> Em tên là [TÊN] CMND :[CMND] , BHXH số :[MÃ_BHXH] vào ngày 25 .10 . 2021 em có nộp BHXH 1 lần qua bưu điện… hồ sơ số [SỐ_HỒ_SƠ] đã bị t…

> Qua kiểm tra, rà soát dữ liệu số sổ BHXH [MÃ_BHXH] cho kết quả [TÊN], tham gia đóng BHXH tự nguyện quá trình như sau…

Hai số công khai của BHXH (tổng đài 1900 9068 và 024 37899999) được giữ lại, vì đây là thông tin chỉ đường mà model cần học. Ô "Người gửi", email và tên cán bộ trả lời không được lưu vào file đã xử lý.

Cách kiểm tra:
- Bộ quét tự động tìm dãy số ≥ 9 chữ số (kể cả có dấu cách), email và cụm "tên là X" chưa được thay: còn 0 chỗ.
- Mình đã xem tay toàn bộ khoảng 630 tên mà script nhận diện được để loại các trường hợp nhận nhầm. Ví dụ có người ghi "Quá trình tham gia" vào ô tên, hoặc tên một chữ như "Chi" trùng với chữ "chi trả". Tên một chữ chỉ bị thay khi đứng sau "ông/bà/tên là", để không làm hỏng các cụm như "chi trả" hay "Hà Nội".

### Văn phong câu hỏi thật so với hdpl
![Độ dài câu hỏi BHXH so với hdpl](figures/step-02-question-length.png)

Câu hỏi trên cổng có trung vị **70 từ**, gấp gần 4 lần câu hỏi trong tập train hdpl (18 từ). Lý do là người dân kể cả hoàn cảnh, các mốc thời gian, rồi mới đặt câu hỏi. Họ cũng viết tắt và viết không dấu, ví dụ: *"E đi lm cty nghỉ thai sản lấy bảo hiểm thai sản được 1 năm rồi, e nghỉ cty, giờ e có bầu 1 tháng xin vô cty đi làm lại thì e còn được tiền bảo hiểm sinh không à"*. Đây đúng là khoảng cách mà Test 2 cần đo.

### Thông tin khác
- Năm gửi câu hỏi bị lệch: 2021 có 220 câu (37%), trong khi 2019 chỉ có 7 câu và 2025 có 27 câu. Lý do là năm 2021 có nhiều câu đã được trả lời trên cổng, nên chọn ngẫu nhiên theo trang sẽ rơi vào năm này nhiều hơn.
- Thời gian từ lúc gửi đến lúc được trả lời: trung vị 7 ngày, 90% số câu được trả lời trong vòng 28 ngày. Có 11 câu có ngày trả lời sớm hơn ngày gửi, có thể do lỗi nhập liệu trên cổng. Cột này không dùng cho đánh giá.
- Trong 264 câu chính sách, 77,7% có trích văn bản pháp luật và **32,2% ghi rõ Luật BHXH 2014**. Con số thật còn cao hơn, vì nhiều câu chỉ ghi "Luật BHXH" mà không ghi năm.

## Phân tích & đánh giá

**Đạt kỳ vọng**
- Đủ cỡ mẫu: 264 câu chính sách, nhiều hơn mức khoảng 200 cần cho khoảng tin cậy bootstrap. Ngoài ra có 326 câu cần chỉ đường để đo xem model có biết từ chối không, một hành vi mà Test 1 không đo được.
- Đây là câu hỏi thật, văn phong đời thường, khác hẳn câu hỏi biên tập của thuvienphapluat. Vì vậy Test 2 đo được việc model có hiểu câu hỏi thật hay không, thay vì chỉ học thuộc kiểu câu hỏi của tập train.
- Việc ẩn danh được kiểm tra hai lớp (quét tự động + xem tay danh sách tên). Script chạy lại được từ cache mà không gửi request mới.

**Vấn đề và rủi ro**
1. **Đáp án theo luật cũ (rủi ro lớn nhất).** Luật BHXH 2024 có hiệu lực từ 01/7/2025, còn câu trả lời trên cổng đều trước mốc này. Ở bước 1.1, tập train đã bỏ hết các cặp trích Luật BHXH 2014. Kết quả là ở những chủ đề luật đã thay đổi (điều kiện hưởng BHXH một lần, thai sản, lương hưu), câu trả lời đúng theo luật mới của model fine-tune sẽ **lệch với đáp án của BHXH**. Nếu dùng ROUGE-L hoặc so căn cứ với đáp án trên Test 2, model sẽ bị chấm thấp oan.
2. **Phân loại bằng regex vẫn còn chỗ mơ hồ.** Có những câu trả lời vừa giải thích luật vừa nói "chưa đủ thông tin để tra cứu", và ranh giới giữa "chính sách" và "tra hồ sơ" ở những câu này phụ thuộc vào cách người chấm hiểu. 59 câu chính sách gắn cờ xem lại có trong file kết quả (cột `needs_review`).
3. **Ẩn danh dựa trên mẫu câu.** Tên viết không kèm "tôi tên là" hay "ông/bà" vẫn có thể sót (bộ quét không bắt được trường hợp này). Địa chỉ cấp phường/quận được giữ lại vì ít khả năng xác định danh tính một người.
4. **Lệch năm** về 2021. Ảnh hưởng ít vì Test 2 đo kỹ năng trả lời, không đo luật của một năm cụ thể.

**Ảnh hưởng tới các bước sau**
- Bước 3: so trùng câu hỏi Test 2 với tập train hdpl (thuvienphapluat có thể đăng lại câu hỏi của cổng), loại các câu gần trùng. Xuất `eval_test2.jsonl` (chính sách) và `eval_test2_aux.jsonl` (chỉ đường).
- Bước 4 và 6: chấm Test 2 theo phương án được chốt ở mục dưới.

## Quyết định cần chốt
1. **Chấm Test 2 thế nào khi đáp án theo luật cũ?**
   - A. **Chỉ chấm hành vi**: trích dẫn có thật (đối chiếu danh mục văn bản), đúng tiếng Việt, đúng format, có câu miễn trừ, kèm chấm tay mù. Không tính ROUGE hay độ khớp căn cứ so với đáp án BHXH. Đáp án BHXH chỉ được hiện cho người chấm tay để tham khảo, kèm ghi chú "theo luật trước 7/2025".
   - B. Tính cả ROUGE và độ khớp căn cứ như Test 1: dễ so sánh, nhưng phạt sai model fine-tune ở các chủ đề luật đã đổi.
   - C. Chỉ giữ những câu mà đáp án không phụ thuộc phiên bản luật: phải phân loại tay khoảng 264 câu, tốn công và còn chủ quan.
   - **Khuyến nghị A**: phù hợp với mục tiêu đo kỹ năng hiểu câu hỏi thật, trích dẫn và chỉ đường. Độ chính xác so với đáp án đã được đo ở Test 1, vì Test 1 cùng thời kỳ luật với tập train.
2. **Tập phụ chỉ đường (326 câu): dùng toàn bộ hay lấy mẫu?** Khuyến nghị dùng toàn bộ. Sinh câu trả lời cho 590 câu × 2 model trên T4 vẫn nằm trong giới hạn GPU miễn phí. Bước 3 sẽ ước lượng lại theo số token đo thật.

## Ghi chú kỹ thuật
- Hàm vẽ biểu đồ dùng chung (`vn`, `style`, màu) và hàm nối dòng bị gãy được chuyển vào `src/poc/common/charts.py` và `src/poc/common/text.py`, vì bước 2 cũng cần dùng. Đã chạy lại bước 1 và 1.1: số liệu và file kết quả giống hệt bản cũ.
- Các con số về lần tải (930 trang, 26,2 phút, 0 lỗi) lấy từ log của lần chạy đầy đủ. Mục `crawl` trong `step-02.json` phản ánh lần chạy lại gần nhất, đọc từ cache.

## Bước tiếp theo
Bước 3: dựng dataset SFT (format chat, cắt gọn câu trả lời, mẫu từ chối, so trùng Test 2 với train), sau khi chốt các quyết định ở trên.
