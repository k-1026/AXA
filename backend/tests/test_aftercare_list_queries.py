"""사후관리 목록(GET /tenant/aftercare)이 대화 수만큼 DB를 다시 부르지 않게 (11/30).

시연 데이터로 대화가 91개가 되자 대화마다 2번씩 조회해 목록이 8~16초 걸렸음 (로컬 → Supabase).
"""

from sqlalchemy import event
from sqlalchemy.orm import Session

import pytest

from db_rows import demo_staff
from modules.aftercare import service as aftercare

from test_aftercare_tenant import _patient, _req, _tenant


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as s:
        yield s


def test_tenant_list_query_count_does_not_grow_with_threads(db_engine, db):
    p, t = _patient(db), _tenant(db)
    staff = demo_staff(db, t.id)
    for i in range(6):
        th = aftercare.patient_open(db, p.id, _req(db, p, t).id, f"질문 {i}")
        if i % 2:
            aftercare.tenant_reply(db, t.id, str(staff.id), th.id, "답변입니다")
    queries: list[str] = []

    def count(conn, cursor, statement, *a):
        queries.append(statement)

    event.listen(db_engine, "before_cursor_execute", count)
    try:
        rows = aftercare.tenant_list(db, t.id)
    finally:
        event.remove(db_engine, "before_cursor_execute", count)
    assert len(rows) == 6
    assert len(queries) <= 3, queries  # 대화 + 메시지 (대화 수와 무관)
    assert sorted(r["unanswered"] for r in rows) == [0, 0, 0, 1, 1, 1]
    for r in rows:
        assert r["last"].sender == ("patient" if r["unanswered"] else "staff")
