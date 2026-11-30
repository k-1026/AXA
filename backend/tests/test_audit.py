"""B 모듈(A 작성): 직원이 요청서·사후관리를 열람·답장하면 열람 기록이 남고, 자기 병원 기록만 본다. 가상 데이터만."""

import uuid

from sqlalchemy.orm import Session
import pytest

from core.security import create_access_token
from modules.aftercare import service as aftercare
from modules.audit import service as audit
from modules.audit.models import AuditLog

from db_rows import demo_staff
from test_aftercare_tenant import _patient, _req, _tenant


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def _h(t, sid):
    return {"Authorization": f"Bearer {create_access_token(sid, 'staff', tenant_id=str(t.id))}"}


def test_열람_답장마다_기록되고_내용은_남기지_않는다(client, db):
    p, t = _patient(db), _tenant(db)
    sid = str(demo_staff(db, t.id).id)  # 사후관리 답장의 staff_id FK → 실제 직원 행
    r = _req(db, p, t)
    thread = aftercare.patient_open(db, p.id, r.id, "얼굴이 빨개요")

    client.get("/api/v1/tenant/booking-requests", headers=_h(t, sid))
    client.get(f"/api/v1/tenant/booking-requests/{r.id}", headers=_h(t, sid))
    client.post(f"/api/v1/tenant/booking-requests/{r.id}/replies", json={"text": "확인했어요"}, headers=_h(t, sid))
    client.get(f"/api/v1/tenant/aftercare/{thread.id}", headers=_h(t, sid))
    client.post(f"/api/v1/tenant/aftercare/{thread.id}/messages", json={"text": "사진 보내 주세요"}, headers=_h(t, sid))

    logs = client.get("/api/v1/tenant/audit-logs", headers=_h(t, sid)).json()
    assert [x["action"] for x in logs] == ["aftercare.reply", "aftercare.view", "booking.reply", "booking.view", "booking.list"]
    assert {x["actor"] for x in logs} == {sid}
    assert logs[1]["ref"] == f"aftercare_thread:{thread.id}" and logs[4]["ref"] == "booking_requests:1"
    assert not any("빨개요" in x["ref"] or "사진" in x["ref"] for x in logs)  # 내용 없음


def test_다른_병원_기록은_안_보이고_남의_대화를_열려_하면_기록도_없다(client, db):
    p, a, b = _patient(db), _tenant(db, 9001), _tenant(db, 9002)
    thread = aftercare.patient_open(db, p.id, _req(db, p, a).id, "질문")
    client.get(f"/api/v1/tenant/aftercare/{thread.id}", headers=_h(a, "s-a"))
    assert client.get(f"/api/v1/tenant/aftercare/{thread.id}", headers=_h(b, "s-b")).status_code == 404
    assert client.get("/api/v1/tenant/audit-logs", headers=_h(b, "s-b")).json() == []
    assert db.query(AuditLog).count() == 1


def test_모르는_행동은_기록하지_않는다(db):
    t = _tenant(db)
    with pytest.raises(ValueError):
        audit.log_action(db, t.id, "s", "patient.export", "x")


def test_환자_토큰으로는_기록을_볼_수_없다(client):
    tok = create_access_token(str(uuid.uuid4()), "patient", session_id="s")
    assert client.get("/api/v1/tenant/audit-logs", headers={"Authorization": f"Bearer {tok}"}).status_code == 403


def test_같은_직원이_1분_안에_다시_열면_한_줄만_답장은_매번(client, db):
    from datetime import timedelta

    p, t = _patient(db), _tenant(db)
    sid = str(demo_staff(db, t.id).id)
    r = _req(db, p, t, visited=False)
    for _ in range(7):  # 대시보드가 한 번 열 때 목록을 여러 번 부름
        client.get("/api/v1/tenant/booking-requests", headers=_h(t, sid))
    client.get("/api/v1/tenant/booking-requests?status=pending", headers=_h(t, sid))
    for _ in range(2):
        client.post(f"/api/v1/tenant/booking-requests/{r.id}/replies", json={"text": "네"}, headers=_h(t, sid))
    actions = [x.action for x in db.query(AuditLog).order_by(AuditLog.id)]
    assert actions == ["booking.list", "booking.reply", "booking.reply"]
    other = str(demo_staff(db, t.id, email="staff2@example.com").id)  # 다른 직원은 따로 기록
    client.get("/api/v1/tenant/booking-requests", headers=_h(t, other))
    assert db.query(AuditLog).filter_by(action="booking.list").count() == 2

    # 1분이 지나면 다시 기록
    for row in db.query(AuditLog):
        row.created_at = row.created_at - timedelta(minutes=2)
    db.commit()
    audit._seen.clear()  # 서버 메모리 기록도 1분 지난 것으로
    client.get("/api/v1/tenant/booking-requests", headers=_h(t, sid))
    assert db.query(AuditLog).filter_by(action="booking.list").count() == 3


def test_동시에_여러_번_불러도_한_줄(db):
    """대시보드가 목록을 한꺼번에 부를 때 (DB 확인 전에 서로 못 보는 경우) — 서버 메모리에서 막음."""
    from concurrent.futures import ThreadPoolExecutor
    from sqlalchemy.orm import sessionmaker

    t = _tenant(db)
    audit._seen.clear()
    make = sessionmaker(bind=db.get_bind())

    def call(i):
        with make() as s:
            audit.log_and_commit(s, t.id, "staff-x", "booking.list", f"booking_requests:{i}")

    with ThreadPoolExecutor(7) as ex:
        list(ex.map(call, range(7)))
    assert db.query(AuditLog).filter_by(action="booking.list").count() == 1


def test_사후관리_목록과_상태_변경도_기록된다(client, db):
    """11/30 코드 검증: 목록(마지막 글이 보임)·상태 변경(PATCH가 전체 메시지를 돌려줌)은 열람 기록이 없었음 (결정 24)."""
    p, t = _patient(db), _tenant(db)
    sid = str(demo_staff(db, t.id).id)
    thread = aftercare.patient_open(db, p.id, _req(db, p, t).id, "얼굴이 빨개요")
    client.get("/api/v1/tenant/aftercare", headers=_h(t, sid))
    client.patch(f"/api/v1/tenant/aftercare/{thread.id}", json={"tags": []}, headers=_h(t, sid))
    logs = client.get("/api/v1/tenant/audit-logs", headers=_h(t, sid)).json()
    assert [x["action"] for x in logs] == ["aftercare.update", "aftercare.list"]
    assert logs[0]["ref"] == f"aftercare_thread:{thread.id}" and logs[1]["ref"] == "aftercare_threads"
