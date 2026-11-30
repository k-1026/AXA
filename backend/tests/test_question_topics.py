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
