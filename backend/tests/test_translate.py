"""B 모듈 agent(A 작성): 메시지 번역 — 동의가 있을 때만, 개인정보 가림, 실패해도 보내기는 됨 (결정 25). 실제 LLM은 부르지 않음."""

import uuid
from dataclasses import dataclass

import pytest
from sqlalchemy.orm import Session

from core.security import create_access_token
from db_rows import demo_staff
from modules.aftercare import service as aftercare
from modules.agent import translate
from modules.booking import service as booking
from modules.consent.models import Consent

from test_aftercare_tenant import _patient, _req, _tenant


@dataclass
class _Res:
    text: str


class FakeLLM:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def chat(self, messages, **kw):
        self.calls.append(messages)
        if self.fail:
            raise RuntimeError("down")
        lang = messages[0]["content"].split("into ")[1].split(".")[0]
        return _Res(f"[{lang}] {messages[1]['content']}")


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


@pytest.fixture
def llm(monkeypatch):
    fake = FakeLLM()
    monkeypatch.setattr(translate, "_llm", lambda: fake)
    return fake


def _consent(db, p, r):
    db.add(Consent(patient_id=p.id, kind="overseas_transfer", version="2026-11-18", lang="zh-TW", booking_request_id=r.id))
    db.commit()


def test_사후관리_환자글은_한국어로_직원글은_환자언어로(client, db, llm):
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t)
    _consent(db, p, r)
    thread = aftercare.patient_open(db, p.id, r.id, "臉還是紅的，email me at a@b.com")
    staff = demo_staff(db, t.id)
    aftercare.tenant_reply(db, t.id, str(staff.id), thread.id, "사진을 보내 주세요")
    _, _, msgs = aftercare.tenant_messages(db, t.id, thread.id)
    assert msgs[0].text_translated == "[Korean] 臉還是紅的，email me at [email]"  # 개인정보 가림
    assert msgs[1].text_translated == "[Traditional Chinese (Taiwan)] 사진을 보내 주세요"
    assert all("a@b.com" not in m[1]["content"] for m in llm.calls)


def test_동의가_없으면_LLM을_부르지_않고_원문만(db, llm):
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t)
    aftercare.patient_open(db, p.id, r.id, "臉還是紅的")
    assert llm.calls == []


def test_상담_답장도_환자_언어로(db, llm):
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t, visited=False)
    _consent(db, p, r)
    reply = booking.staff_reply(db, t.id, str(uuid.uuid4()), r.id, "다음 주 화요일 가능해요")
    assert reply.text_translated == "[Traditional Chinese (Taiwan)] 다음 주 화요일 가능해요"


def test_번역이_실패해도_보내기는_된다(client, db, monkeypatch):
    monkeypatch.setattr(translate, "_llm", lambda: FakeLLM(fail=True))
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t)
    _consent(db, p, r)
    thread = aftercare.patient_open(db, p.id, r.id, "臉還是紅的")
    _, _, msgs = aftercare.tenant_messages(db, t.id, thread.id)
    assert msgs[0].text_original == "臉還是紅的" and msgs[0].text_translated is None


def test_상담_언어가_한국어면_번역하지_않음(db, llm):
    # 상담 언어 ko = 환자·병원 모두 한국어 → 동의가 있어도 LLM을 부르지 않음, 다시 번역 대상도 아님 (11/30 사용자 결정)
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t)
    r.lang = "ko"
    db.commit()
    _consent(db, p, r)
    reply = booking.staff_reply(db, t.id, str(uuid.uuid4()), r.id, "내일 오세요")
    thread = aftercare.patient_open(db, p.id, r.id, "see you tomorrow")
    staff = demo_staff(db, t.id)
    aftercare.tenant_reply(db, t.id, str(staff.id), thread.id, "사진을 보내 주세요")
    _, _, msgs = aftercare.tenant_messages(db, t.id, thread.id)
    assert reply.text_translated is None and [m.text_translated for m in msgs] == [None, None]
    assert translate.retry_missing(db, t.id) == {"translated": 0, "failed": 0, "left": 0}
    assert llm.calls == []


def test_사진만_한국어끼리는_번역하지_않음(llm):
    assert translate.translate("📷", "ko") is None
    assert translate.translate("hello", "xx") is None
    assert llm.calls == []


def test_앱의_모든_언어로_번역할_수_있다(llm):
    # 언어를 새로 넣을 때 번역 쪽이 빠지지 않게 (11/27: ja가 빠져 일본어 환자 메시지가 원문만 갔음)
    from modules.patient.models import LANGS
    assert set(LANGS) <= set(translate.LANG_NAMES)
    assert translate.translate("사진을 보내 주세요", "ja") == "[Japanese] 사진을 보내 주세요"


# ---------- 실패하면 다시 번역 (11/27) ----------


class FlakyLLM(FakeLLM):
    """처음 n번은 실패, 그 뒤는 성공"""

    def __init__(self, fail_times):
        super().__init__()
        self.left = fail_times

    def chat(self, messages, **kw):
        if self.left:
            self.left -= 1
            self.calls.append(messages)
            raise RuntimeError("down")
        return super().chat(messages, **kw)


@pytest.fixture
def no_wait(monkeypatch):
    monkeypatch.setattr(translate, "RETRY_WAIT", 0)


def test_한번_실패하면_그자리에서_다시_시도(monkeypatch, no_wait):
    fake = FlakyLLM(1)
    monkeypatch.setattr(translate, "_llm", lambda: fake)
    assert translate.translate("臉還是紅的", "ko") == "[Korean] 臉還是紅的"
    assert len(fake.calls) == 2


def test_두번_다_실패하면_None(monkeypatch, no_wait):
    fake = FlakyLLM(5)
    monkeypatch.setattr(translate, "_llm", lambda: fake)
    assert translate.translate("臉還是紅的", "ko") is None
    assert len(fake.calls) == translate.ATTEMPTS


def test_빠진_번역은_나중에_다시_번역_동의_있는_것만(client, db, monkeypatch, no_wait):
    monkeypatch.setattr(translate, "_llm", lambda: FakeLLM(fail=True))
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t)
    _consent(db, p, r)
    thread = aftercare.patient_open(db, p.id, r.id, "臉還是紅的")
    r2 = _req(db, _patient(db), t, visited=False)  # 동의 없음
    aftercare_reply = booking.staff_reply(db, t.id, str(uuid.uuid4()), r.id, "내일 오세요")
    other = booking.staff_reply(db, t.id, str(uuid.uuid4()), r2.id, "가능합니다")
    assert aftercare_reply.text_translated is None and other.text_translated is None

    fake = FakeLLM()
    monkeypatch.setattr(translate, "_llm", lambda: fake)
    staff = demo_staff(db, t.id)
    h = {"Authorization": "Bearer " + create_access_token(str(staff.id), "staff", tenant_id=str(t.id))}
    res = client.post("/api/v1/tenant/translations/retry", headers=h)
    assert res.status_code == 200 and res.json()["translated"] == 2 and res.json()["failed"] == 0
    _, _, msgs = aftercare.tenant_messages(db, t.id, thread.id)
    db.refresh(aftercare_reply)
    db.refresh(other)
    assert msgs[0].text_translated == "[Korean] 臉還是紅的"
    assert aftercare_reply.text_translated == "[Traditional Chinese (Taiwan)] 내일 오세요"
    assert other.text_translated is None  # 동의 없음 → 그대로

    lst = client.get("/api/v1/tenant/booking-requests", headers=h).json()
    flags = {x["id"]: x["translation_allowed"] for x in lst}
    assert flags[str(r.id)] is True and flags[str(r2.id)] is False
    assert client.post("/api/v1/tenant/translations/retry").status_code == 401


def _failing_reply(db, monkeypatch):
    """번역이 계속 실패하는 병원 답장 1개 + 시계 (now[0]을 바꾸면 retry_missing이 보는 시각이 바뀜)."""
    from core.db import utcnow

    fake = FakeLLM(fail=True)
    monkeypatch.setattr(translate, "_llm", lambda: fake)
    p, t = _patient(db), _tenant(db)
    r = _req(db, p, t, visited=False)
    _consent(db, p, r)
    booking.staff_reply(db, t.id, str(uuid.uuid4()), r.id, "내일 오세요")  # 보낼 때 실패 (그 자리 재시도까지)
    fake.calls.clear()
    now = [utcnow()]
    monkeypatch.setattr(translate, "utcnow", lambda: now[0])
    return fake, t, now


def test_다시_번역은_글마다_3번까지_10분_간격으로(client, db, monkeypatch, no_wait):
    # 계속 실패하는 글이 대시보드(1분마다)·1시간 작업에서 LLM을 끝없이 부르지 않게 (11/30)
    from modules.agent.models import TranslationAttempt

    fake, t, now = _failing_reply(db, monkeypatch)
    nothing = {"translated": 0, "failed": 0, "left": 0}
    assert translate.retry_missing(db, t.id)["failed"] == 1
    assert translate.retry_missing(db, t.id) == nothing  # 10분 안이면 건너뜀
    for _ in range(translate.MAX_RETRIES - 1):
        now[0] += translate.RETRY_GAP
        assert translate.retry_missing(db, t.id)["failed"] == 1
    now[0] += translate.RETRY_GAP
    assert translate.retry_missing(db, t.id) == nothing  # 3번 실패 → 더 안 함
    assert len(fake.calls) == translate.MAX_RETRIES * translate.ATTEMPTS
    assert db.query(TranslationAttempt).one().attempts == translate.MAX_RETRIES


def test_다시_번역에_성공하면_시도_기록을_지운다(client, db, monkeypatch, no_wait):
    from modules.agent.models import TranslationAttempt

    fake, t, now = _failing_reply(db, monkeypatch)
    assert translate.retry_missing(db, t.id)["failed"] == 1
    assert db.query(TranslationAttempt).count() == 1
    fake.fail = False
    now[0] += translate.RETRY_GAP
    assert translate.retry_missing(db, t.id)["translated"] == 1
    assert db.query(TranslationAttempt).count() == 0


def test_정리_작업은_비밀값이_있어야(client, monkeypatch):
    from core.config import get_settings
    monkeypatch.setattr(get_settings(), "cron_secret", "s3cret-for-test")
    assert client.post("/api/v1/internal/translations").status_code == 401
    ok = client.post("/api/v1/internal/translations", headers={"Authorization": "Bearer s3cret-for-test"})
    assert ok.status_code == 200 and set(ok.json()) == {"translated", "failed", "left"}
