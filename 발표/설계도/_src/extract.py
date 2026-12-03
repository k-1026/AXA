"""백엔드 코드에서 DB·API 목록을 뽑아 db.json · api.json으로 저장 (DB 접속 없음, 모델과 라우터 정의만 읽음).
실행 (저장소 main 기준 코드 폴더를 인자로): JWT_SECRET=<32자 이상 아무 값> python extract.py <저장소 경로>
"""
import json
import pathlib
import sys

ROOT, OUT = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "backend" / "src"), str(ROOT)]
from sqlalchemy import CheckConstraint, UniqueConstraint  # noqa: E402
from sqlalchemy.dialects import postgresql  # noqa: E402

import core.db_models  # noqa: E402,F401
from core.db import Base  # noqa: E402
from main import app  # noqa: E402

db = {}
for t in Base.metadata.sorted_tables:
    uq = [[c.name for c in k.columns] for k in t.constraints if isinstance(k, UniqueConstraint)]
    uq += [[e.name for e in i.expressions] for i in t.indexes if i.unique]
    db[t.name] = {"unique": uq, "check": [str(k.sqltext) for k in t.constraints if isinstance(k, CheckConstraint)], "cols": [
        {"name": c.name, "type": c.type.compile(dialect=postgresql.dialect()), "pk": c.primary_key, "null": bool(c.nullable),
         "fk": [f.target_fullname for f in c.foreign_keys], "ondelete": [f.ondelete for f in c.foreign_keys]} for c in t.columns]}
(OUT / "db.json").write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")

spec = app.openapi()
schemas = spec["components"]["schemas"]
AUTH = {"current_patient": "환자", "current_staff": "직원", "current_admin": "관리자", "require_cron_secret": "내부 키"}


def walk(dep):
    yield getattr(dep.call, "__name__", "")
    for d in dep.dependencies:
        yield from walk(d)


def flat(routes):  # FastAPI 버전에 따라 include_router가 중첩으로 남기도 함
    for r in routes:
        if hasattr(r, "effective_route_contexts"):
            yield from flat(r.effective_route_contexts())
        elif hasattr(r, "dependant"):
            yield r


api = []
for r in flat(app.routes):
    who = next((AUTH[n] for n in walk(r.dependant) if n in AUTH), "-")
    methods = sorted(r.methods - {"HEAD", "OPTIONS"})
    op = spec["paths"].get(r.path, {}).get(methods[0].lower(), {})
    ref = json.dumps(op.get("requestBody", {}))
    name = ref.split("#/components/schemas/")[1].split('"')[0] if "#/components/schemas/" in ref else None
    body = []
    if name:
        s = schemas[name]
        body = [k + ("*" if k in s.get("required", []) else "") for k in s["properties"]]
    api.append({"method": "/".join(methods), "path": r.path.removeprefix("/api/v1"), "auth": who, "body": body,
                "query": [p["name"] for p in op.get("parameters", []) if p["in"] == "query"],
                "status": next((c for c in op.get("responses", {}) if c.startswith("2")), "200")})
(OUT / "api.json").write_text(json.dumps(api, ensure_ascii=False, indent=1), encoding="utf-8")
print("테이블", len(db), "컬럼", sum(len(t["cols"]) for t in db.values()), "API", len(api))
