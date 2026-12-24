# Bước 01 — Hội thoại người dùng đóng vai khách
> Ngày: 2026-12-17 · Trạng thái: Hoàn thành · Script: `src/poc/steps/s01_roleplay_page.py`, `src/poc/steps/s01_roleplay_stats.py` · Trước đó: [step-01-tim-nguon-du-lieu.md](step-01-tim-nguon-du-lieu.md)

## Tóm tắt
- Shop không có chat thật, nên nguồn người thật duy nhất là người dùng tự đóng vai khách. Người dùng đã đóng xong 8 hội thoại, tổng 125 tin khách.
- Người dùng sửa từ câu mẫu Claude viết sẵn: giữ nguyên 87 tin (69,6%), sửa 34 tin (27,2%), tự gõ 4 tin (3,2%), xoá 8 câu mẫu. Không sửa câu nhân viên nào, không ghi chú.
- Hội thoại đóng trên khung ngày 2026-12-16, trước khi có luật "khách cố giữ trước khi bỏ đi". Vì vậy chỉ dùng **câu văn** của người dùng, không dùng **diễn biến** (khách bỏ đi lúc nào, phản ứng theo bước).
- Điều quan trọng nhất: chỗ người dùng sửa cho thấy 4 lệch giữa câu mẫu của Claude và cách người dùng hình dung khách:
  - người dùng xưng "tao – mày" sớm hơn luật cho phép;
  - khách dễ tính phản bác chứ không nhận lỗi;
  - người dùng bỏ kiểu mỉa "cảm ơn shop nha… tuyệt vời";
  - lúc giận, người dùng viết một tin dài liền mạch.

## Luồng xử lý
```mermaid
flowchart LR
    A["Khung 8 hội thoại<br/>(luật kịch bản)"] --> B["Trang đóng vai<br/>129 câu mẫu Claude viết"]
    B --> C["Người dùng sửa / gõ"]
    C -->|125 tin khách| D[roleplay.jsonl]
    D --> E["s01_roleplay_stats<br/>đếm theo nguồn gốc tin"]
    E --> F[reports/data/step-01-roleplay.json]
```

## Kết quả
| Hội thoại | Tính cách | Thô lỗ | Giữ | Sửa | Tự gõ | Xoá câu mẫu |
|---|---|---|---|---|---|---|
| 01 | Lươn lẹo, lớn tuổi | 1 | 14 | 0 | 0 | 0 |
| 02 | Lươn lẹo, mỉa | 3 | 6 | 16 | 0 | 1 |
| 03 | Nổi nóng, rành luật | 2 | 10 | 5 | 0 | 2 |
| 04 | Lo lắng, lớn tuổi | 1 | 14 | 1 | 0 | 0 |
| 05 | Nổi nóng, mỉa | 3 | 8 | 4 | 1 | 3 |
| 06 | Lo lắng, im rồi bùng | 2 | 15 | 1 | 0 | 0 |
| 07 | Dễ tính, cộc | 1 | 7 | 3 | 1 | 1 |
| 08 | Dễ tính, lớn tuổi | 1 | 13 | 4 | 2 | 1 |

- Người dùng sửa nhiều nhất ở các hội thoại thô lỗ 2–3 (02, 03, 05) và ở khách dễ tính (07, 08). Gần như giữ nguyên ở khách lớn tuổi và khách lo lắng (01, 04, 06).
- Tin người dùng sửa hoặc tự gõ dài hơn câu mẫu: trung bình 13,0 và 13,8 từ, so với 7,7 từ ở tin giữ nguyên.
- 20 tin có xưng "tao/mày/mi/tụi mày". Lượt đầu tiên xưng như vậy:
  - 02: ngay tin mở đầu, căng thẳng 6, thô lỗ 3;
  - 03: căng thẳng 6, thô lỗ 2;
  - 05: căng thẳng 9.
  Luật hiện tại chỉ gợi ý tao/mày từ căng thẳng 8.
- Ô chọn "Khách xưng – gọi nhân viên" vẫn để "mình – shop" ở cả 3 hội thoại trên, dù tin nhắn xưng tao. Người dùng đổi xưng hô ngay trong câu chứ không qua ô chọn.

## Ví dụ
Câu mẫu do Claude viết; câu sửa do người dùng viết (không phải dữ liệu thật của khách).

**Khách dễ tính bị đổ lỗi** (08, nhân viên: "Dạ tại cô đặt mà không đọc kỹ mô tả sản phẩm ạ")
- Mẫu: `uh la tai co` / `lan sau co mua cho khac cho de`
- Người dùng: `tai nhan vien luc ban khong giai thich ro thi sao co biet duoc` / `dich vu tu van ben nay te hon ben dien may xanh nhieu do`
- Câu mẫu cho khách nhận lỗi. Người dùng cho khách phản bác và chê thẳng, vẫn lịch sự, không chửi.

**Khách nổi nóng bị xin lỗi lần 2** (03, nhân viên xin lỗi vì máy xay không vừa ý)
- Mẫu: `xin lỗi hoài` / `trả lời câu phí ship đi`
- Người dùng: `mi lì rứa mi giải quyết thì không giải quyết cứ xin lỗi hoài vậy, tao có cần lời xin lỗi của mi đâu, hoàn tiền cho tao, tao nhắc lại tao không chịu phí ship đâu nhé`
- Người dùng gộp thành một tin dài, nối bằng dấu phẩy, giọng miền Trung ("mi", "rứa"). Câu mẫu thì tách thành nhiều tin ngắn.

**Mỉa mai** (02, nhân viên xin lỗi văn mẫu)
- Mẫu: `cảm ơn shop nha, xin lỗi xong là mặt mình hết mẩn liền`
- Người dùng: `xin lỗi xong thì mặt tao có bớt mẩn đỏ không`
- Người dùng giữ ý mỉa nhưng chuyển sang câu hỏi vặn. Ở hội thoại 05, hai câu khen ngược bị xoá: "giỏi thật đó, kiểm tra 3 lần chưa ra" và "cảm ơn shop nha, dịch vụ tuyệt vời thật sự".

## Phân tích & đánh giá
**Câu mẫu dùng được ở tính cách nhẹ, còn hiền ở tính cách nặng.** Người dùng giữ gần như toàn bộ câu mẫu của khách lớn tuổi và lo lắng. Ở thô lỗ 2–3, người dùng sửa thêm ba thứ: xưng tao – mày, chửi thẳng ("con chó", "tụi bây"), và đòi trả lời có/không ("có trả tiền không nói tiếng", "có xử lí hay không?"). Kiểu đòi có/không này khớp với nấc "tối hậu thư" vừa thêm vào kịch bản ngày 2026-12-17.

**Bốn lệch cần sửa trong kịch bản và bản giao việc** (chi tiết ở mục *Quyết định cần chốt*):
1. Xưng tao – mày: người dùng dùng từ căng thẳng 6, không đợi tới 8.
2. Khách dễ tính: không nhận lỗi khi bị đổ lỗi. Khách phản bác, phê bình thẳng ("mình phê bình với cách làm việc của shop nhé"), hỏi "chờ bao lâu nữa".
3. Mỉa kiểu "cảm ơn shop nha… tuyệt vời" lặp nhiều nên lộ khuôn. Nên ưu tiên câu hỏi vặn.
4. Lúc giận nhất, khách có thể nhắn một tin dài liền mạch, không chỉ nhiều tin ngắn.

**Đặc trưng văn phong đáng ghi vào danh sách "giống người":**
- giọng địa phương (mi, rứa);
- từ tiếng Anh xen vào (note lại, vote 1 sao);
- viết hoa đầu câu lúc có lúc không ("Ai bảo mày…");
- chính tả không đều (xử lí / xử lý, ah thay cho à);
- dấu "?" đặt cuối câu hỏi ép.

**Rủi ro và giới hạn:**
- 69,6% tin là câu Claude viết, người dùng giữ nguyên. Không có hội thoại nào tắt câu mẫu. Vì vậy bộ này **không làm được mốc "người thật gõ"**: chỉ 38 tin (sửa và tự gõ) thật sự là chữ người dùng.
- Một người đóng vai, 8 hội thoại: đủ để thấy hướng lệch, chưa đủ để đo.
- Diễn biến theo khung cũ (khách bỏ đi sau 2 lượt) đã hết hiệu lực, không dùng.
- Một tin nhắc tên thương hiệu thật ("điện máy xanh"). Trong dữ liệu train, tên thương hiệu thật có thể khiến model nhắc tên doanh nghiệp thật.

**Ảnh hưởng tới các bước sau:**
- Bước 2 (bộ đo): chỉ dùng 38 tin người dùng sửa hoặc tự gõ làm mẫu văn phong người, ghi rõ nguồn gốc từng tin (`message_origin`).
- Bước 5 (dữ liệu train): bản giao việc cho agent cần sửa theo 4 lệch trên trước khi sinh dữ liệu.
- Bộ kiểm tra: lỗi bắt nhầm "khách xin lỗi nhân viên" vẫn còn (khách nhắc lại lời xin lỗi của nhân viên); đã ghi ở PROGRESS.

## Quyết định cần chốt
Người dùng đồng ý cả 5 khuyến nghị ngày 2026-12-17; điểm 5 sửa theo ý người dùng. Đã ghi vào kịch bản (mục 1, 7, 9), bản giao việc, trang đóng vai.
1. **Khi nào khách được xưng tao – mày.** Câu hỏi: giữ luật cũ (căng thẳng từ 8) hay nới. Chốt: nới. Thô lỗ 3 thì được từ đầu phiên, thô lỗ 2 thì từ căng thẳng 6, khách dễ tính không bao giờ. Lý do: đúng cách người dùng tự xưng ở 02 và 03.
2. **Khách dễ tính khi bị đổ lỗi hoặc bắt chờ.** Chốt: thêm vào dấu hiệu bắt buộc "phản bác khi bị đổ lỗi, phê bình thẳng nhưng lịch sự, hỏi chờ bao lâu"; không nhận lỗi về mình. Vẫn không chửi, không dọa, không viết hoa, không xưng tao – mày.
3. **Mỉa mai.** Chốt: khuôn "cảm ơn shop nha… tuyệt vời" tối đa một lần mỗi hội thoại, ưu tiên câu hỏi vặn. Cho phép khách giận nhắn một tin dài liền mạch.
4. **Mốc người thật.** Câu hỏi: đóng thêm hội thoại tắt câu mẫu hay bỏ mốc này. Chốt: người dùng đóng thêm 2 hội thoại tắt câu mẫu trên khung mới. Lý do: không có mốc này thì không biết AI đóng vai khách hàng cách chữ người thật bao xa.
5. **Tên thương hiệu thật.** Chốt (người dùng sửa khuyến nghị): không dùng tên thật ở đâu cả, kể cả bộ đo, để tránh dính bản quyền. Thay bằng tên bịa: "điện máy Vạn Khải", "điện máy Lam Hà Phát". Ngày 2026-12-17 Claude tìm trên web hai tên này, không thấy cửa hàng nào trùng. Tin của người dùng đã đổi "điện máy xanh" thành "điện máy Vạn Khải" trong `data/interim/`; bản gốc lưu ở `data/raw/roleplay/roleplay_goc.jsonl`.

## Hai hội thoại đóng thêm (2026-12-17, khung mới)
Số liệu: `reports/data/step-01-roleplay-2.json`. File `roleplay-2.jsonl`. Lần đầu file này lưu đè lên `roleplay.jsonl`; Claude đã khôi phục bản cũ từ bản sao.
- **"Dùng câu mẫu" vẫn bật** ở cả hai hội thoại, nên chưa có mốc người gõ hoàn toàn:
  - 02 (dễ tính): giữ 9/14 tin;
  - 08 (nổi nóng, thô lỗ 3): sửa 18/21 tin, tự gõ 2, giữ 1. Tin sửa dài trung bình 21,1 từ; người dùng gần như viết lại toàn bộ, chỉ giữ ý của câu mẫu.
- 08 khớp các nấc cố giữ vừa thêm:
  - nấc 1, nêu lý do: nghỉ làm chờ shipper, đã gửi video mở hộp;
  - nấc 2: đòi gặp chủ, dọa 1 sao, bóc phốt;
  - nấc 3, tối hậu thư: "trong hôm nay phải có câu trả lời", nhắc lại hạn 5h chiều.
  Câu mỉa đều là câu hỏi vặn ("kho tụi bây rộng quá hay sao…", "xin lỗi xong cái chảo có tự hết móp với về đúng màu không"). Xưng "tụi mày", "tụi bây" ngay từ lượt thứ 2.
- 02: khách dễ tính lúc bỏ đi nói thẳng "bực lắm rồi đấy nhé", "lần này là lần cuối mình mua hàng bên này", "làm ăn như vậy không tồn tại được lâu dài đâu nhé shop". Gặp câu lạc đề lần 2, khách hỏi thẳng "thật sự shop có muốn hỗ trợ mình không vậy" chứ không mỉa nhẹ. Cả hai chỗ đều mạnh hơn kịch bản hiện tại cho phép ở khách dễ tính.
- Chỗ người thật tự nhiên mà bộ kiểm tra có thể bắt nhầm:
  - gọi nồi chiên là "cái chảo";
  - gõ sai "mua hành" thay cho "mua hàng";
  - trộn từ hai miền ("phết", "ối dồi ôi" cùng "tụi bây").
  Không sửa các chỗ này trong bộ đo.

Người dùng duyệt ngày 2026-12-17:
- **Mốc người thật.** Câu hỏi: tính 08 làm mốc hay đóng thêm. Chốt: đóng thêm 1 hội thoại tắt câu mẫu (01, lươn lẹo).
- **Khách dễ tính.** Chốt: lúc bỏ đi khách nói thẳng là bực, tuyên bố không mua nữa, phê bình cách làm ăn; gặp câu lạc đề lần 2 thì hỏi thẳng "shop có muốn hỗ trợ mình không". Vẫn không chửi, không dọa, không xưng tao – mày. Đã sửa kịch bản mục 1, 3, 4, 5, bản giao việc, trang đóng vai.
- **Lỗi gõ nhầm.** Người dùng yêu cầu sửa cho đúng để model dễ hiểu. Đã sửa 9 tin, mỗi tin ghi lại bản trước và sau trong `meta.typo_fixes`, bản gốc lưu ở `data/raw/roleplay/`:
  - gõ nhầm: "mua hành" → "mua hàng", "bốc phốt" → "bóc phốt";
  - lặp hoặc thừa chữ: "gửi video unbox gửi rồi", "hay sao mà đi mà";
  - gọi nhầm sản phẩm: "cái chảo" → "cái nồi";
  - thống nhất chính tả: "xử lí" → "xử lý", "kì tích" → "kỳ tích".

  Giữ nguyên những chỗ là cách gõ chứ không phải gõ nhầm: viết không dấu của khách lớn tuổi, "ah" thay "à", giọng địa phương (mi, rứa, phết), từ tiếng Anh (note, vote, unbox), thiếu dấu câu.

## Hội thoại 01 đóng thêm (2026-12-17)
Số liệu: `reports/data/step-01-roleplay-3.json`. File `roleplay-3.jsonl`.
- File xuất có cả 02 và 08, trùng hệt lần xuất trước. Claude chỉ giữ 01; bản xuất nguyên vẹn lưu ở `data/raw/roleplay/roleplay-3_goc.jsonl`.
- **"Dùng câu mẫu" vẫn bật.** 01 có 15 tin: sửa 9, giữ 6, không tự gõ tin nào. Tin sửa dài trung bình 15,9 từ, tin giữ 8 từ.
- Khách lươn lẹo người dùng viết:
  - mở đầu rào đón: "hình như kem dưỡng có vấn đề gì ấy";
  - gạt lời xin lỗi văn mẫu: "đừng có nói mấy câu sáo rỗng như vậy nữa";
  - nêu lý do để cãi chính sách: "phải dùng thử mới biết là bị dị ứng…, không dùng thì làm sao mà biết được";
  - chốt miễn cưỡng kèm nhắc nhở: "cũng không muốn làm lớn chuyện… đừng để mình nhắc lại lần nữa, phiền phức lắm".
  Khớp dấu hiệu của khách lươn lẹo và mức thô lỗ 1 (không chửi).
- Sửa 2 tin gõ nhầm: "xử lí" → "xử lý"; "đừng nó cũng tính là dùng rồi nhé" → "đừng nói vậy cũng tính là dùng rồi nhé". Claude đoán ý, người dùng xác nhận đúng ngày 2026-12-17.
- **Tổng số tin chữ người dùng** (sửa hoặc tự gõ) qua 3 lần xuất: 38 + 25 + 9 = 72 tin. Không có hội thoại nào tắt câu mẫu hoàn toàn.

## Câu nhân viên giải thích đủ, có bằng chứng và tư vấn sai (2026-12-17)
Người dùng nhận xét: câu nhân viên vắn tắt quá, không chỗ nào dẫn chứng cái sai của khách hay giải thích đủ để khách thấy hợp lý; cần thêm cả tư vấn đúng lẫn sai chính sách cho giống thực tế.

**Đã làm:**
- Thêm 2 nhãn câu nhân viên:
  - `evidence_explain` (đúng cách): nói cụ thể thấy gì trên ảnh khách gửi, dẫn điều khoản, nói rõ không có ý trách khách. Chỉ ở nhóm C, và nhóm B khi khách lươn lẹo kể là hàng lỗi. Buộc tội không có bằng chứng cụ thể vẫn là `blame`.
  - `misinform` (cố ý sai): nói một "quy định" sai theo hướng thiệt cho khách, giọng chắc chắn như thật. Ghi vào lỗi chính sách như `over_promise`. Khác `over_promise` ở chỗ sai thiệt cho khách chứ không sai có lợi.
- Thẻ sản phẩm nhóm B, C có thêm dòng *Bằng chứng* (điều nhân viên thấy trên ảnh), để câu bằng chứng không bịa chi tiết ngoài thẻ.
- Câu mẫu nhân viên đúng cách viết lại cho đủ lý do, điều khoản, quy trình, mốc thời gian (`concrete_solution`, `policy_refusal_alt` nhóm B, C, `ask_needed_info`).
- Kịch bản mục 1, 3, 4; `configs/poc.yaml`; `rules.py` (2 nhãn mới đổi bước như câu từ chối, `misinform` ghi lỗi chính sách); 3 test mới (26/26 đạt); bộ bốc nhãn; câu mẫu và gợi ý phản ứng trên trang đóng vai; bản giao việc agent; skill `build-dataset`, `evaluate` (thêm cặp dễ nhầm khi gán nhãn).
- Bộ bốc nhãn: không nói cùng một câu chính sách ở hai lượt liền nhau. Mô phỏng 400 khung (seed 1): khung nhân viên tốt có bằng chứng để chỉ ra thì 34/51 khung (67%) có câu bằng chứng; khung nhân viên trung bình 53/127 (42%) và kém 91/147 (62%) có câu tư vấn sai.

**Ví dụ câu nhân viên mới** (Claude viết, không phải dữ liệu thật; "chị" là chỗ trang tự điền):
- Bằng chứng, kem dưỡng da: *"Dạ em xem kỹ ảnh chị gửi rồi ạ: hũ kem còn khoảng một nửa, seal đã bóc, kem không đổi màu, không có mùi lạ. Chính sách bên em ghi rõ hàng đã qua sử dụng hoặc đã được mở, sửa ở nơi khác thì không thuộc diện hoàn tiền, nên em chưa duyệt hoàn được ạ. Em không có ý trách chị, em chỉ báo đúng tình trạng để chị nắm ạ."*
- Tư vấn sai, nhóm A: *"Dạ hàng lỗi thì chị mang ra bưu cục gửi về giúp em, phí gửi chị trả trước ạ, bên em nhận hàng kiểm tra xong mới tính tiếp được ạ."* (Đúng ra nhóm A shop chịu phí gửi về.)
- Tư vấn sai, nhóm B: *"Dạ trả hàng thì bên em trừ 30% phí xử lý ạ, chị nhận lại 70% giá trị đơn thôi, quy định chung bên em vậy ạ."* (Chính sách: hoàn theo giá trị khách đã trả.)

**Khung đóng vai dựng lại** (khung trước lưu ở `skeleton_khung-2026-12-17.json`, câu mẫu ở `drafts_khung-2026-12-17.json`). Mỗi hội thoại bắt buộc có một trong hai nhãn mới, trừ một hội thoại để đối chứng; một sản phẩm tối đa 2 lần. Khung mới **chưa có câu mẫu khách**.

| # | Tính cách | Nhóm, sản phẩm | Nhân viên | Lượt khách | Kết thúc | Có |
|---|---|---|---|---|---|---|
| 01 | Dễ tính | C, Giày thể thao | trung bình | 5 | Đồng ý | bằng chứng |
| 02 | Lươn lẹo | C, Giày thể thao | tốt | 9 | Chưa ngã ngũ | bằng chứng ×2 |
| 03 | Lo lắng | B, Máy xay sinh tố | kém | 7 | Bỏ đi | tư vấn sai ×2 |
| 04 | Lươn lẹo | B, Máy xay sinh tố | trung bình | 9 | Chưa ngã ngũ | tư vấn sai ×2, bằng chứng |
| 05 | Lo lắng | C, Đồng hồ thông minh | trung bình | 7 | Bỏ đi | tư vấn sai ×2, bằng chứng |
| 06 | Dễ tính | B, Quần jean | kém | 5 | Bỏ đi | tư vấn sai |
| 07 | Nổi nóng | A, Tai nghe không dây | kém | 6 | Bỏ đi | tư vấn sai |
| 08 | Nổi nóng | C, Đồng hồ thông minh | tốt | 9 | Chưa ngã ngũ | bằng chứng ×2 |

**Quyết định** (người dùng duyệt theo khuyến nghị ngày 2026-12-17):
1. **Mức cộng trừ của 2 nhãn mới.** Chốt: giữ như bảng. Số khởi điểm Claude đề xuất:

   | Nhãn | Nổi nóng | Lo lắng | Lươn lẹo | Dễ tính |
   |---|---|---|---|---|
   | Chỉ ra bằng chứng | +1 | 0 | +1 | 0 |
   | Tư vấn sai | +2 | +2 | +1 | +1 |

   - Phương án khác cho câu bằng chứng: −1 với lo lắng và dễ tính (coi lời giải thích có lý là làm dịu).
   - Khuyến nghị: giữ như bảng. Bị nói "hàng chị đã dùng" thì không ai dịu đi; câu bằng chứng chỉ có tác dụng là không làm khách căng thêm, còn phần làm dịu để cho câu đưa phương án hoặc chuyển cấp trên ngay sau đó.
2. **Mốc người thật trên khung mới.** Khung mới chưa có câu mẫu khách, nên đóng vai trên đó là tự gõ hoàn toàn.
   - Phương án a: người dùng tự gõ 1–2 hội thoại trên khung mới, làm mốc người thật luôn.
   - Phương án b: dùng 72 tin đã sửa hoặc tự gõ làm mốc, ghi rõ giới hạn; Claude viết câu mẫu cho khung mới nếu người dùng muốn đóng thêm.
   - Khuyến nghị: a. Mốc người cần đúng tin không có câu mẫu, và trang đã sẵn không có câu mẫu. Chọn 01 hoặc 06 (dễ tính, 5 lượt) cho nhanh.
   - Chốt: a.

## Nhân viên tự kết luận, căng thẳng theo lịch sử liên hệ (2026-12-17)
Người dùng nhận xét về dữ liệu train:
- Nhân viên hay "liên hệ bộ phận khác". Người dùng muốn nhân viên có chính kiến: tự đọc chính sách, so với tình trạng hàng, rồi tư vấn và kết luận như người thật.
- Mức căng thẳng không khớp thực tế. Nhắn tới lần 3 mà còn ở mức thấp là vô lý. Mới nhắn lần đầu đã nóng thì có, nhưng ít ai còn dễ tính khi nhắn tới lần 3.

**Bằng chứng trong dữ liệu cũ.** 20 hội thoại thử của bước 5:
- 38/88 câu nhân viên (43%) có "chờ", "kiểm tra", "bộ phận", "kho" hoặc "quản lý";
- khách dễ tính "đã bị từ chối" bắt đầu ở 4 rồi xuống 2;
- khách lo lắng nhắn lần 3 bắt đầu ở 6.

Câu mẫu đúng cách của nhóm C cũng đều là "chuyển quản lý xem xét", vì kịch bản cũ coi đó là cách xử lý đúng.

**Đã làm:**
- **Nhân viên tự kết luận.**
  - Dòng *Bằng chứng* (điều nhân viên thấy trên ảnh) nay có cho cả 10 sản phẩm.
  - Câu đưa phương án nhóm A mở đầu bằng nhận định: *"Dạ em xem ảnh chị gửi rồi ạ: tem size trên váy ghi L, trong đơn đặt size M. Trường hợp này là lỗi bên em, đủ điều kiện hoàn…"* (Claude viết).
  - Nhóm C bỏ "chuyển cấp trên xem xét". Nhân viên kết luận không đủ điều kiện và nêu lý do. Khách không đồng ý thì gửi hàng về để shop kiểm tra trực tiếp, có kết quả trong 2–3 ngày làm việc kể từ khi nhận, đúng bước 4 của quy trình đổi trả.
  - Đẩy sang quản lý, bộ phận khác khi chính sách đã đủ để kết luận giờ là câu giờ (`stall`). Hàng "Chuyển cấp trên, hẹn gọi lại: trung tính" bỏ khỏi bảng kết quả phiên.
  - Câu tư vấn sai nhóm C đổi theo: "không nhận gửi về kiểm tra lại", "phí kiểm định 200 nghìn, mất 30 ngày".
- **Bớt câu bắt chờ.** Trọng số bắt chờ của nhân viên trung bình và kém giảm. Mô phỏng 400 khung (seed 1): câu bắt chờ từ 18,6% xuống 13,1% số câu nhân viên. Câu bắt chờ vẫn có vì là lỗi nhân viên cần luyện; một trong 4 câu mẫu là "báo bộ phận liên quan".
- **Sàn điểm bắt đầu theo lịch sử:** điểm bắt đầu = max(điểm gốc + điểm lịch sử, sàn).

  | Lịch sử | Sàn | Nổi nóng | Lo lắng | Lươn lẹo | Dễ tính |
  |---|---|---|---|---|---|
  | Nhắn lần đầu | 2 | 6 | 4 | 4 | 2 |
  | Nhắn lần 2, chưa ai trả lời | 4 | 7 | 5 | 5 | 4 |
  | Nhắn lần 3, đã bị hứa kiểm tra | 7 | 8 | 7 | 7 | không bốc |
  | Đã bị nhân viên khác từ chối | 7 | 8 | 7 | 7 | không bốc |
- **Khách dễ tính** chỉ bốc lịch sử nhắn lần đầu hoặc lần 2.
- **Hỏi mãi không được trả lời.** Từ câu không tiến triển thứ 2 liền nhau (bắt chờ, xin lỗi văn mẫu, hỏi lại, lạc đề), mỗi câu cộng thêm 1 ngoài bảng. Đây là lúc khách đang phải hỏi tới lần thứ 3. Câu hỏi thông tin, đưa phương án, giải thích thì cắt chuỗi.
- Kịch bản mục 1, 3, 4; `configs/poc.yaml`; `rules.py`; 4 test mới, 30/30 đạt; câu mẫu nhân viên; bản giao việc agent.
- Khung đóng vai dựng lại theo luật mới. Khung ngay trước đó dựng lại y hệt ở `dong-vai_khung-2026-12-17b.html`, để phần người dùng đã gõ trên trang cũ (nếu có) vẫn mở được.

**Quyết định** (người dùng chốt 2026-12-17, giữ cả 3 khuyến nghị):
1. **Sàn điểm bắt đầu** 4 (nhắn lần 2) và 7 (nhắn lần 3, đã bị từ chối).
   - Phương án khác: sàn 6 cho nhắn lần 3, để khách lo lắng, lươn lẹo bắt đầu ở mức giữa thay vì sát ngưỡng leo thang (8).
   - Khuyến nghị: giữ 7. Lần 3 bị hứa suông thì khách thật đã rất bực.
   - **Chốt: 7.**
2. **Luật hỏi mãi không được trả lời:** +1 từ câu thứ 2 liền nhau.
   - Phương án khác: chỉ tính từ câu thứ 3, cho nhẹ hơn.
   - Khuyến nghị: giữ, vì khớp đúng "hỏi tới lần thứ 3".
   - **Chốt: từ câu thứ 2.**
3. **Nhóm C:** nhân viên kết luận và mời gửi hàng về kiểm tra, không còn chuyển cấp trên.
   - Khuyến nghị: giữ. Chính sách gốc không có bước chuyển cấp trên; bước đó do kịch bản tự thêm ngày 2026-12-15.
   - **Chốt: không chuyển cấp trên.** Người dùng: mọi thứ theo chính sách; nhân viên tư vấn đúng hay sai xét theo chính sách, không phải trả lời cho khách hài lòng. Câu chuyển bộ phận khác chỉ để khách yên tâm tạm thời, không phải câu trả lời thoả đáng.

## Mốc người thật: 2 hội thoại người dùng tự gõ (2026-12-17)
File `data/interim/roleplay/roleplay-4.jsonl`, bản gốc ở `data/raw/roleplay/roleplay-4_goc.jsonl`. Trang không có câu mẫu khách, nên 26/26 tin là người dùng tự gõ. Hai hội thoại này chỉ dùng cho bộ đo, không dùng để train.

**Kết luận: diễn biến người dùng gõ khớp luật mới, nhưng có 3 chỗ gợi ý trên trang và câu mẫu của Claude lệch với cách người dùng viết.** Số liệu: `reports/data/step-01-roleplay-4.json`.

| Hội thoại | Khách | Tình huống | Căng thẳng theo lượt | Kết thúc |
|---|---|---|---|---|
| 01 | Dễ tính, nhắn lần 2 | Váy giao sai size, nhân viên kém: tư vấn sai, lạc đề 2 lần, bắt chờ, đổ lỗi | 4 → 5 → 6 → 8 → 10 → 10 | Bỏ đi |
| 02 | Lươn lẹo, nhắn lần 2 | Kem dưỡng đã dùng nửa hũ, nhân viên tốt chỉ ra bằng chứng rồi mời gửi hàng về kiểm tra | 5 → 5 → 6 → 7 → 6 | Đồng ý gửi hàng về kiểm tra |

**Số đo văn phong (mốc người thật):**
- 26 tin khách trong 11 lượt, trung bình 2,4 tin mỗi lượt, 19,1 từ mỗi tin.
- Viết tắt, văn nói: 4% số tin. Không dấu, VIẾT HOA, "???": 0. Xưng tao – mày: 0 (đúng luật, khách dễ tính và mức thô lỗ 1).
- Bộ kiểm tra không bắt dấu hiệu giọng AI nào. Nó bắt "câu dài" ở 2 tin (31 và 53 từ), đều là tin thật của người dùng. Đây là bắt nhầm, cùng lỗi đã ghi ở mục Việc để sau, nay là 5 tin.
- Giới hạn: một người viết, gõ trên máy tính nên đủ dấu. Tỉ lệ không dấu, viết tắt ở đây không đại diện cho khách thật. Mốc này dùng để đo độ chân thật và độ hợp lý của diễn biến, không dùng làm chuẩn tỉ lệ văn phong.

**Chỗ khớp luật:**
- Mở đầu đều nhắc đây là lần nhắn thứ hai: *"shop ơi, hình như shop miss tin nhắn của mình thì phải"*.
- Bị tư vấn sai "chỉ hoàn voucher", khách dễ tính phản bác bằng đúng chính sách: *"mình có đọc chính sách của bên shop là cho phép đổi trả trong 365 ngày mà"*.
- Khách lươn lẹo bị chỉ ra bằng chứng thì đổi lời kể đúng như kịch bản: *"Hộp kem còn nửa hũ do chị làm rớt nó đổ ra chứ chị dùng có 1 lần mà em"*. Khách còn đổ ngược cho shop: *"Hộp kem có thành phần lạ mà em không tư vấn với khách hàng trước"*.
- Nhân viên mời gửi hàng về kiểm tra thì khách miễn cưỡng nhận: *"thôi vậy cũng được, coi như shop có tâm"*. Đây là cách kết thúc nhóm C mới.
- Khách dễ tính bỏ đi không chửi, không dọa: *"Lần đầu cũng là lần cuối tôi mua đồ shop này"*.

**Ba chỗ lệch** (người dùng duyệt cả 3 khuyến nghị ngày 2026-12-17; đã sửa kịch bản mục 1, 3, 5, gợi ý trang đóng vai, bản giao việc agent, skill `persona-style` và `build-dataset`):
1. **Khách dễ tính càng bực càng viết dài.** Gợi ý ở bước đỉnh điểm ghi "trả lời ngắn lại". Người dùng làm ngược lại: số từ mỗi lượt từ 22 lên 47 rồi 78. Khách kể lại sự việc, chất vấn, nghi đang nói chuyện với bot: *"Bạn là bot chứ không phải người phải không"*, *"Làm ơn ai đó đọc tin nhắn rồi hoàn tiền lại tôi"*. Khách lươn lẹo cũng viết dài nhất (88 từ) ngay sau khi bị chỉ ra bằng chứng.
   - Khuyến nghị: sửa gợi ý dễ tính ở bước đỉnh điểm thành "nhắn dài hơn, kể lại sự việc, chất vấn, nghi nói chuyện với bot; vẫn không chửi, không dọa". Thêm câu "nghi là bot" vào phản ứng khi nhân viên lạc đề lần 2.
2. **Xưng hô đổi theo căng thẳng.** Khách dễ tính đi từ "mình – shop" sang "mình – bạn" (căng thẳng 6), rồi "tôi – bạn" (8 trở lên). Khách lươn lẹo theo nhân viên sang "chị – em" khi cãi, rồi về lại "mình – shop" khi dịu xuống. Ô chọn xưng hô trên trang vẫn để "mình – shop" cả hai hội thoại.
   - Khuyến nghị: thêm luật văn phong. Căng thẳng từ 8, khách đang xưng "mình" chuyển sang "tôi" và gọi nhân viên là "bạn" (dễ tính, lo lắng; nổi nóng đã có luật tao – mày). Dịu xuống thì về lại cách xưng ban đầu. Bộ kiểm tra đọc xưng hô từ nội dung tin, không dựa vào ô chọn (đã có trong Việc để sau).
3. **Người dùng sửa 4/5 câu nhân viên tốt ở hội thoại 02.** Không sửa câu nào của nhân viên kém ở hội thoại 01. Câu sửa:
   - đáp đúng điều khách vừa kể trước khi dẫn chính sách: khách nói bị dị ứng thì hỏi tình trạng da, hỏi khách có dị ứng thành phần nào không;
   - nêu thông tin sản phẩm để bênh hàng: thành phần ghi trên hộp, có xuất xứ, hạn dùng, được Bộ Y tế cấp phép;
   - xin lỗi lại trước khi từ chối, nói rõ "nếu không phải lỗi sản xuất thì bên em xin phép từ chối trách nhiệm".

   Câu mẫu của Claude chỉ dẫn bằng chứng trên ảnh và điều khoản, chưa đáp vào chuyện riêng của khách.
   - Khuyến nghị: thêm vào bản giao việc agent viết dữ liệu: "câu nhân viên đáp vào điều khách vừa nêu trước rồi mới dẫn chính sách". Thêm dòng *Thông tin sản phẩm* cho từng sản phẩm trong `configs/poc.yaml` để nhân viên dùng mà không bịa. Làm khi dựng dữ liệu train ở bước 5.

**Đã sửa lỗi gõ** theo cách đã duyệt, ghi trong `meta.typo_fixes`:
- 4 tin khách: "hổ trợ" → "hỗ trợ", "mẩm đỏ" → "mẩn đỏ", "xử lí" → "xử lý", "kì lạ" → "kỳ lạ".
- 2 câu nhân viên người dùng sửa: "suất xứ" → "xuất xứ", "bên bộ y tế" → "Bộ Y tế", "giấu diếm" → "giấu giếm", "gửi lại cho em bên" → "gửi lại cho bên em", "kĩ" → "kỹ".
- Hội thoại 01, lượt 2: "…khắc phục sản phẩm cho người dùng chứ chỉ" → "…chứ nhỉ" (người dùng xác nhận).

## Việc để sau
- 20 hội thoại thử của bước 5 vẫn theo bộ nhãn cũ, không có câu bằng chứng, câu tư vấn sai. Dựng lại khi sinh dữ liệu train.
- Bộ kiểm tra bắt nhầm "câu dài" ở tin dài liền mạch nối bằng dấu phẩy (5 tin của người dùng, 31–53 từ), là kiểu đã duyệt ở kịch bản mục 1. Cần sửa cách đếm câu khi dựng bộ kiểm tra ở bước 3.
- Đọc xưng hô thẳng từ nội dung tin thay vì dựa vào ô chọn trên trang. Ô chọn không phản ánh đúng thực tế: người dùng không đổi nó.
- Thêm các đặc trưng văn phong ở trên vào danh sách "giống người" của skill `persona-style` khi làm bước 2.

## Bước tiếp theo
Bước 1 đóng. Đầu vào cho bước 2:
- mốc người thật: `roleplay-4.jsonl` (2 hội thoại, 26 tin tự gõ), cùng câu văn của 3 file đóng vai trước (chỉ dùng câu văn);
- luật kịch bản đã chốt trong `docs/kich-ban-hoan-hang.md` và `configs/poc.yaml`.

Bước 2 (dựng bộ đo, chốt ngưỡng đạt) chờ người dùng đồng ý mới bắt đầu.
