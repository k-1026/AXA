from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from core.db import get_db
from modules.hospital.treatments import ALL_TREATMENTS
from modules.pageview import service
from modules.pageview.models import CLICK_TARGETS

router = APIRouter(tags=["hospitals"])


class PageViewIn(BaseModel):
    hospital: str = Field(min_length=1, max_length=200, description="병원 ykiho (화면의 병원 id)")
    visitor_key: str = Field(pattern=r"^[A-Za-z0-9_-]{16,64}$", description="브라우저 무작위 값, 하루마다 바뀜")
    lang: Literal["ko", "en", "zh-TW", "zh-CN", "vi", "ja"] | None = None
    # 11/30 B·C 묶음: 상세 버튼(click)·관심 진료항목(interest). view는 target 없음
    type: Literal["view", "click", "interest"] = "view"
    target: str = Field(default="", max_length=40)

    @model_validator(mode="after")
    def _target_fits_type(self):
        ok = {"view": self.target == "", "click": self.target in CLICK_TARGETS, "interest": self.target in ALL_TREATMENTS}
        if not ok[self.type]:
            raise ValueError("target이 type에 맞지 않습니다")
        return self


class SiteVisitIn(BaseModel):
    visitor_key: str = Field(pattern=r"^[A-Za-z0-9_-]{16,64}$", description="브라우저 무작위 값, 하루마다 바뀜")


@router.post("/site-visits", status_code=204)
def record_site_visit(body: SiteVisitIn, db: Annotated[Session, Depends(get_db)]) -> Response:
    """로그인 없이. 사이트를 열면 하루 1번 (관리자 페이지 '오늘 접속자'). 개인정보 저장 안 함."""
    service.record_site_visit(db, body.visitor_key)
    return Response(status_code=204)


@router.post("/hospitals/page-views", status_code=204)
def record_page_view(body: PageViewIn, db: Annotated[Session, Depends(get_db)]) -> Response:
    """로그인 없이. 병원 상세 페이지를 열면 1번(view), 상세 버튼(click)·관심 진료항목(interest)도 같은 길로.
    같은 방문자·같은 날·같은 대상은 한 번만 셈. 개인정보 저장 안 함."""
    service.record_event(db, body.hospital, body.visitor_key, body.lang, body.type, body.target)
    return Response(status_code=204)
