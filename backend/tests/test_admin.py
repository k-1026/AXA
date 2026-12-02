"""관리자 페이지 API (11/30). 가상 값만 (example.com, 가상 병원)."""

import uuid
from datetime import date, timedelta

import pytest
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from core.config import get_settings
from core.db import utcnow
from core.security import create_access_token, decode_access_token
from modules.admin import service
from modules.booking.models import BookingEvent, BookingRequest
from modules.hospital.models import Hospital
from modules.tenant.models import StaffUser, Tenant

ADMIN_EMAIL = "admin@example.com"
ADMIN_PW = "admin-password-1234"
STAFF_PW = "staff-password-1234"
CONSENTS = [{"kind": "terms", "version": "2026-11-03"}, {"kind": "privacy", "version": "2026-11-03"}]


@pytest.fixture(autouse=True)
def admin_env(monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", ADMIN_EMAIL)
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", PasswordHash.recommended().hash(ADMIN_PW))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


def admin_token(client) -> str:
    r = client.post("/api/v1/auth/patient/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PW})
    assert r.status_code == 200, r.json()
    return r.json()["access_token"]


def hospital(db, name="가상피부과의원", type_name="의원") -> Hospital:
    h = Hospital(ykiho=f"Y-{uuid.uuid4().hex[:8]}", name_ko=name, type_name_ko=type_name, is_registered_facility=True,
                 status_verdict="normal", is_demo=True, source="테스트", fetched_at=utcnow())
    db.add(h)
    db.commit()
    return h


def staff_signup(client, h, email="owner@example.com", plan=None):
    body = {"email": email, "password": STAFF_PW, "hospital_id": h.id, "registration_no": "M-2099-03-08-0001",
            "consents": CONSENTS}
    if plan:
        body["plan"] = plan
    r = client.post("/api/v1/auth/staff/signup", json=body)
    assert r.status_code == 201, r.json()
    return uuid.UUID(decode_access_token(r.json()["access_token"]).tenant_id)


def paid_booking(db, tenant_id, amount):
    t = db.get(Tenant, tenant_id)
    b = BookingRequest(tenant_id=tenant_id, hospital_id=t.hospital_id, status="paid", lang="en", nationality="TW",
                       contact_method="email", department_code="dermatology", paid_amount=amount, paid_method="card")
    db.add(b)
    db.flush()
    db.add(BookingEvent(request_id=b.id, from_status="visited", to_status="paid", actor_type="staff"))
    db.commit()


# ── 로그인 ──
def test_환자_로그인_칸에_관리자_계정을_넣으면_관리자_토큰(client):
    tok = decode_access_token(admin_token(client))
    assert (tok.role, tok.sub, tok.tenant_id, tok.sid) == ("admin", "admin", None, None)


def test_관리자_비밀번호가_틀리면_환자와_같은_실패(client):
    r = client.post("/api/v1/auth/patient/login", json={"email": ADMIN_EMAIL, "password": "wrong-password-0000"})
    assert (r.status_code, r.json()["code"]) == (401, "auth.invalid_credentials")


def test_관리자_이메일로는_환자_가입_불가(client):
    r = client.post("/api/v1/auth/patient/signup", json={
        "email": ADMIN_EMAIL, "password": "patient-pw-1234", "age14_confirmed": True, "consents": CONSENTS,
        "preferred_lang": "en", "timezone": "Asia/Seoul"})
    assert r.json()["code"] == "auth.email_taken"


def test_관리자_계정이_없으면_관리자_로그인과_예전_토큰_모두_막힘(client, monkeypatch):
    old = admin_token(client)
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", "")
    get_settings.cache_clear()
    r = client.post("/api/v1/auth/patient/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PW})
    assert r.status_code == 401
    assert client.get("/api/v1/admin/summary", headers=H(old)).status_code == 401


def test_관리자_API는_환자_직원_토큰으로_못_씀(client, db):
    assert client.get("/api/v1/admin/summary").status_code == 401
    staff = create_access_token(str(uuid.uuid4()), "staff", tenant_id=str(uuid.uuid4()))
    assert client.get("/api/v1/admin/summary", headers=H(staff)).status_code == 403
    patient = create_access_token(str(uuid.uuid4()), "patient", session_id=str(uuid.uuid4()))
    assert client.get("/api/v1/admin/tenants", headers=H(patient)).status_code == 403


# ── 요약 카드 ──
def test_요약_새로_가입한_환자_병원_오늘_접속자(client, db):
    tok = admin_token(client)
    client.post("/api/v1/auth/patient/signup", json={
        "email": "p1@example.com", "password": "patient-pw-1234", "age14_confirmed": True, "consents": CONSENTS,
        "preferred_lang": "en", "timezone": "Asia/Seoul"})
    staff_signup(client, hospital(db))
    client.post("/api/v1/auth/staff/login", json={"email": "owner@example.com", "password": STAFF_PW})
    for key in ("visitor-key-aaaaaaaaaa", "visitor-key-aaaaaaaaaa", "visitor-key-bbbbbbbbbb"):
        assert client.post("/api/v1/site-visits", json={"visitor_key": key}).status_code == 204
    s = client.get("/api/v1/admin/summary", headers=H(tok)).json()
    assert s["patients"]["today"] == 1 and s["patients"]["total"] == 1
    assert (s["hospitals"]["today"], s["hospitals"]["pending"], s["hospitals"]["approved"]) == (1, 1, 0)
    # 같은 방문자는 하루 한 번 · 환자 가입 = 로그인 세션 1 · 직원 로그인 1
    assert s["visitors"] == {"today": 2, "yesterday": 0, "patient_logins": 1, "staff_logins": 1}


# ── 입점 승인 ──
def test_승인_대기_병원은_상담_요청을_못_받고_승인하면_받음(client, db):
    tok = admin_token(client)
    tid = staff_signup(client, hospital(db), plan="premium")
    pending = client.get("/api/v1/admin/tenants?status=pending", headers=H(tok)).json()["items"]
    assert [x["id"] for x in pending] == [str(tid)]
    assert pending[0]["owner_email"] == "ow***@example.com" and pending[0]["requested_plan"] == "premium"
    assert db.get(Tenant, tid).requests_enabled is False
    r = client.post(f"/api/v1/admin/tenants/{tid}/approve", json={}, headers=H(tok))
    assert r.status_code == 200 and r.json() == {"id": str(tid), "status": "approved", "plan": "premium"}
    db.expire_all()
    t = db.get(Tenant, tid)
    assert t.requests_enabled is True and t.premium_start == service.today_kst()
    assert t.premium_end == service.today_kst().replace(year=service.today_kst().year + 1) - timedelta(days=1)
    # 두 번 승인 X
    assert client.post(f"/api/v1/admin/tenants/{tid}/approve", json={}, headers=H(tok)).status_code == 422
    assert [l["action"] for l in client.get(f"/api/v1/admin/tenants/{tid}/logs", headers=H(tok)).json()] == ["approve"]


def test_반려는_사유_코드만_받고_요청을_막음(client, db):
    tok = admin_token(client)
    tid = staff_signup(client, hospital(db))
    assert client.post(f"/api/v1/admin/tenants/{tid}/reject", json={"reason": "아무말"}, headers=H(tok)).status_code == 422
    r = client.post(f"/api/v1/admin/tenants/{tid}/reject", json={"reason": "info_mismatch"}, headers=H(tok))
    assert r.json()["status"] == "rejected"
    # 직원 대시보드에서 상태를 볼 수 있음
    login = client.post("/api/v1/auth/staff/login", json={"email": "owner@example.com", "password": STAFF_PW}).json()
    me = client.get("/api/v1/tenant/me", headers=H(login["access_token"])).json()
    assert (me["status"], me["reject_reason"], me["requests_enabled"]) == ("rejected", "info_mismatch", False)


# ── 등급·수수료 관리 ──
def test_등급_변경_일시정지_연회비_확인과_변경_기록(client, db):
    tok = admin_token(client)
    tid = staff_signup(client, hospital(db))
    client.post(f"/api/v1/admin/tenants/{tid}/approve", json={}, headers=H(tok))
    # 승인 전·반려 병원은 바꿀 수 없음은 서비스에서 확인, 여기선 승인된 병원
    r = client.patch(f"/api/v1/admin/tenants/{tid}", json={"plan": "premium", "premium_paid": True}, headers=H(tok))
    assert r.status_code == 200 and r.json()["plan"] == "premium" and r.json()["premium_paid"] is True
    r = client.patch(f"/api/v1/admin/tenants/{tid}", json={"status": "suspended"}, headers=H(tok))
    assert (r.json()["status"], r.json()["requests_enabled"]) == ("suspended", False)
    r = client.patch(f"/api/v1/admin/tenants/{tid}", json={"status": "approved"}, headers=H(tok))
    assert r.json()["requests_enabled"] is True
    bad = client.patch(f"/api/v1/admin/tenants/{tid}", json={"premium_end": "2020-01-01"}, headers=H(tok))
    assert bad.status_code == 422
    assert client.post(f"/api/v1/admin/tenants/{tid}/memo", json={"text": "12월 미팅"}, headers=H(tok)).status_code == 204
    actions = [l["action"] for l in client.get(f"/api/v1/admin/tenants/{tid}/logs", headers=H(tok)).json()]
    assert actions == ["memo", "update", "update", "update", "approve"]


def test_반려된_병원은_등급을_바꿀_수_없음(client, db):
    tok = admin_token(client)
    tid = staff_signup(client, hospital(db))
    client.post(f"/api/v1/admin/tenants/{tid}/reject", json={"reason": "other"}, headers=H(tok))
    assert client.patch(f"/api/v1/admin/tenants/{tid}", json={"plan": "premium"}, headers=H(tok)).status_code == 422


def test_수수료는_결제_확인_진료비_x_등급_요율_상한_넘으면_회원비에서_뺌(client, db):
    tok = admin_token(client)
    clinic = staff_signup(client, hospital(db, "가상A의원", "의원"))
    big = staff_signup(client, hospital(db, "가상B병원", "병원"), email="b@example.com")
    for tid, plan in ((clinic, "basic"), (big, "premium")):
        client.post(f"/api/v1/admin/tenants/{tid}/approve", json={"plan": plan}, headers=H(tok))
    paid_booking(db, clinic, 730_000)
    paid_booking(db, clinic, 1_460_000)
    paid_booking(db, big, 730_000)
    items = {x["id"]: x for x in client.get("/api/v1/admin/tenants", headers=H(tok)).json()["items"]}
    a = items[str(clinic)]["settlement"]
    assert (a["paid_count"], a["paid_total"], a["fee"], a["member_fee"], a["cap"]) == (2, 2_190_000, 284_700, 0, 0.30)
    b = items[str(big)]["settlement"]
    # 병원급 상한 20%: 58,400 + 150,000 = 208,400 > 146,000 → 회원비는 146,000 − 58,400 = 87,600만
    assert (b["fee"], b["member_fee"], b["over_cap"], b["member_due"], b["total_due"]) == (58_400, 150_000, True, 87_600, 146_000)
    assert "over_cap" in items[str(big)]["flags"] and "unpaid" in items[str(big)]["flags"]
    detail = client.get(f"/api/v1/admin/tenants/{clinic}/settlement", headers=H(tok)).json()
    assert [i["amount"] for i in detail["items"]] == [730_000, 1_460_000] and detail["items"][0]["fee"] == 94_900
    assert "patient" not in str(detail).lower()  # 환자 정보 없음


def test_다른_달_결제는_이번_달에_안_들어감(client, db):
    tok = admin_token(client)
    tid = staff_signup(client, hospital(db))
    client.post(f"/api/v1/admin/tenants/{tid}/approve", json={}, headers=H(tok))
    paid_booking(db, tid, 500_000)
    last_month = (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    items = client.get(f"/api/v1/admin/tenants?month={last_month}", headers=H(tok)).json()["items"]
    assert items[0]["settlement"]["paid_total"] == 0
    assert client.get("/api/v1/admin/tenants?month=2026-13", headers=H(tok)).status_code == 422


def test_상한_종별():
    assert (service.cap_rate("상급종합병원"), service.cap_rate("종합병원"), service.cap_rate("병원"),
            service.cap_rate("치과의원"), service.cap_rate(None)) == (0.15, 0.20, 0.20, 0.30, 0.30)


def test_직원_로그인하면_마지막_로그인_시각이_남음(client, db):
    staff_signup(client, hospital(db))
    client.post("/api/v1/auth/staff/login", json={"email": "owner@example.com", "password": STAFF_PW})
    db.expire_all()
    s = db.query(StaffUser).one()
    assert s.last_login_at is not None


# ── 등급 변경 요청 (12/2): 병원이 요청 → 관리자가 수락·거절 ──
def _staff_token(client, email="owner@example.com"):
    r = client.post("/api/v1/auth/staff/login", json={"email": email, "password": STAFF_PW})
    assert r.status_code == 200, r.json()
    return r.json()["access_token"]


def test_병원이_등급_변경을_요청하면_관리자가_수락해야_바뀜(client, db):
    tid = staff_signup(client, hospital(db), plan="premium")
    adm = admin_token(client)
    client.post(f"/api/v1/admin/tenants/{tid}/approve", json={"plan": "basic"}, headers=H(adm))  # 희망은 프리미엄, 승인은 기본
    st = _staff_token(client)
    me = client.get("/api/v1/tenant/me", headers=H(st)).json()
    assert (me["plan"], me["plan_request"], me["plan_request_result"]) == ("basic", None, None)  # 가입 때 희망 등급은 요청으로 안 남음

    assert client.post("/api/v1/tenant/me/plan-request", json={"plan": "basic"}, headers=H(st)).status_code == 422  # 지금과 같음
    r = client.post("/api/v1/tenant/me/plan-request", json={"plan": "premium"}, headers=H(st))
    assert r.status_code == 200 and (r.json()["plan"], r.json()["plan_request"]) == ("basic", "premium")  # 아직 안 바뀜
    row = client.get("/api/v1/admin/tenants", headers=H(adm)).json()["items"][0]
    assert row["plan_request"] == "premium" and "plan_request" in row["flags"] and row["settlement"]["rate"] == 0.13

    r = client.post(f"/api/v1/admin/tenants/{tid}/plan-request/approve", headers=H(adm))
    assert r.status_code == 200 and r.json()["plan"] == "premium" and r.json()["plan_request"] is None
    assert r.json()["premium_start"] == str(service.today_kst()) and r.json()["premium_paid"] is False
    me = client.get("/api/v1/tenant/me", headers=H(st)).json()
    assert (me["plan"], me["plan_request"], me["plan_request_result"]) == ("premium", None, "approved")
    assert client.post(f"/api/v1/admin/tenants/{tid}/plan-request/approve", headers=H(adm)).status_code == 422  # 요청 없음
    logs = [x["detail"] for x in client.get(f"/api/v1/admin/tenants/{tid}/logs", headers=H(adm)).json()]
    assert logs[0] == "등급 변경 요청 수락: 기본 → 프리미엄" and "등급 변경 요청: 기본 → 프리미엄 (병원)" in logs


def test_등급_변경_요청_거절과_취소는_등급을_그대로_둠(client, db):
    tid = staff_signup(client, hospital(db))
    adm = admin_token(client)
    client.post(f"/api/v1/admin/tenants/{tid}/approve", json={}, headers=H(adm))
    st = _staff_token(client)
    client.post("/api/v1/tenant/me/plan-request", json={"plan": "premium"}, headers=H(st))
    r = client.post(f"/api/v1/admin/tenants/{tid}/plan-request/reject", headers=H(adm))
    assert r.status_code == 200 and r.json()["plan"] == "basic"
    me = client.get("/api/v1/tenant/me", headers=H(st)).json()
    assert (me["plan"], me["plan_request"], me["plan_request_result"]) == ("basic", None, "rejected")

    client.post("/api/v1/tenant/me/plan-request", json={"plan": "premium"}, headers=H(st))
    me = client.delete("/api/v1/tenant/me/plan-request", headers=H(st)).json()
    assert (me["plan"], me["plan_request"], me["plan_request_result"]) == ("basic", None, None)  # 취소는 결과로 안 남음
    assert client.post(f"/api/v1/admin/tenants/{tid}/plan-request/approve", headers=H(adm)).status_code == 422

    # 관리자가 직접 등급을 바꾸면 대기 중인 요청도 끝남
    client.post("/api/v1/tenant/me/plan-request", json={"plan": "premium"}, headers=H(st))
    client.patch(f"/api/v1/admin/tenants/{tid}", json={"plan": "premium"}, headers=H(adm))
    assert client.get("/api/v1/tenant/me", headers=H(st)).json()["plan_request"] is None


def test_등급_변경_요청은_그_병원_직원과_관리자만(client, db):
    tid = staff_signup(client, hospital(db))
    st = _staff_token(client)  # 아직 승인 전
    assert client.post("/api/v1/tenant/me/plan-request", json={"plan": "premium"}, headers=H(st)).status_code == 422  # 승인 전 병원
    assert client.post("/api/v1/tenant/me/plan-request", json={"plan": "premium"}).status_code == 401
    assert client.post(f"/api/v1/admin/tenants/{tid}/plan-request/approve", headers=H(st)).status_code == 403  # 직원은 수락 못 함
    assert client.post("/api/v1/tenant/me/plan-request", json={"plan": "gold"}, headers=H(st)).status_code == 422


# ── 응대·통역 언어 (12/2): 병원이 저장 → 로그인 없이 환자 화면이 읽음 · 챗봇도 같은 값 ──
def test_병원이_저장한_응대_통역_언어를_환자_화면과_챗봇이_읽음(client, db):
    from modules.chatbot.hospitals import HospitalGateway

    h = hospital(db)
    tid = staff_signup(client, h)
    pub = "/api/v1/tenant/language-support"
    adm = admin_token(client)
    st = _staff_token(client)
    me = client.get("/api/v1/tenant/me", headers=H(st)).json()
    assert me["direct_languages"] is None and me["interpret_languages"] is None  # 아직 입력 안 함
    assert client.get(pub).json() == []

    body = {"direct_languages": ["en", "ko", "zh-TW"], "interpret_languages": ["ja", "en"]}
    r = client.patch("/api/v1/tenant/me", json=body, headers=H(st))
    assert r.status_code == 200, r.json()
    # 정해진 순서로 · 직접 응대에 있는 언어는 통역 지원에서 빠짐
    assert (r.json()["direct_languages"], r.json()["interpret_languages"]) == (["ko", "en", "zh-TW"], ["ja"])
    assert client.get(pub).json() == []  # 승인 전 병원은 환자 화면에 안 나감

    client.post(f"/api/v1/admin/tenants/{tid}/approve", json={"plan": "basic"}, headers=H(adm))
    assert client.get(pub).json() == [{"hospital_id": h.id, "ykiho": h.ykiho, "direct": ["ko", "en", "zh-TW"], "interpret": ["ja"]}]
    # 챗봇: 한국어는 빼고, 중국어는 간체·번체를 나누지 않음
    db.expire_all()
    brief = HospitalGateway(db).get(h.id)
    assert (brief["staff_languages"], brief["interpreter_languages"]) == (["en", "zh"], ["ja"])

    assert client.patch("/api/v1/tenant/me", json={"direct_languages": ["xx"]}, headers=H(st)).status_code == 422  # 목록에 없는 코드
    r = client.patch("/api/v1/tenant/me", json={"aftercare_enabled": True}, headers=H(st))  # 다른 칸만 보내면 언어는 그대로
    assert r.json()["direct_languages"] == ["ko", "en", "zh-TW"]
    assert client.patch("/api/v1/tenant/me", json=body).status_code == 401
