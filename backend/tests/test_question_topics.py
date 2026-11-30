"""방문 전 질문 주제 — 코드 키워드 규칙 (11/30 B·C 묶음, LLM 안 씀). 원문(환자 언어)과 한국어 번역을 둘 다 봄."""

import pytest

from modules.question.topics import TOPICS, classify


@pytest.mark.parametrize("original, translated, expected", [
    ("通訳はいますか", None, {"interpreter"}),
    ("Do you have an English-speaking staff or interpreter?", None, {"interpreter"}),
    ("Can I pay with WeChat Pay?", None, {"payment"}),
    ("可以用支付宝付款吗", None, {"payment"}),
    ("Có chỗ đậu xe không?", None, {"parking"}),
    ("多少钱", None, {"cost"}),
    ("How much does it cost?", None, {"cost"}),
    ("예약 시간 바꿀 수 있나요", None, {"schedule"}),
    ("I might be 30 minutes late, can I reschedule?", None, {"schedule"}),
    ("시술 전에 세안하고 가야 하나요", None, {"preparation"}),
    ("施術の前に食事をしてもいいですか", None, {"preparation"}),
    ("地铁站怎么走", None, {"location"}),
    ("Phòng khám ở đâu? Gần ga tàu điện ngầm không?", None, {"location"}),
    ("Is there parking and can I pay by card?", None, {"parking", "payment"}),
    ("มีล่ามไหมคะ", "통역 되나요?", {"interpreter"}),  # 원문(태국어)은 못 읽어도 번역으로
    ("Can someone translate for me?", None, {"interpreter"}),  # translate 안의 late는 일정이 아님
    ("hello", None, {"other"}),
    ("", None, {"other"}),
])
def test_classify(original, translated, expected):
    assert classify(original, translated) == expected


def test_topic_codes():
    assert TOPICS == ("interpreter", "payment", "location", "parking", "cost", "schedule", "preparation", "other")


@pytest.mark.parametrize("original, expected", [
    # 11/30 최종 검토: 복수형·일본어 표현·흔한 말을 놓치거나 잘못 잡던 것 (번역 없는 원문)
    ("Do you have interpreters?", {"interpreter"}),
    ("What are the prices?", {"cost"}),
    ("Do you accept cards?", {"payment"}),
    ("What are the fees?", {"cost"}),
    ("Can I change my appointment?", {"schedule"}),
    ("日本語は通じますか？", {"interpreter"}),
    ("日本語対応はありますか", {"interpreter"}),
    ("価格を教えてください", {"cost"}),
    ("アクセスを教えてください", {"location"}),
    ("施術前需要卸妝嗎？", {"preparation"}),
    ("얼마나 걸려요?", {"other"}),  # 걸리는 시간 — 비용 아님
    ("Đánh giá phòng khám thế nào?", {"other"}),  # đánh giá = 평가 — 비용 아님
    ("Giá bao nhiêu?", {"cost"}),
    ("비용이 얼마예요?", {"cost"}),
])
def test_classify_review_cases(original, expected):
    assert classify(original, None) == expected
