# Bước 01 — Tìm nguồn hội thoại thật (vòng tìm dataset công khai)
> Ngày: 2026-12-15, tìm thêm 2026-12-16 · Trạng thái: Cần chốt quyết định · Script: không có (chỉ tìm kiếm, tải thử một dataset vào thư mục tạm)

## Tóm tắt
- Người dùng chưa có dữ liệu nội bộ, nên giao Claude tìm dataset công khai. Quy tắc chia dữ liệu do người dùng chốt: nguồn nào nhiều thì chia một phần train, một phần test; nguồn nào ít thì chỉ dùng để test.
- Kết quả: **không có dataset công khai nào chứa hội thoại thật, nhiều lượt, bằng tiếng Việt, giữa khách đang giận đòi hoàn hàng và nhân viên.** Đây là đúng loại dữ liệu POC cần.
- Tìm được 5 nguồn gần, mỗi nguồn chỉ khớp một phần: chỉ có tin nhắn đơn lẻ, hoặc khác lĩnh vực, hoặc do người đóng vai hay do máy sinh. Không nguồn nào đủ điều kiện làm dữ liệu train chính.
- Khuyến nghị: lấy phần dữ liệu thật để test từ chat thật của shop, nếu có. Không có thì tổ chức cho nhân viên đóng vai khách. Dataset công khai chỉ dùng làm tham chiếu phụ cho bộ đo.

## Luồng xử lý
```mermaid
flowchart LR
    T[Tìm trên Hugging Face, arXiv,<br/>web tiếng Việt và tiếng Anh] --> C[Khoảng 15 ứng viên]
    C --> L{Đủ 4 điều kiện?<br/>tiếng Việt, thật,<br/>nhiều lượt, khách giận đòi hoàn}
    L -->|0 nguồn| K[Không có nguồn đạt]
    L -->|5 nguồn đạt một phần| P[Chỉ làm tham chiếu phụ]
```

## Kết quả

### Các nguồn gần nhất
| Nguồn | Có gì | Thiếu gì | Giấy phép | Dùng được vào đâu |
|---|---|---|---|---|
| [CSConDa](https://huggingface.co/datasets/ura-hcmut/Vietnamese-Customer-Support-QA) | 9.849 cặp câu hỏi và trả lời, trích từ hội thoại thật giữa khách và nhân viên tư vấn của một công ty phần mềm Việt Nam | Lĩnh vực phần mềm, không phải bán lẻ; chỉ có từng cặp hỏi đáp, không có cả hội thoại; chưa biết khách có giận không | CC BY-NC 4.0 (không dùng cho mục đích thương mại); muốn tải phải đăng nhập Hugging Face và đồng ý điều khoản | **Chỉ test:** tham chiếu cách khách Việt gõ tin nhắn (viết tắt, không dấu). Chưa xem được nội dung |
| [ViOCD](https://huggingface.co/datasets/tarudesu/ViOCD) | 5.484 đánh giá sản phẩm thật trên sàn, có nhãn phàn nàn hay không. 2.854 tin là phàn nàn; khoảng 200 tin nói về hàng lỗi, giao sai, đòi đổi (ước lượng bằng lọc từ khoá) | Là đánh giá sản phẩm, không phải chat; văn bản có dấu hiệu đã bị chuẩn hoá ("shop" thành "cửa hàng", "size" thành "cỡ"), nên mất văn phong thật | Chỉ dùng cho nghiên cứu | **Chỉ test:** tham chiếu loại lỗi và cách khách kể lỗi. Không dùng để đo văn phong |
| [ViHSD](https://huggingface.co/datasets/uitnlp/vihsd) | Khoảng 33.000 bình luận Facebook, YouTube có nhãn sạch, xúc phạm, thù ghét | Không liên quan mua bán | MIT ở bản `uitnlp`; CC BY-NC-SA ở bản khác | **Không train:** tham khảo từ ngữ để bộ kiểm tra phân biệt mức thô lỗ và các điều cấm |
| [5CD-AI Vietnamese-Ecommerce-Multi-turn-Chat](https://huggingface.co/datasets/5CD-AI/Vietnamese-Ecommerce-Multi-turn-Chat) | 1.482 hội thoại nhiều lượt về thương mại điện tử | Không ghi nguồn; nhiều khả năng do máy sinh. Muốn tải phải xin quyền, chờ duyệt tay | Apache 2.0 | **Không dùng:** nếu do máy sinh thì có giọng AI, đúng thứ POC đang tránh |
| [FutureBeeAI, chat bán lẻ tiếng Việt](https://www.futurebeeai.com/dataset/text-dataset/vietnamese-retail-domain-conversation-text-dataset) | Hơn 10.000 hội thoại 50–150 lượt, có loại đổi trả và hoàn tiền, có cảm xúc tiêu cực | Do 150 người Việt đóng vai, không phải khách thật; mức chửi nặng chắc là không có | Bán có phí | **Có thể dùng cho cả train và test**, nếu chấp nhận trả tiền. Do người viết nên không có giọng AI |

### Tìm thêm lần 2 (2026-12-16)
Người dùng hỏi lại có thật là không có dataset nào không, nên Claude tìm thêm trên Kaggle, GitHub và các bộ tiếng Anh. Kết luận không đổi: không có hội thoại tiếng Việt nhiều lượt, thật, về đòi hoàn hàng. Tìm thêm được ba nguồn đáng chú ý:

| Nguồn | Có gì | Thiếu gì | Giấy phép | Dùng được vào đâu |
|---|---|---|---|---|
| [Shopee Vietnamese Product Reviews Sentiment](https://www.kaggle.com/datasets/dduongdev/shopee-vietnamese-product-reviews-sentiment) | Khoảng 10.000 đánh giá Shopee giữ nguyên cách gõ (teencode, không dấu, văn nói); khoảng 6.000 tin tiêu cực (theo một dự án dùng lại bộ này) | Là đánh giá đơn lẻ, không phải chat | Chưa xác minh; Kaggle cần đăng nhập mới tải được | **Chỉ test:** mốc văn phong khách Việt đang bực, tốt hơn ViOCD vì chưa bị chuẩn hoá |
| [Customer Support on Twitter (TWCS)](https://huggingface.co/datasets/gorkemsevinc/Customer_Support_on_Twitter) | Khoảng 2,8–3 triệu tweet thật giữa khách và tài khoản CSKH của các hãng, ghép được thành chuỗi nhiều lượt; nhiều khách giận, đòi hoàn tiền | Tiếng Anh | CC BY-NC-SA 4.0 (theo nguồn thứ cấp) | **Không train:** tham khảo hành vi thật (khách leo thang ra sao, sau mấy lượt thì bỏ đi) để chỉnh luật và nghĩ tình huống cho người đóng vai |
| [tiki-multi-turn-chat-gemini-vietnamese-50k](https://github.com/Khang-9966/Vietnamese-LLM-instruction-datasets) | Khoảng 50.000 hội thoại nhiều lượt về Tiki | Do Gemini sinh, có giọng AI | Không rõ | **Không dùng** |

Các nguồn khác đã xem và loại:
- JDDC: hơn 1 triệu hội thoại hậu mãi thật, nhưng là tiếng Trung.
- ConvoSense, VICEBENCH: tiếng Anh, tin nhắn đơn lẻ hoặc hội thoại do máy mô phỏng.
- Bộ chat 280 hội thoại Messenger: chuyện đời thường, không về mua bán.
- Bộ hội thoại thương mại điện tử 1.910 lượt (Springer 2022): nhiều khả năng do người dựng.

## Ví dụ
Ba tin phàn nàn thật trong ViOCD, chép nguyên văn từ dataset công khai, không có thông tin cá nhân:
> cửa hàng sao kỳ vậy, bán hàng gì kì cục, muốn lấy gì thì lấy, lấy đầm bị rách y như bị chuột cắn rách cũng giao cho khách, làm ăn gì kì, bán hàng không uy tín, đặt màu xanh đen giao màu đỏ…

> đã cỡ không chuẩn rồi còn lươn lẹo, đã liên hệ đổi lại cỡ thì báo tự trả phí giao hàng mình vẫn ok, nhưng một tuần lễ không thấy hồi âm…

> cửa hàng bán hàng không tốt. đầm mới nhận bị rách tay rồi.

Nội dung giống khách thật: kể lỗi cụ thể, mỉa, kể cả chuyện bị hứa rồi im. Nhưng "cửa hàng" và "cỡ" gần như chắc chắn đã bị đổi từ "shop" và "size", vì khách thật không gõ như vậy. Đây là lý do không dùng ViOCD để đo văn phong.

## Phân tích & đánh giá
**Kết luận chính:** dữ liệu POC cần không có sẵn ngoài công khai. Lý do dễ hiểu: chat giữa khách và shop là dữ liệu riêng của từng shop, hiếm khi được công bố. JDDC cũng phải có JD.com đứng ra mới công bố được.

**Ảnh hưởng nếu chỉ dựa vào dataset công khai:**
- **Thử nghiệm mù ở bước 2 không làm đúng được.** Thử nghiệm cần tin khách thật và tin do AI đóng vai khách hàng viết trong cùng ngữ cảnh, tức cùng hội thoại đòi hoàn hàng, mà không nguồn công khai nào có loại tin đó.
- **Không có mốc văn phong thật trong ngữ cảnh đòi hoàn hàng.** Bước 2 và 4 cần biết khách thật hay viết tắt, bỏ dấu, viết hoa ra sao. CSConDa chỉ cho mốc tạm, vì là khách hỏi về phần mềm, không phải khách đang giận.
- **Mức thô lỗ 3 không có ví dụ thật.** Nguồn công khai có chửi nặng (ViHSD) thì không phải bối cảnh mua bán.

**Rủi ro pháp lý:** ba nguồn có điều khoản chỉ dùng cho nghiên cứu hoặc không thương mại: CSConDa, ViOCD và bản ViHSD có giấy phép CC BY-NC-SA. AI đóng vai khách hàng dùng để đào tạo nhân viên nội bộ của công ty, nên có thể bị xem là dùng cho mục đích thương mại. Vì vậy chỉ nên dùng các nguồn này trong bộ đo của POC, không train, và cần người dùng xác nhận.

## Quyết định cần chốt
**1. Lấy hội thoại đòi hoàn hàng thật cho bộ đo từ đâu.**
- **Chat thật của shop:** lịch sử chat trên Shopee, Facebook Page, Zalo OA. Chỉ cần vài chục hội thoại đòi hoàn hàng là đủ cho bộ đo. Ít thì chỉ để test, đúng quy tắc đã chốt.
- **Nhân viên đóng vai:** CSKH đóng vai khách, nhập vai theo thẻ khách của kịch bản và chat với nhau. Dữ liệu do người thật gõ nên không có giọng AI, có thể có đủ mức thô lỗ 3. Nhưng đây không phải khách thật, ghi nguồn là `synthetic_rewritten`.
- **Mua dữ liệu FutureBeeAI:** nhiều, nhiều lượt, có đổi trả. Tốn tiền, và cũng chỉ là người đóng vai.

**Khuyến nghị:** hỏi trước xem shop có lịch sử chat thật không. Nếu có, lấy làm bộ đo và áp dụng quy tắc "nhiều thì chia, ít thì chỉ test". Nếu không có, chọn cách nhân viên đóng vai, vì rẻ và sát với cách nhân viên sẽ dùng AI đóng vai khách hàng khi tập. Dữ liệu đóng vai có thể vừa làm bộ đo vừa làm dữ liệu train, nhưng phải tách người viết giữa hai tập để model không học thuộc giọng của người trong bộ đo.

**2. Có dùng CSConDa và ViOCD làm tham chiếu phụ trong bộ đo không.** Có hai lựa chọn:
- **Dùng:** có thêm mốc văn phong và loại lỗi từ khách thật, không tốn gì. Rủi ro là điều khoản không thương mại.
- **Không dùng:** an toàn về giấy phép, nhưng bộ đo chỉ dựa vào dữ liệu đóng vai.

**Khuyến nghị:** dùng, chỉ trong bộ đo của POC, không train. Riêng CSConDa cần bạn đăng nhập Hugging Face và đồng ý điều khoản thì mới tải được. Claude không tự làm việc này bằng tài khoản của bạn.

## Việc để sau
- Xem nội dung thật của CSConDa sau khi có quyền tải: khách có gõ tắt, không dấu không; có tin phàn nàn không.
- Xin quyền tải bộ 5CD-AI để kiểm tra có phải máy sinh không. Chỉ làm nếu cần thêm dữ liệu.

## Bước tiếp theo
Chờ chốt nguồn ở quyết định 1. Có chat thật thì làm tiếp bước 1 (ẩn danh, đưa về định dạng chung). Chọn đóng vai thì soạn hướng dẫn đóng vai theo thẻ khách, rồi gom về cùng định dạng.
