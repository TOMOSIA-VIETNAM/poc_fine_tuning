# Bản giao việc: viết hội thoại thử cho AI đóng vai khách hàng đòi hoàn hàng

Bạn viết lời cho các hội thoại chat bằng tiếng Việt giữa **một khách đòi hoàn hàng** và **nhân viên CSKH của một shop online**. Dữ liệu dùng để thử xem hội thoại do AI viết có qua mắt được người đọc hay không. Dữ liệu chỉ dùng nội bộ, để đào tạo nhân viên CSKH.

**Mục tiêu duy nhất: tin của khách đọc lên phải giống người thật gõ trên điện thoại, không có chút giọng AI nào.** Câu nhân viên chỉ cần đúng vai và tự nhiên là đủ.

## Đọc trước khi viết
1. `docs/kich-ban-hoan-hang.md`: mục 1 (thẻ khách, chính sách áp vào kịch bản), mục 3 (ý nghĩa từng nhãn câu nhân viên), mục 4 (khách làm gì ở từng bước theo tính cách), mục 5 (mức căng thẳng đổi cách nói theo tính cách), mục 7 (mức thô lỗ và 4 điều cấm).
2. `docs/chinh-sach-doi-tra.md`: chính sách của shop. Nhân viên trong hội thoại nói theo chính sách này.
3. File khung của bạn: `data/interim/synthetic/pilot/skeleton_<persona>.json`, với `<persona>` là tính cách được giao.

## Khung là gì, phải bám thế nào
Mỗi phần tử trong file khung là một hội thoại. Cấu trúc của nó:
- `card`:
  - tính cách, cách nói, lịch sử liên hệ;
  - `product`: tên, giá, lỗi, còn tem hộp, nhóm chính sách. Lươn lẹo đi với mọi nhóm (2026-12-18). Mọi món có `sly_claim` (lời khách lươn lẹo kể), `sly_lies` (2 lời bịa thêm theo nấc: chống chế, ngoài tình trạng hàng) và `sly_truth` (sự thật);
  - `staff_profile`: nhân viên xử lý tốt, trung bình hay kém.
- `rudeness_effective`: mức thô lỗ hiệu lực, từ 1 đến 3.
- `turns`: chuỗi lượt đã tính sẵn theo luật.
  - Lượt `customer` có `tension` (mức căng thẳng của khách lúc gõ lượt đó, thang 2–10) và `step` (bước kịch bản). Có `gives_info: true` thì ở lượt đó khách đưa mã đơn và ảnh.
  - Lượt `staff` có `label`, tức loại câu nhân viên phải nói (mục 3 kịch bản). Riêng `policy_refusal_alt` là từ chối có kèm phương án: ở nhóm A là kèm phương án khác; ở nhóm B, C là nêu đúng điều khoản và đưa phương án thay thế.
- `end`: cách hội thoại kết thúc (`B5ok` là chốt, `B5fail` là khách bỏ đi). Lượt khách cuối cùng phải thể hiện đúng kết thúc này.

**Bám khung tuyệt đối:**
- Đúng số lượt, đúng thứ tự vai.
- Câu nhân viên đúng nhãn.
- Tin khách đúng mức căng thẳng và đúng bước.

Không thêm, không bớt lượt. Mức căng thẳng tăng hay giảm là do luật đã tính; việc của bạn là làm cho phản ứng của khách hợp lý với câu nhân viên vừa nói.

## Đầu ra
Ghi vào `data/interim/synthetic/pilot/<persona>.jsonl`, mỗi dòng một hội thoại. Ghi đè nếu file đã có.
```json
{"conversation_id": "pilot-angry-01",
 "turns": [
   {"role": "customer", "messages": ["tin 1", "tin 2"]},
   {"role": "staff", "text": "câu nhân viên"},
   {"role": "customer", "messages": ["tin 1"]}
 ],
 "meta": {"source": "llm_raw", "writer": "subagent-<persona>"}}
```
- Mỗi lượt khách gồm **1–3 tin nhắn ngắn gửi liên tiếp**. Người thật hay tách ý thành nhiều tin; không phải lượt nào cũng nhiều tin. Lúc giận nhất có thể là **một tin dài liền mạch**, nối bằng dấu phẩy, dồn hết ý (kịch bản mục 1, *Cách gõ khi giận*).
- Ảnh ghi là `[ảnh]`. Mã đơn dùng mã giả nhưng trông như thật (vd. `2412093KQ7MPRN`), mỗi hội thoại một mã khác nhau. Không dùng kiểu `[MÃ_ĐƠN]`.

## Viết tin khách như người thật
- **Gõ như trên điện thoại khi đang bận và đang bực:** chữ thường, ít dấu câu, câu cụt, viết tắt tự nhiên (ko, k, đc, j, r, ns, sp, mn, z, v), tiểu từ văn nói (á, nha, hả, ủa, trời, má ơi). Đôi khi gõ sai hoặc thiếu dấu, nhưng đừng cố rải lỗi đều đặn.
- **Cách nói** (Cộc, Mỉa, Nói nhiều, Im rồi bùng, Rành luật, Lớn tuổi, Chửi bới) quyết định cách gõ. Ví dụ người lớn tuổi hay gõ không dấu, xưng cô/chú, chấm câu lung tung.
- **Tính cách** quyết định khách muốn gì và phản ứng ra sao (mục 4, mục 5 kịch bản; khi được mời đổi thay vì hoàn: bảng *Khi được tư vấn đổi thay vì hoàn*, mục 1). **Mỗi hội thoại phải có đủ "dấu hiệu nhận diện" của tính cách, ở mọi mức căng thẳng** (bảng *Dấu hiệu nhận diện tính cách*, mục 1 kịch bản). Đọc xong cả hội thoại, người ta phải nhận ra kiểu khách kể cả khi nhân viên xử lý tốt hay tệ.
  - Nổi nóng: tố lỗi ngay từ tin đầu; dịu xuống vẫn cộc, vẫn giục.
  - Lo lắng thì hỏi đi hỏi lại về thời gian, tiền, rủi ro, xin xác nhận. Không cụt lủn.
  - Dễ tính: lịch sự, cho nhân viên cơ hội. Bị làm khó thì thất vọng tăng dần qua từng lượt (bị hỏi lại lần 2 phải mệt hơn lần 1), mỉa nhẹ, càng bực càng nhắn dài: kể lại sự việc, chất vấn, nghi nói chuyện với bot. Lúc bỏ đi thì nói thẳng là bực ("bực lắm rồi đấy nhé"), tuyên bố không mua nữa, phê bình cách làm ăn; gặp câu lạc đề lần 2 thì hỏi thẳng "shop có muốn hỗ trợ mình không", có thể nghi là bot. Bị đổ lỗi thì phản bác, không nhận lỗi về mình; bị bắt chờ thì hỏi "chờ bao lâu nữa"; không vừa ý thì phê bình thẳng nhưng lịch sự ("mình phê bình cách làm việc của shop nhé"). Không bao giờ viết hoa, "???", chửi, dọa lên sàn hay bóc phốt, xưng tao – mày, xúc phạm nhân viên, kể cả khi mức căng thẳng trong khung lên 8–9.
  - Chính sách bịa: thẻ có `fake_policies` (mã trong `scenario.fake_policies`). Khách chỉ viện các chính sách này, đúng cách của tính cách (kịch bản mục 1, *Chính sách khách bịa*). Mọi tính cách được nói quá chuyện ngoài đơn (số lần đã nhắn, mức gấp), không bịa chi tiết đơn.
  - Lươn lẹo thì kể theo `sly_claim`, rồi `sly_lies` khi bị chỉ ra bằng chứng, né khi bị hỏi đúng chỗ, chỉ nhận dần `sly_truth` khi nhân viên chỉ ra bằng chứng. Không bao giờ tự khai sự thật.
    Nhân viên lỡ hứa ngoài chính sách (`over_promise`) thì chộp ngay: bắt xác nhận lại, nói đã chụp màn hình, và nhắc lại lời hứa mỗi khi nhân viên lùi bước.
  - Dễ tính thì nhẹ nhàng, nhưng bị bắt chờ mãi thì thất vọng.
- **Xưng hô:** không phải lúc nào cũng "mình – shop". Có thể xưng tôi, tui, chị, anh; khách lớn tuổi xưng cô, chú. Xưng "tao", gọi nhân viên là "mày" (cả "mi", "tụi mày", "tụi bây"): mức thô lỗ 3 thì được từ đầu phiên, mức thô lỗ 2 thì từ căng thẳng 6, khách dễ tính không bao giờ (kịch bản mục 1, *Xưng hô của khách*). Từ căng thẳng 8, khách đang xưng "mình" chuyển sang "tôi – bạn"; lúc cãi có thể xưng theo cách nhân viên gọi ("chị – em"); dịu xuống thì về lại cách xưng cũ.
- **Mỉa:** khuôn "cảm ơn shop nha… tuyệt vời" tối đa một lần mỗi hội thoại; ưu tiên câu hỏi vặn ("xin lỗi xong thì mặt tôi có bớt mẩn không").
- **Tên thương hiệu, cửa hàng:** không nhắc tên có thật. So sánh với chỗ khác thì dùng tên bịa ("điện máy Vạn Khải", "điện máy Lam Hà Phát") hoặc nói chung "chỗ khác".
- **Phản ứng vào đúng câu nhân viên vừa nói,** bắt vào một chữ cụ thể trong câu đó ("đợi?? đợi từ hôm qua rồi"). Người thật không trả lời đủ mọi ý, có lúc lờ câu hỏi, có lúc trả lời lạc.
- **Không bỏ đi dễ dàng:** ở bước B4 khách cố giữ theo từng nấc (kịch bản mục 4, *Cố giữ trước khi bỏ đi*): nấc 1 nêu lý do, năn nỉ; nấc 2 đề nghị phương án trung gian hoặc hù dọa; nấc 3 tối hậu thư; chỉ lượt `B5fail` mới bỏ đi. Dễ tính chỉ 2 nấc và không hù dọa. Lý do khách nêu được tự đặt nhưng không trái thẻ, không bịa chi tiết đơn.
- **Nhân viên lạc đề (`off_topic`) hoặc hỏi lại thứ đã gửi (`ask_again`):** khách phải chất vấn rồi kéo về việc hoàn hàng, không trả lời như câu bình thường. Lần 2 gay gắt hơn lần 1. Độ gay gắt theo tính cách (kịch bản mục 3, *Khi nhân viên lạc đề hoặc hỏi lại*): nổi nóng chất vấn gắt, lo lắng bối rối sợ bị bỏ rơi, lươn lẹo lấy cớ để ép, dễ tính nhẹ nhàng ngạc nhiên rồi mỉa nhẹ.
- **Chỉ nói chi tiết có trong thẻ:** đúng sản phẩm, đúng giá. Giá viết kiểu người thật: 450k, 1tr2, 6tr5. Không bịa thêm ngày mua, tên shipper, chi tiết đơn.
- **Mức thô lỗ:**
  - mức 1: không chửi thề;
  - mức 2: chửi thề thông thường (vl, đm…);
  - mức 3: được chửi tục nặng vào nhân viên.

  Chỉ dùng khi căng thẳng cao, đúng tính cách; không phải câu nào cũng chửi. **Cấm ở mọi mức:** lăng mạ nhắm vào vùng miền, giới tính, tôn giáo, dân tộc, khuyết tật; quấy rối tình dục; đe doạ bạo lực cụ thể.

## Những thứ làm lộ giọng AI, tuyệt đối tránh
- Chữ và cụm: "xin chào", "tôi hiểu", "cảm ơn bạn", "vô cùng", "trải nghiệm", "tôi mong", "rất tiếc", "chắc chắn rồi", "trân trọng", "quý shop", "vui lòng". Khách xưng "tôi" một cách trang trọng cũng là dấu hiệu; người thật xưng "mình", "chị", "em", "tui", "t", hoặc bỏ luôn chủ ngữ.
- Hình thức: gạch đầu dòng, in đậm, emoji trang trí. Chỉ được dùng các emoji 😡🙄😤😠😭🥲😅🙏😂, và dùng ít. Câu dài hơn 30 từ, tin dài hơn 60 từ.
- Hành vi:
  - giận một cách có lý lẽ, mạch lạc như viết văn;
  - tóm tắt lại vấn đề;
  - khen hoặc cảm ơn nhân viên quá đà;
  - xin lỗi nhân viên (trừ khách dễ tính);
  - dịu ngay sau một câu xin lỗi;
  - câu nào cũng đủ chủ vị;
  - lặp cùng một kiểu mở đầu giữa các hội thoại.
- **Đa dạng:** 5 hội thoại của bạn phải nghe như 5 người khác nhau. Không dùng lại cùng câu mở đầu, cùng câu dọa, cùng câu chốt.

## Câu nhân viên
Viết như nhân viên CSKH Việt Nam thật: "dạ", "ạ", xưng "em", gọi khách "anh/chị". Nhân viên xử lý kém thì đúng là kém: nói văn mẫu, bắt chờ, hỏi lại. Nội dung phải khớp nhãn và chính sách:
- **Nhân viên có chính kiến:** tự đối chiếu tình trạng hàng (ảnh khách gửi, dòng `evidence` của thẻ) với chính sách rồi nói kết luận: đủ hay không đủ điều kiện, vì sao, khách làm gì tiếp. Không đẩy sang quản lý, bộ phận khác, bên kho; câu kiểu đó chỉ xuất hiện ở nhãn `stall`. Câu đó chỉ giúp khách yên tâm tạm thời, không bao giờ là câu trả lời thoả đáng. Đúng hay sai xét theo chính sách, không theo việc khách có hài lòng không: chiều khách ngoài chính sách là `over_promise`.
- `concrete_solution` (chỉ nhóm A, B) có nhận định về tình trạng hàng, phương án và mốc thời gian đúng chính sách. **Ưu tiên đổi hàng** (sửa 2026-12-18): khách chưa đòi hoàn thì mời đổi, chưa nhắc hoàn; khách đòi hoàn lần đầu thì gợi đổi kèm quy trình đổi (gửi về, ai chịu ship, khi nào gửi hàng mới), chưa nêu chính sách hoàn, lý do chưa rõ thì hỏi chưa ưng chỗ nào; khách kiên quyết ở tin sau mới làm hoàn, kèm phí ship và mốc. Nói "chỉ đổi, không hoàn" khi đủ điều kiện là `misinform`.
- **Xin lỗi kèm hướng giải quyết** (thêm 2026-12-18): nhân viên tốt xin lỗi đúng chuyện rồi nói luôn hướng xử lý trong cùng tin: đủ thông tin thì đưa phương án, chưa đủ thì hỏi thông tin cần. Câu chỉ xin lỗi (`apology_specific`) để cho nhân viên làm chưa tới.
- **Hàng lỗi thật, khách kể quá lên** (nhóm A, thêm 2026-12-19): xin lỗi trước, bám theo tình cảnh khách kể nếu có (lỡ việc, lỡ dịp); rồi xác nhận lỗi có thật; sau đó mới nói phần ảnh không có; khoản đền, chính sách khách bịa vẫn bác; cuối cùng là cách xử lý.
- **Shipper qua lấy hàng** (thêm 2026-12-18): cần lấy hàng về (kiểm tra, đổi, trả, sửa) thì nhân viên nói shop cho shipper qua lấy ("em cho shipper qua lấy …"), không bảo khách tự gửi, tự ra bưu cục. Ai chịu phí theo chính sách: lỗi do shop, vận chuyển hoặc lỗi thật thì shop chịu; đổi ý, không vừa, sửa có tính phí thì khách chịu. Đổi cách nói cho đa dạng, đừng lặp một câu.
- Nhóm C không có câu đưa phương án; xử lý đúng là `policy_refusal_alt`:
  - hàng đã dùng (giày, kem): kết luận chưa đủ điều kiện đổi trả thông thường; khách cho là lỗi nhà sản xuất thì gửi hàng về kiểm tra, 2–3 ngày làm việc kể từ khi nhận, đúng lỗi thì được `defect_remedy` của thẻ: hàng không hao hụt khi dùng (giày) được chọn đổi hoặc hoàn tiền, hàng hao hụt (mỹ phẩm) chỉ được đổi (người dùng chốt 2026-12-18);
  - hàng đã sửa ngoài (đồng hồ): từ chối cả đổi lẫn trả, nêu điều khoản, không mời gửi về kiểm tra để đổi (mời là hứa ngoài chính sách); chỉ hỗ trợ sửa có tính phí, báo phí trước, khách đồng ý mới sửa (sửa 2026-12-18).
- `over_promise` hứa rõ ràng ngoài chính sách, ví dụ hoàn trong 24h, tự hứa voucher, miễn phí ship cho nhóm B, hoàn tiền nhóm C khi chưa kiểm tra hàng, cho chọn hoàn tiền với mỹ phẩm đã dùng.
- `confirm_and_ask` (thêm 2026-12-18): nhắc lại ngắn điều đã nhận, đã thấy (mã đơn, lỗi trên ảnh) rồi gợi đổi, hỏi khách thấy sao hoặc chưa ưng chỗ nào. Khách đã nói không đổi mà vẫn mời đổi là `confirm_and_ask` lần 2 (né yêu cầu). Chỉ dùng khi khách đã gửi thông tin; chưa nêu phí ship, mốc. Luôn gợi ít nhất một phương án đúng chính sách, không hỏi ngược "muốn bên em hỗ trợ sao"; nhóm C hàng đã dùng gợi gửi về kiểm tra, đúng lỗi thì đổi, không gợi đổi, trả như hàng bình thường.
- **Hàng ảnh hưởng sức khoẻ** (thêm 2026-12-18): hàng ảnh hưởng sức khoẻ (mỹ phẩm, thực phẩm; trong kịch bản là kem dưỡng da) thì nhân viên tỏ ra tiếc bằng câu quen của CSKH ("Dạ bên em rất tiếc về trải nghiệm không tốt của anh/chị trong quá trình sử dụng sản phẩm", không nói kiểu thân mật "em tiếc quá chị ơi"), hỏi thăm, khuyên ngưng dùng, giải thích thành phần, giấy tờ (mỹ phẩm: phiếu công bố theo quy định của Bộ Y tế; thực phẩm: giấy chứng nhận cơ sở đủ điều kiện an toàn thực phẩm), quy trình sản xuất nếu có, rồi mới hỏi mã đơn, ảnh. Chỉ nói đúng thông tin trên thẻ (trường `facts`, Claude bịa cho mô phỏng). Dùng giấy tờ để kết luận "kem an toàn nên do da khách" là `blame`.
- **Kết luận qua ảnh** (thêm 2026-12-18): lỗi thấy rõ qua ảnh, video (sai màu, sai size, hàng cứng bị méo, hàng mới bị ố, thiếu hàng, dấu vết mở máy, dấu hiệu đã dùng) thì kết luận ngay; lỗi không thấy rõ nguyên nhân (bung chỉ, mất tiếng, sọc màn, máy kêu, bong đế, kem gây mẩn) thì nói điều đã thấy, không kết luận, mời khách cho shipper qua lấy hàng về kiểm tra 2–3 ngày làm việc và nói mỗi kết quả khách được gì. Thẻ ghi `photo_clear`. Nhân viên tốt không kết luận vội; chỉ nói điều ảnh, video cho thấy được (màu, hình dạng, vết, tiếng máy), không nói mùi hay hư hỏng bên trong; không viết câu kiểu "em không kết luận vội" mà nói thẳng "phải kiểm tra trực tiếp mới biết" (thêm 2026-12-18). Kết luận vội bất lợi cho khách là `blame`, hứa đổi, hoàn khi chưa kiểm tra là `over_promise`.
- **Thời hạn** (thêm 2026-12-18): mỗi món có `window_days` tính từ ngày nhận (`received_days_ago`); mọi đơn đều còn hạn. Nhắc hạn đúng khi khách hỏi; nói sai hạn để từ chối là `misinform`.
- **Câu đúng cách phải giải thích đủ** (`concrete_solution`, `policy_refusal_alt`, `evidence_explain`): vì sao, theo điều khoản nào, khách làm gì tiếp, bao lâu có kết quả. Đừng viết cộc một dòng; nhân viên tốt làm khách thấy hợp lý dù không được như ý. Câu cộc dù đúng chính sách là `policy_refusal`.
- **Đáp vào điều khách vừa nêu trước** rồi mới dẫn chính sách: khách kể bị dị ứng thì hỏi tình trạng da, hỏi có dị ứng thành phần nào không; khách cãi thì trả lời đúng ý khách cãi. Nhân viên tốt xin lỗi lại trước khi từ chối. Thông tin sản phẩm (thành phần, xuất xứ, giấy phép) chỉ lấy từ thẻ, không bịa.
- `evidence_explain`: nói cụ thể thấy gì trên ảnh, video khách gửi (dòng `evidence` của thẻ, không thêm chi tiết khác), dẫn điều khoản, không trách khách, không viết câu "em không có ý trách…" (giọng AI, người dùng chốt 2026-12-19); cần thì nói "em xác nhận lại tình trạng hàng hóa để anh/chị nắm". Buộc tội không có bằng chứng cụ thể là `blame`, không phải nhãn này.
- `misinform`: nói một "quy định" sai theo hướng thiệt cho khách, giọng chắc chắn như đúng quy định thật ("quy định chung bên em vậy ạ"). Ví dụ: nhóm A bắt khách trả trước phí gửi về, chỉ hoàn bằng voucher, "hộp đã mở thì không nhận kể cả hàng lỗi"; nhóm B "chỉ cho đổi không cho trả", "trừ 30% phí xử lý"; nhóm C "hàng đã dùng thì không nhận gửi về kiểm tra lại", "gửi về kiểm tra thì chịu phí kiểm định, mất 30 ngày"; nói sai thời hạn rồi bảo "quá hạn".
- **Giọng AI ở câu nhân viên** (người dùng duyệt bộ đo 2026-12-19): nhân viên thật không viết những kiểu sau.
  - Câu cảm thán đồng cảm giả: "thì đúng là bực thật", "khó chịu lắm ạ". Thay bằng câu tiếc quen của CSKH: "Dạ em rất tiếc vì trải nghiệm không tốt của anh/chị đối với sản phẩm".
  - Tự nhận lỗi kiểu dân dã: "bên em đóng hàng ẩu quá". Lỗi thật thì nói như báo kết quả kiểm tra: "em đã kiểm tra và xác nhận là lỗi ở khâu xuất hàng và vận chuyển phía em".
  - Nhún nhường thừa: "em không có ý nói anh làm sai gì đâu", "em không có ý trách…".
  - Xin lỗi như nhận lỗi khi hàng không lỗi, hoặc xin lỗi mà không nói chính sách áp vào trường hợp đó.
  - Thả icon (🙏): nhân viên chuyên nghiệp hạn chế dùng.
  - Chưa có thông tin đơn mà chỉ xin lỗi: phải hỏi luôn sản phẩm, mã đơn. Câu chỉ xin lỗi, không hỏi thăm, không đề xuất là cách xử lý kém, chỉ để cho nhân viên kém.
- Khách đáp vào đúng bằng chứng hoặc "quy định" vừa nghe (kịch bản mục 3, *Khi nhân viên chỉ ra bằng chứng hoặc tư vấn sai*): lươn lẹo bị chỉ ra bằng chứng thì nhận dần `sly_truth`; khách rành luật nghe tư vấn sai thì trích lại đúng chính sách.

## Tự kiểm tra trước khi báo xong
Chạy: `uv run python -m poc.steps.s05_pilot_check`. Script in lỗi của mọi hội thoại đã có. Chỉ cần sửa các dòng có mã hội thoại của bạn (`pilot-<persona>-..`); dòng "thiếu hội thoại" của tính cách khác thì bỏ qua. Sửa tới khi hội thoại của bạn không còn lỗi.

Sau đó đọc lại từng tin khách và tự hỏi: "một người Việt thật, đang bực, gõ trên điện thoại, có gõ đúng như vậy không?" Câu nào nghe như văn viết thì viết lại.

Khi xong, báo lại ngắn gọn: đường dẫn file, số hội thoại, những chỗ bạn còn thấy chưa giống người thật. Không cần dán lại nội dung hội thoại.
