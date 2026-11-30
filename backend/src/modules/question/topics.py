"""방문 전 질문 주제 — 코드 키워드 규칙 (11/30 B·C 묶음, 사용자 결정: LLM 안 씀 · 무료 · 항상 같은 결과).

- 대시보드 "자주 묻는 방문 전 질문"이 집계할 때 분류 (저장하지 않음 → 규칙을 고치면 지난 글에도 바로 적용)
- 원문(환자 언어)과 한국어 번역(`text_translated`, 번역 동의가 있을 때만)을 둘 다 봄 → 번역 없는 영어·중국어·베트남어·일본어 원문,
  한국어 상담(ko) 원문도 분류. 한 글이 여러 주제면 모두, 하나도 안 걸리면 other
- 로마자 단어(영어·베트남어)는 단어 경계로만 찾고 복수형(-s·-es)도 받음 (예: late가 translate 안에서 걸리지 않게, prices = price).
  한글·한자·가나는 글자 그대로. 잘못 잡던 말은 따로 거름 (얼마나 걸려요 = 시간, đánh giá = 평가 — 최종 검토 11/30)
"""

import re

TOPICS = ("interpreter", "payment", "location", "parking", "cost", "schedule", "preparation", "other")

# 주제 → (로마자 단어·구, 한글·한자·가나 조각, 정규식 조각(앞뒤 문맥으로 거르는 말))
_WORDS: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "interpreter": (
        ("interpreter", "interpretation", "translate", "translator", "translation", "english", "speak", "phiên dịch",
         "thông dịch", "tiếng anh", "tiếng việt"),
        ("통역", "영어", "중국어", "일본어", "베트남어", "언어", "通訳", "英語", "中国語", "日本語", "翻译", "翻譯", "口译", "口譯",
         "中文", "英语", "英文", "日语", "日語"),
        (),
    ),
    "payment": (
        ("pay", "payment", "card", "cash", "wechat", "alipay", "credit", "thanh toán", "thẻ", "tiền mặt"),
        ("결제", "카드", "현금", "위챗", "알리페이", "계좌", "支付", "付款", "刷卡", "现金", "現金", "微信", "信用卡",
         "支払", "カード"),
        (),
    ),
    "location": (
        ("where", "location", "address", "subway", "metro", "station", "directions", "how to get", "ở đâu", "địa chỉ",
         "ga tàu", "tàu điện", "đường đi"),
        ("위치", "어디", "오시는 길", "지하철", "주소", "찾아가", "地铁", "地鐵", "地址", "怎么走", "怎麼走", "在哪", "位置",
         "場所", "住所", "駅", "行き方", "どこ", "アクセス"),
        (),
    ),
    "parking": (
        ("parking", "car park", "đậu xe", "đỗ xe", "bãi xe"),
        ("주차", "停车", "停車", "駐車"),
        (),
    ),
    "cost": (
        ("how much", "cost", "price", "fee", "bao nhiêu", "chi phí"),
        ("비용", "가격", "금액", "견적", "多少钱", "多少錢", "价格", "價格", "费用", "費用", "料金", "値段", "価格", "いくら"),
        (r"얼마(?!나\s*걸)",  # 얼마예요·얼마인가요 (얼마나 걸려요 = 시간은 뺌)
         r"(?<!đánh )\bgiá\b"),  # giá = 가격 (đánh giá = 평가는 뺌)
    ),
    "schedule": (
        ("reschedule", "change", "appointment", "late", "delay", "cancel", "earlier", "another day", "đổi lịch",
         "đổi giờ", "trễ", "muộn", "hủy"),
        ("바꿀", "변경", "늦", "취소", "일정", "연기", "改时间", "改時間", "改期", "迟到", "遲到", "取消", "変更", "遅れ",
         "遅刻", "キャンセル"),
        (),
    ),
    "preparation": (
        ("prepare", "preparation", "makeup", "fasting", "eat before", "contact lens", "bring", "chuẩn bị", "trang điểm",
         "nhịn ăn", "lưu ý"),
        ("세안", "화장", "금식", "공복", "준비", "주의", "먹어도", "렌즈", "准备", "準備", "注意", "化妆", "化妝", "卸妆", "卸妝",
         "空腹", "禁食", "洗脸", "食事", "化粧", "持ち物", "コンタクト"),
        (),
    ),
}


def _pattern(latin: tuple[str, ...], cjk: tuple[str, ...], extra: tuple[str, ...]) -> re.Pattern:
    parts = []
    if latin:  # 단어 경계 + 복수형(-s·-es)
        parts.append(r"\b(?:" + "|".join(re.escape(w) for w in latin) + r")(?:e?s)?\b")
    parts += [re.escape(w) for w in cjk]
    parts += list(extra)
    return re.compile("|".join(parts))


_PATTERNS = {topic: _pattern(*words) for topic, words in _WORDS.items()}


def classify(text_original: str, text_translated: str | None) -> set[str]:
    """질문 글 → 주제 코드 집합 (TOPICS 중). 아무것도 안 걸리면 {"other"}."""
    text = f"{text_original or ''}\n{text_translated or ''}".lower()
    found = {t for t, pattern in _PATTERNS.items() if pattern.search(text)}
    return found or {"other"}
