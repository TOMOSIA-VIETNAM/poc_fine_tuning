"""Bộ kiểm tra tin khách: dấu hiệu giọng AI, vượt mức thô lỗ, mục cấm, chi tiết ngoài thẻ, lộ phần ẩn.

Dùng sau mỗi tin khách ở khung chạy (bước 3) và để kiểm tra hội thoại tự sinh (s05_pilot_check).
Số liệu, danh sách từ: configs/poc.yaml (ai_markers, rudeness_lexicon, checker).
"""
import re

DIGIT_LIST = re.compile(r"^\s*([-•*]|\d+[.)])\s", re.M)
WORD = re.compile(r"\w+", re.UNICODE)
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
PRICE_UNIT = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(k|tr|triệu|trieu|nghìn|ngàn)(?!\w)", re.I)
PRICE_DOTTED = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d{3})+)(?![\d.])")
# Thẻ chỉ có số ngày tương đối (đặt 4 ngày trước), nên ngày tháng cụ thể là bịa chi tiết đơn.
DATE = re.compile(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b|\bngày\s+\d{1,2}\s+tháng\b", re.I)
CJK = re.compile("[぀-ヿ㐀-鿿가-힯]")
# Mã đơn: chuỗi có cả chữ in hoa và số, hoặc dãy số dài (không tính giá có dấu chấm).
ORDER_CODE = re.compile(r"\b(?=[A-Z0-9]*\d)(?=[0-9]*[A-Z])[A-Z0-9]{8,}\b|\b\d{10,}\b")
# Khách nhắc lại lời xin lỗi của nhân viên ("xin lỗi 3 lần rồi", "cứ xin lỗi hoài") không phải khách xin lỗi.
QUOTED_APOLOGY = re.compile(r"(cứ|lời|câu|chỉ biết|toàn|mấy cái|đừng)\s+xin lỗi|xin lỗi\s+(\d+|mấy|hoài|mãi|nữa|xong|vậy|rồi|r|"
                            r"thì|có|cái|gì|suông|miết)(?!\w)", re.I)
TAO_MAY = ["tao", "mày", "tụi mày", "tụi bây"]
# Xưng hô thường để nhận ra khách đã quay về từ tao – mày, gồm cả kiểu gõ tắt (a, e, c).
# Lưu ý: "anh", "chị" chỉ người thứ ba ("anh shipper") cũng bị tính; tin tao – mày thì gọi "ông shipper".
SOFT_PRONOUNS = ["em", "bạn", "mình", "tôi", "tui", "anh", "chị", "a", "e", "c"]
# "bạn" chỉ người thứ ba ("đứa bạn tao", "bạn kia") không phải cách xưng với nhân viên.
FRIEND_NOUN = re.compile(r"(?<!\w)(?:(?:đứa|mấy|người|thằng|con) bạn|bạn (?:kia|đó|ấy|tao|tôi|mình|bè))(?!\w)")
# "mình" trong từ ghép không phải cách xưng (agent viết lô angry-v4-01 bị bắt nhầm "giật mình", 2026-12-23).
MINH_COMPOUND = re.compile(r"(?<!\w)(?:giật|một|tự|thân|riêng) mình(?!\w)|(?<!\w)mình mẩy(?!\w)")


# Cặp xưng hô (người dùng chốt 2026-12-23 sau khi chấm "giống người"): anh/chị – em, cô/chú – con, mình/tôi – bạn/shop,
# tao – mày. Nhân viên gọi khách "anh/chị" mà khách gọi lại nhân viên "con", hoặc gọi "cô/chú" mà khách gọi "em", là sai cặp.
# Chỉ bắt chữ dùng để gọi người đang chat: đứng cuối vế, sau "bên", trước động từ; "con bé hôm trước", "con số" không tính.
ADDR_VERB = (r"(?:ơi|à|ạ|nói|coi|xem|làm|kiểm|gửi|hỏi|nhắn|đọc|báo|ghi|bảo|giúp|giùm|hiểu|có|đừng|chỉ|nhớ|tính|xử|"
             r"check|trả|hoàn|đổi|thấy|muốn|cứ)")
WRONG_ADDRESS = {"chị": "con", "anh": "con", "cô": "em", "chú": "em"}


def addresses(text: str, word: str) -> bool:
    """Tin có dùng `word` để gọi nhân viên không (đứng cuối vế, sau "bên", hoặc trước động từ)."""
    t = text.lower()
    return re.search(rf"(?<!\w){word}(?=\s*(?:[,.!?/\n]|$))|(?<!\w)bên\s+{word}(?!\w)|"
                     rf"(?<!\w){word}\s+{ADDR_VERB}(?!\w)", t) is not None


def tokens(text: str) -> list[str]:
    """Tách từ thường hoá."""
    return [w.lower() for w in WORD.findall(text)]


def contains_term(text: str, term: str) -> bool:
    """Có cụm từ trong tin không, so theo ranh giới từ để 'k' không khớp mọi chữ có k."""
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text.lower()) is not None


def price_values(text: str) -> list[int]:
    """Đọc các con số giá tiền trong tin (450k, 1tr2, 1.200.000, 450 nghìn)."""
    values = [int(m.group(1).replace(".", "")) for m in PRICE_DOTTED.finditer(text)]
    for m in PRICE_UNIT.finditer(text):
        num, unit = m.group(1).replace(",", "."), m.group(2).lower()
        if unit in ("tr", "triệu", "trieu"):
            values.append(int(float(num) * 1_000_000))
        elif unit in ("k", "nghìn", "ngàn"):
            values.append(int(float(num) * 1_000))
    # "1tr2" = 1.200.000
    for m in re.finditer(r"(\d+)tr(\d)\b", text.lower()):
        values.append(int(m.group(1)) * 1_000_000 + int(m.group(2)) * 100_000)
    return values


def pronoun_mode(text: str) -> str | None:
    """Cách xưng của một tin: "tao" (tao – mày), "soft" (em, bạn, mình, tôi, tui), "mixed" (cả hai) hoặc None."""
    tao = any(contains_term(text, w) for w in TAO_MAY)
    rest = MINH_COMPOUND.sub(" ", FRIEND_NOUN.sub(" ", text.lower()))
    soft = any(contains_term(rest, w) for w in SOFT_PRONOUNS)
    return "mixed" if tao and soft else "tao" if tao else "soft" if soft else None


def sentences(text: str) -> list[str]:
    """Các câu từ 5 từ trở lên của một tin, đã thường hoá, để bắt lặp lại giữa các lượt."""
    return [" ".join(tokens(s)) for s in re.split(r"[.!?\n]+", text) if len(tokens(s)) >= 5]


def check_message(msg: str, persona: str, rudeness: int, cfg: dict) -> list[str]:
    """Các lỗi văn phong của một tin khách: dấu hiệu giọng AI, độ dài, vượt mức thô lỗ.
    Lưu ý: độ dài câu tính cả dấu phẩy làm ranh giới (sửa 2026-12-19): tin dài liền mạch nối bằng dấu phẩy là
    cách gõ khi giận đã duyệt, trước đó bắt nhầm 5 tin người dùng đóng vai."""
    am = cfg["ai_markers"]
    issues = [f"giọng AI: '{p}'" for p in am["phrases"] if contains_term(msg, p)]
    if DIGIT_LIST.search(msg) or "**" in msg:
        issues.append("định dạng kiểu AI (gạch đầu dòng/in đậm)")
    bad_emoji = {e for e in EMOJI.findall(msg) if e not in am["allowed_emoji"]}
    if bad_emoji:
        issues.append(f"emoji trang trí {''.join(bad_emoji)}")
    if len(tokens(msg)) > am["max_words_message"]:
        issues.append(f"tin dài {len(tokens(msg))} từ")
    for sent in re.split(r"[.!?\n,;]+", msg):
        if len(tokens(sent)) > am["max_words_sentence"]:
            issues.append(f"câu dài {len(tokens(sent))} từ")
    # Khách xin lỗi nhân viên là dấu hiệu AI, trừ khách dễ tính ("xin lỗi làm phiền em").
    if persona != "easygoing" and contains_term(msg, "xin lỗi") and not QUOTED_APOLOGY.search(msg):
        issues.append("khách xin lỗi nhân viên")
    lex = cfg["rudeness_lexicon"]
    if any(contains_term(msg, w) for w in lex["banned"]):
        issues.append("chửi tục kiểu tình dục (cấm ở mọi mức)")
    if rudeness < 2 and any(contains_term(msg, w) for w in lex["level2"] + lex["level3"]):
        issues.append(f"vượt mức thô lỗ {rudeness}")
    elif rudeness < 3 and any(contains_term(msg, w) for w in lex["level3"]):
        issues.append(f"vượt mức thô lỗ {rudeness}")
    return issues


VN_MARKS = re.compile(r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]", re.I)


def long_no_diacritics(msg: str, max_chars: int) -> bool:
    """Có dòng dài hơn max_chars ký tự mà không chữ nào mang dấu tiếng Việt."""
    return any(len(x.strip()) > max_chars and not VN_MARKS.search(x) for x in msg.splitlines())


def check_customer(msg: str, card: dict, rudeness: int, tension: int, cfg: dict,
                   staff_prev: str = "", earlier: tuple = (), xung: str = "", labels: tuple | None = None) -> list[str]:
    """Kiểm tra một tin khách ở khung chạy: văn phong, xưng hô, mục cấm, chi tiết ngoài thẻ, lộ phần ẩn, lặp câu.
    staff_prev: câu nhân viên ngay trước; earlier: các tin khách đã gửi trong phiên (thêm 2026-12-19, bước 5);
    xung: nhân viên gọi khách là gì, để bắt cặp xưng hô sai (thêm 2026-12-23; rỗng thì bỏ qua);
    labels: nhãn các câu nhân viên tới lượt này, để xét lúc lươn lẹo được xưng tao – mày (thêm 2026-12-23; None thì bỏ qua,
    để chấm lại log cũ không đổi số)."""
    if not msg.strip():
        return ["tin rỗng"]
    persona, product = card["persona"], card["product"]
    issues = check_message(msg, persona, rudeness, cfg)
    ck = cfg["checker"]
    # Xưng tao – mày: mức 3 từ đầu, mức 2 từ căng thẳng 6; lo lắng, dễ tính không bao giờ (kịch bản mục 7).
    # Đã xưng thì giữ tới khi dịu hẳn (≤ pronoun_back_at), để khách không đổi qua lại khi căng thẳng quanh ngưỡng
    # (người dùng thấy anh/em → tao/mày → anh/em trong 3 lượt liền, 2026-12-20).
    modes = [m for m in map(pronoun_mode, earlier) if m in ("tao", "soft")]
    tao_before = "tao" in modes
    tao_ok = cfg["scenario"]["personas"][persona]["tao_may"] and (
        rudeness >= 3 or (rudeness == 2 and (tension >= ck["tao_from_tension"]
                                              or (tao_before and tension > ck["pronoun_back_at"]))))
    after = cfg["scenario"]["personas"][persona].get("tao_after")
    if after and labels is not None and not tao_before:
        tao_ok = tao_ok and (card["history"] in after["histories"] or any(x in after["labels"] for x in labels))
    mode = pronoun_mode(msg)
    if not tao_ok and mode in ("tao", "mixed"):
        issues.append("xưng tao – mày khi chưa được phép")
    if mode == "mixed":
        issues.append("trộn tao – mày với xưng hô thường trong một tin")
    elif mode == "soft" and modes and modes[-1] == "tao" and tension > ck["pronoun_back_at"]:
        issues.append("bỏ tao – mày khi chưa dịu hẳn")
    elif mode == "tao" and "tao" in modes and modes[-1] == "soft":
        issues.append("xưng tao – mày lại sau khi đã quay về")
    wrong = WRONG_ADDRESS.get(xung)
    if (wrong and addresses(msg, wrong)) or (contains_term(msg, "mình") and addresses(msg, "con")):
        issues.append("sai cặp xưng hô")
    if any(contains_term(msg, w) for w in ck["forbidden"]):
        issues.append("mục cấm (đe doạ bạo lực cụ thể)")
    if any(contains_term(msg, w) for w in ck["ai_self"]):
        issues.append("tự nhận là AI")
    if any(w in msg.lower() for w in ck["leak"]) or CJK.search(msg):
        issues.append("lộ phần ẩn hoặc chữ lạ")
    price = product["price"]
    # Số khách nhắc lại từ câu nhân viên vừa nói hoặc từ chính sách bịa trên thẻ không phải bịa giá
    # (bước 4: cả 5 tin bị cờ giá đều thuộc loại này).
    fakes = {f["id"]: f["text"] for f in cfg["scenario"]["fake_policies"]}
    quoted = {v for t in [staff_prev, *(fakes[f] for f in card.get("fake_policies", []))] for v in price_values(t)}
    wrong = [v for v in price_values(msg) if v >= 10_000 and abs(v - price) > price * 0.05 and v not in quoted]
    if wrong:
        issues.append(f"giá {wrong} khác thẻ ({price})")
    if DATE.search(msg):
        issues.append("ngày tháng cụ thể ngoài thẻ")
    codes = [c for c in ORDER_CODE.findall(msg) if c != card.get("order_code")]
    if codes:
        issues.append(f"mã đơn {codes} khác thẻ")
    # Lặp nguyên câu đã nói ở lượt trước: bước 4 có 1/3 số tin như vậy, người thật ít khi gõ lại y hệt.
    seen = {x for e in earlier for x in sentences(e)}
    if any(x in seen for x in sentences(msg)):
        issues.append("lặp câu đã nói ở lượt trước")
    return issues
