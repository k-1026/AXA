"""병원 홍보 링크 규칙 (11/30 B·C 묶음). 이번엔 저장만 — 만들기·목록·끄기. 남의 병원 링크는 404."""

import secrets
import string
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.db import utcnow
from core.errors import AppError
from modules.promo.models import PROMO_MAX_ACTIVE, PromoLink

_ALPHABET = string.ascii_lowercase + string.digits


def _new_code(db: Session) -> str:
    """소문자·숫자 8자. 겹치면 다시 (36^8 ≈ 2.8조라 거의 없음)."""
    while True:
        code = "".join(secrets.choice(_ALPHABET) for _ in range(8))
        if db.scalar(select(PromoLink.id).where(PromoLink.code == code)) is None:
            return code


def list_links(db: Session, tenant_id: uuid.UUID) -> list[PromoLink]:
    return list(db.scalars(select(PromoLink).where(PromoLink.tenant_id == tenant_id)
                           .order_by(PromoLink.created_at.desc(), PromoLink.id.desc())))


def create(db: Session, tenant_id: uuid.UUID, name: str) -> PromoLink:
    active = db.scalar(select(func.count()).select_from(PromoLink)
                       .where(PromoLink.tenant_id == tenant_id, PromoLink.disabled_at.is_(None))) or 0
    if active >= PROMO_MAX_ACTIVE:
        raise AppError(409, "promo.limit", f"켜진 홍보 링크는 {PROMO_MAX_ACTIVE}개까지예요. 안 쓰는 링크를 끄고 다시 만들어 주세요")
    link = PromoLink(tenant_id=tenant_id, name=name, code=_new_code(db))
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


def disable(db: Session, tenant_id: uuid.UUID, link_id: int) -> PromoLink:
    link = db.get(PromoLink, link_id)
    if link is None or link.tenant_id != tenant_id:
        raise AppError(404, "not_found", "홍보 링크를 찾을 수 없습니다")
    if link.disabled_at is None:
        link.disabled_at = utcnow()
        db.commit()
        db.refresh(link)
    return link
