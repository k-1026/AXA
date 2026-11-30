"""FastAPI 앱 진입점. 실행: uv run fastapi dev backend/src/main.py

모듈 라우터는 여기서 include_router로 붙인다 (경로 앞 /api/v1).
"""

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from core.config import get_settings
from core.errors import register_error_handlers
from modules.admin.router import router as admin_router
from modules.promo.router import router as promo_router
from modules.manual_booking.router import router as manual_booking_router
from modules.aftercare.router_patient import router as aftercare_patient_router
from modules.aftercare.router_tenant import router as aftercare_tenant_router
from modules.audit.router import router as audit_router
from modules.auth.router import router as auth_router
from modules.booking.router_patient import router as booking_patient_router
from modules.booking.router_tenant import router as booking_tenant_router
from modules.chatbot.router import router as chatbot_router
from modules.fx.router import router as fx_router
from modules.hospital.router import router as hospital_router
from modules.pageview.router import router as pageview_router
from modules.maintenance.router import router as maintenance_router
from modules.notification.router import push_router
from modules.notification.router import staff_router as notification_staff_router
from modules.notification.router import router as notification_router
from modules.patient.router import router as patient_router
from modules.tenant.router import router as tenant_router

app = FastAPI(title="AXA API", version="0.1.0")
register_error_handlers(app)
# 토큰은 Authorization 헤더로만 (쿠키 X) → credentials 끔
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

api = APIRouter(prefix="/api/v1")


@api.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


api.include_router(auth_router)
api.include_router(patient_router)
api.include_router(fx_router)
api.include_router(hospital_router)
api.include_router(pageview_router)
api.include_router(chatbot_router)
api.include_router(maintenance_router)
api.include_router(booking_patient_router)
api.include_router(booking_tenant_router)
api.include_router(tenant_router)
api.include_router(aftercare_tenant_router)
api.include_router(aftercare_patient_router)
api.include_router(audit_router)
api.include_router(notification_router)
api.include_router(push_router)
api.include_router(notification_staff_router)
api.include_router(admin_router)
api.include_router(promo_router)
api.include_router(manual_booking_router)

app.include_router(api)


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    """첫 화면 → API 문서 (Swagger)."""
    return RedirectResponse("/docs")
