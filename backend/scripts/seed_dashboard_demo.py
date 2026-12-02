"""병원 대시보드 시연 데이터: 가상 병원에 최근 12개월 운영 기록을 넣는다 (11/30 — docs/대시보드-A-집계-설계-2026-11-30.md 7절).

    uv run --no-sync python backend/scripts/seed_dashboard_demo.py --dry-run   # 넣어 보고 숫자만 출력 (저장 안 함)
    uv run --no-sync python backend/scripts/seed_dashboard_demo.py             # 넣기 (다시 돌리면 이전 것을 지우고 새로)
    uv run --no-sync python backend/scripts/seed_dashboard_demo.py --remove    # 이 스크립트가 넣은 것만 지움

- **가상 병원 9001~9004만** (`hospitals.is_demo` + tenant). 실제 병원은 건드리지 않음 (compliance 2-6)
- 가상 환자 `dash-demo-<n>@example.com`, 로그인 안 되는 비밀번호, 외국인 단기 방문자 국적·언어만 (KR·ko 없음, 결정 36)
- 실제 흐름 순서대로 `booking_events`까지: 요청 → (시간 제안 0~2번 → 환자 수락) → 확정 → 방문 완료 → 결제 확인 /
  환자 취소(사유) / 병원 거절(사유) / 미방문. 병원 응답·답장은 그 병원 진료시간 안에서
- 처리 전(대기·시간 제안) 요청은 병원당 최근 2건까지. 알림은 만들지 않음 (대시보드 실시간 알림이 넘치지 않게)
- 같은 씨앗(SEED)의 난수 → 같은 날 돌리면 같은 숫자. 글은 미리 쓴 가상 문장 + 번역 (LLM 안 부름)
- 기존 시연 데이터(`flow-demo-*`, `seed_demo_shared.py` 계정)는 건드리지 않음
"""

import argparse
import random
import sys
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT))

from sqlalchemy import delete, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import core.db_models  # noqa: E402,F401
from core.db import get_engine  # noqa: E402
from modules.aftercare.models import AftercareMessage, AftercareThread  # noqa: E402
from modules.booking.clinic_time import Week, is_clinic_time, week_hours  # noqa: E402
from modules.booking.models import BookingEvent, BookingRequest, Reply  # noqa: E402
from modules.consent.models import Consent  # noqa: E402
from modules.consent.service import CURRENT_VERSIONS  # noqa: E402
from modules.hospital.models import Hospital, HospitalDepartment  # noqa: E402
from modules.notification.models import Notification, StaffNotification  # noqa: E402
from modules.pageview.models import PageEvent  # noqa: E402
from modules.patient.models import Patient  # noqa: E402
from modules.promo.models import PromoLink  # noqa: E402
from modules.question.models import BookingQuestion  # noqa: E402
from modules.satisfaction.models import Satisfaction  # noqa: E402
from modules.tenant.models import StaffUser, Tenant  # noqa: E402

KST = ZoneInfo("Asia/Seoul")
HOSPITALS = (9001, 9002, 9003, 9004)
EMAIL = "dash-demo-{n}@example.com"
EMAIL_LIKE = "dash-demo-%@example.com"
NO_LOGIN = "!dash-demo-no-login"  # argon2 해시가 아니라 어떤 비밀번호로도 로그인 안 됨
VISITOR_PREFIX = "dashdemo"
SEED = 1130
MONTHS = 12
OPEN_MAX = 2  # 병원당 처리 전 요청
OVERSEAS_VERSION = "2026-11-18"

# (언어, 국적, 시간대, 비중, 가상 이름)
PROFILES = [
    ("zh-TW", "TW", "Asia/Taipei", 38, ["Mei", "Yu-ting", "Chia-hui", "Wen", "Hsin"]),
    ("en", "US", "America/Los_Angeles", 9, ["Emily", "Grace", "Olivia"]),
    ("en", "SG", "Asia/Singapore", 7, ["Rachel", "Wei Ling", "Priya"]),
    ("en", "AU", "Australia/Sydney", 4, ["Chloe", "Sophie"]),
    ("en", "MN", "Asia/Ulaanbaatar", 4, ["Saraa", "Anu"]),
    ("vi", "VN", "Asia/Ho_Chi_Minh", 15, ["Minh", "Lan", "Thao", "Huong"]),
    ("zh-CN", "CN", "Asia/Shanghai", 13, ["Li", "Xin", "Jing", "Yan"]),
    ("ja", "JP", "Asia/Tokyo", 10, ["Yuki", "Haruka", "Aoi", "Misaki"]),
]
# 진료과 → (진료항목 코드, 결제 금액 하한, 상한, 비중) — 가상 금액
TREATMENTS = {
    "dermatology": [("laser_toning", 150_000, 600_000, 30), ("botox", 100_000, 400_000, 22), ("acne_scar", 400_000, 1_500_000, 18),
                    ("melasma", 300_000, 1_000_000, 15), ("filler", 300_000, 1_200_000, 15)],
    "ophthalmology": [("lasik", 1_500_000, 2_500_000, 35), ("smile_lasik", 2_000_000, 3_200_000, 25),
                      ("cataract", 1_000_000, 3_000_000, 15), ("dry_eye", 50_000, 200_000, 25)],
}
TREATMENTS["plastic"] = TREATMENTS["dermatology"]
DAY_WEIGHTS = (10, 10, 12, 12, 17, 30, 9)  # 희망 요일 월~일: 금·토에 몰림
HOUR_WEIGHTS = (1, 1, 1, 1, 1, 1, 1, 2, 3, 6, 10, 12, 12, 12, 12, 12, 10, 8, 6, 5, 4, 3, 2, 1)  # 요청이 들어오는 한국 시각
CANCEL = [("schedule", 35), ("cost", 20), ("interpreter", 12), ("other_hospital", 12), ("transport", 8), ("other", 5), (None, 8)]
REJECT = [("fully_booked", 40), ("not_offered", 20), ("needs_consult", 20), ("other", 20)]
METHODS = [("card", 60), ("cash", 20), ("transfer", 15), ("other", 5)]
TAGS = {"dermatology": ["붓기", "붉은기", "재방문 일정", "통역", "비용 설명", "안내 부족"],
        "ophthalmology": ["안구 건조", "재방문 일정", "통역", "비용 설명", "안내 부족"]}
TAGS["plastic"] = TAGS["dermatology"]
# 지난달 한마디 (12/1, 대시보드 InsightCard): 지난달(실행일 기준 전달)에 사후관리 대화를 더 만들고 이 태그를 몰아줌
# → 사후관리 탭 카드가 "붓기 N건, 그 전달보다 늘었어요"를 보여 줄 만큼 (5건 이상). 별도 난수(rng3)라 다른 숫자는 그대로
TREND_TAG = {"dermatology": "붓기", "ophthalmology": "안구 건조"}
TREND_EXTRA = 0.7  # 사후관리 대화가 안 생긴 방문 중 지난달 대화를 더 만드는 비율
TREND_HIT = 0.85  # 지난달 대화에 유행 태그를 붙이는 비율
# 이번 달 사후관리 첫 답변 (12/1): 서버는 '이번 달에 시작해 병원이 답한 대화' 3건부터 평균을 보여 줌 →
# 월초(12/1~4)에 다시 넣어도 처리 현황 '평균 첫 답변'이 "집계 전"이 되지 않게 최근 방문 환자의 이번 달 문의를 채움
AC_MONTH_MIN = 4

# 요청서 글 (환자 언어, 한국어 번역) — 미리 쓴 가상 문장
REQ_MSG = {
    "zh-TW": [("想了解療程需要做幾次？", "시술을 몇 번 받아야 하는지 알고 싶어요."), ("當天可以刷卡嗎？", "당일 카드 결제가 되나요?")],
    "en": [("Could you tell me how many sessions I need?", "몇 번 받아야 하는지 알려 주실 수 있나요?"),
           ("Is there an English-speaking staff member?", "영어가 되는 직원이 있나요?")],
    "vi": [("Tôi muốn biết chi phí dự kiến.", "예상 비용을 알고 싶어요."), ("Có phiên dịch tiếng Việt không?", "베트남어 통역이 있나요?")],
    "zh-CN": [("想了解大概的费用。", "대략적인 비용을 알고 싶어요."), ("需要提前多久预约？", "얼마나 미리 예약해야 하나요?")],
    "ja": [("施術は何回くらい必要ですか？", "시술은 몇 번 정도 필요한가요?"), ("当日はカード払いできますか？", "당일 카드 결제가 되나요?")],
}
# 사후관리 환자 첫 글 (환자 언어, 한국어 번역)
AFTER_MSG = {
    "zh-TW": [("回國後還有點紅，正常嗎？", "귀국 뒤에도 조금 붉은데 정상인가요?"), ("下次什麼時候可以再做？", "다음에는 언제 다시 받을 수 있나요?")],
    "en": [("It's still a bit swollen. Is that normal?", "아직 조금 부었는데 정상인가요?"), ("When should I come back for the next session?", "다음 시술은 언제 오면 되나요?")],
    "vi": [("Vẫn còn hơi đỏ, có bình thường không?", "아직 조금 붉은데 정상인가요?"), ("Khi nào tôi nên quay lại?", "언제 다시 가면 되나요?")],
    "zh-CN": [("还有点肿，正常吗？", "아직 조금 부었는데 정상인가요?"), ("费用明细可以发给我吗？", "비용 내역을 보내 주실 수 있나요?")],
    "ja": [("まだ少し赤いです。大丈夫でしょうか？", "아직 조금 붉어요. 괜찮을까요?"), ("次はいつ来ればいいですか？", "다음에는 언제 가면 되나요?")],
}
# 병원 글 (한국어 원문 + 환자 언어 번역)
STAFF = [
    {"ko": "요청을 확인했습니다. 방문 당일 여권을 지참해 주세요.", "zh-TW": "已確認您的申請。看診當天請攜帶護照。",
     "en": "We have received your request. Please bring your passport on the day of your visit.",
     "vi": "Chúng tôi đã nhận yêu cầu. Vui lòng mang hộ chiếu vào ngày khám.", "zh-CN": "已确认您的申请。就诊当天请携带护照。",
     "ja": "ご依頼を確認しました。来院当日はパスポートをお持ちください。"},
    {"ko": "시술 뒤 2~3일은 그럴 수 있습니다. 처방한 연고를 계속 발라 주세요.", "zh-TW": "術後2~3天可能會這樣，請繼續塗抹處方藥膏。",
     "en": "That can happen for 2-3 days after the procedure. Please keep using the prescribed ointment.",
     "vi": "Điều đó có thể xảy ra trong 2-3 ngày sau thủ thuật. Vui lòng tiếp tục bôi thuốc mỡ đã kê.",
     "zh-CN": "术后2~3天可能会这样，请继续涂抹处方药膏。", "ja": "施術後2~3日はそうなることがあります。処方の軟膏を続けて塗ってください。"},
    {"ko": "다음 방문은 4주 뒤를 권합니다. 편한 날짜를 알려 주세요.", "zh-TW": "建議4週後再來，請告訴我們方便的日期。",
     "en": "We recommend your next visit in 4 weeks. Please let us know a convenient date.",
     "vi": "Chúng tôi khuyên quay lại sau 4 tuần. Vui lòng cho biết ngày thuận tiện.",
     "zh-CN": "建议4周后再来，请告诉我们方便的日期。", "ja": "次回は4週間後をおすすめします。ご都合のよい日をお知らせください。"},
]

# ---------- 11/30 B·C 묶음: 홍보 링크·상세 버튼·관심 진료항목·방문 전 질문·만족도 ----------
# 새 기록은 따로 둔 난수(SEED+1)로 → A 묶음 때 SQL로 맞춰 본 요청·결제·취소 숫자는 그대로
PROMO = (("ig", "인스타그램"), ("bl", "블로그"), ("ag", "유치업체 A"))  # 코드 = dm{병원}{ig·bl·ag} (지울 때 이 코드만)
PROMO_CODES = tuple(f"dm{hid}{k}" for hid in HOSPITALS for k, _ in PROMO)
CLICKS = [("consult", 30), ("reserve", 25), ("call", 15), ("homepage", 15), ("instagram", 10), ("email", 5)]
SAT_SCORES = [(5, 45), (4, 30), (3, 13), (2, 7), (1, 5)]
SAT_GOOD = [("kind", 30), ("explain", 25), ("interpreter", 20), ("facility", 10), ("aftercare", 10), ("price", 5)]
SAT_BAD = [("wait", 35), ("price", 25), ("interpreter", 20), ("explain", 10), ("facility", 10)]
# 방문 전 질문 (환자 언어, 한국어 번역) — 순서: 통역·결제·위치·주차·비용·일정·준비
QUESTION_MSG = {
    "zh-TW": [("有中文翻譯嗎？", "중국어 통역이 있나요?"), ("可以用信用卡付款嗎？", "신용카드로 결제할 수 있나요?"),
              ("從地鐵站怎麼走？", "지하철역에서 어떻게 가나요?"), ("有停車場嗎？", "주차장이 있나요?"),
              ("大概費用多少錢？", "대략 비용이 얼마인가요?"), ("可以改時間嗎？", "시간을 바꿀 수 있나요?"),
              ("施術前需要卸妝嗎？", "시술 전에 화장을 지워야 하나요?")],
    "en": [("Is there an interpreter available?", "통역이 가능한가요?"), ("Can I pay by card?", "카드로 결제할 수 있나요?"),
           ("Where is the clinic from the subway station?", "지하철역에서 병원이 어디인가요?"),
           ("Is there parking nearby?", "근처에 주차할 수 있나요?"), ("How much will it cost?", "비용이 얼마인가요?"),
           ("I might be late. Can I reschedule?", "늦을 것 같은데 일정을 바꿀 수 있나요?"),
           ("Should I avoid makeup before the procedure?", "시술 전에 화장을 하지 말아야 하나요?")],
    "vi": [("Có phiên dịch tiếng Việt không?", "베트남어 통역이 있나요?"),
           ("Tôi có thể thanh toán bằng thẻ không?", "카드로 결제할 수 있나요?"), ("Phòng khám ở đâu?", "병원이 어디에 있나요?"),
           ("Có chỗ đậu xe không?", "주차할 곳이 있나요?"), ("Chi phí khoảng bao nhiêu?", "비용이 대략 얼마인가요?"),
           ("Tôi có thể đổi lịch không?", "일정을 바꿀 수 있나요?"),
           ("Tôi cần chuẩn bị gì trước khi đến?", "가기 전에 무엇을 준비해야 하나요?")],
    "zh-CN": [("有中文翻译吗？", "중국어 통역이 있나요?"), ("可以用微信支付吗？", "위챗페이로 결제할 수 있나요?"),
              ("从地铁站怎么走？", "지하철역에서 어떻게 가나요?"), ("有停车场吗？", "주차장이 있나요?"),
              ("大概多少钱？", "대략 얼마인가요?"), ("可以改期吗？", "날짜를 바꿀 수 있나요?"),
              ("术前需要空腹吗？", "시술 전에 공복이어야 하나요?")],
    "ja": [("通訳はいますか？", "통역이 있나요?"), ("カードで支払えますか？", "카드로 결제할 수 있나요?"),
           ("駅からの行き方を教えてください。", "역에서 가는 길을 알려 주세요."), ("駐車場はありますか？", "주차장이 있나요?"),
           ("料金はいくらぐらいですか？", "요금은 얼마 정도인가요?"), ("予約の時間を変更できますか？", "예약 시간을 바꿀 수 있나요?"),
           ("施術の前に食事をしてもいいですか？", "시술 전에 식사를 해도 되나요?")],
}
QUESTION_WEIGHTS = (30, 20, 15, 10, 15, 6, 4)  # 위 순서대로: 통역이 가장 많이


def _pick(rng: random.Random, pairs):
    return rng.choices([p[0] for p in pairs], weights=[p[-1] for p in pairs])[0]


def _add_clinic(start: datetime, minutes: int, week: Week) -> datetime:
    """start부터 진료시간(점심 제외)으로 minutes분 지난 시각 (5분 단위, 최대 60일)"""
    t, acc = start, 0
    for _ in range(60 * 288):
        if acc >= minutes:
            break
        if is_clinic_time(t, week):
            acc += 5
        t += timedelta(minutes=5)
    return t


def _next_open(start: datetime, week: Week) -> datetime:
    """start 이후 처음 진료시간인 시각 (5분 단위, 최대 14일)"""
    t = start
    for _ in range(14 * 288):
        if is_clinic_time(t, week):
            return t
        t += timedelta(minutes=5)
    return t


def _months_back(today: date, n: int) -> list[tuple[int, int]]:
    y, m, out = today.year, today.month, []
    for _ in range(n):
        out.append((y, m))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return out[::-1]


def _wish(rng: random.Random, created: datetime, week: Week) -> datetime:
    """희망 일시: 5~30일 뒤, 요일 비중대로, 그 요일이 휴진이면 다음 진료일 10~16시"""
    want = rng.choices(range(7), weights=DAY_WEIGHTS)[0]
    d = created.astimezone(KST).date() + timedelta(days=rng.randint(5, 30))
    d += timedelta(days=(want - d.weekday()) % 7)
    for _ in range(7):
        if week.get(d.weekday()):
            break
        d += timedelta(days=1)
    return datetime.combine(d, time(rng.randint(10, 15), rng.choice((0, 30))), KST)


def remove(db: Session) -> int:
    """이 스크립트가 넣은 가상 환자·요청·이력·답장·사후관리·동의·방문 기록·질문·만족도·홍보 링크만 지움 → 지운 환자 수"""
    pids = list(db.scalars(select(Patient.id).where(Patient.email.like(EMAIL_LIKE))))
    if pids:
        rids = list(db.scalars(select(BookingRequest.id).where(BookingRequest.patient_id.in_(pids))))
        for chunk in (rids[i:i + 500] for i in range(0, len(rids), 500)):
            tids = list(db.scalars(select(AftercareThread.id).where(AftercareThread.request_id.in_(chunk))))
            if tids:
                db.execute(delete(AftercareMessage).where(AftercareMessage.thread_id.in_(tids)))
                db.execute(delete(AftercareThread).where(AftercareThread.id.in_(tids)))
            for model in (BookingEvent, BookingQuestion, Reply, Notification, StaffNotification, Satisfaction):
                db.execute(delete(model).where(model.request_id.in_(chunk)))
            db.execute(delete(Consent).where(Consent.booking_request_id.in_(chunk)))
            db.execute(delete(BookingRequest).where(BookingRequest.id.in_(chunk)))
        db.execute(delete(Consent).where(Consent.patient_id.in_(pids)))
        db.execute(delete(Patient).where(Patient.id.in_(pids)))
    db.execute(delete(PageEvent).where(PageEvent.visitor_key.like(VISITOR_PREFIX + "%")))
    db.execute(delete(PromoLink).where(PromoLink.code.in_(PROMO_CODES)))  # 직원이 직접 만든 링크는 남김
    db.flush()
    return len(pids)


class _Seeder:
    def __init__(self, db: Session, today: date):
        self.db, self.today = db, today
        self.now = datetime.combine(today, time(17), KST)  # 이 시각 뒤의 일은 만들지 않음
        self.rng = random.Random(SEED)
        self.rng2 = random.Random(SEED + 1)  # B·C 묶음 기록용 (기존 숫자를 바꾸지 않게)
        self.rng3 = random.Random(SEED + 2)  # 지난달 사후관리 태그용 (12/1, 기존 숫자를 바꾸지 않게)
        self.rng4 = random.Random(SEED + 3)  # 이번 달 사후관리 채우기용 (12/1, 기존 숫자를 바꾸지 않게)
        self.month_start = datetime.combine(today.replace(day=1), time(0), KST)
        first = today.replace(day=1)
        self.trend_month = ((first - timedelta(days=1)).year, (first - timedelta(days=1)).month)  # 실행일의 전달
        self.visits: list[tuple[BookingRequest, datetime]] = []  # 병원별 방문 완료 (요청서, 방문 끝난 시각)
        self.rated: dict = {}  # 요청서 id → 만족도 낸 시각 (병원별)
        self.n = 0
        self.counts: Counter[str] = Counter()

    def patient(self, created: datetime) -> tuple[Patient, str, str]:
        lang, nat, tz, _, names = PROFILES[self.rng.choices(range(len(PROFILES)), weights=[p[3] for p in PROFILES])[0]]
        self.n += 1
        joined = created - timedelta(hours=self.rng.randint(1, 72))
        p = Patient(email=EMAIL.format(n=self.n), password_hash=NO_LOGIN, display_name=f"{self.rng.choice(names)} (예시)",
                    preferred_lang=lang, timezone=tz, age14_confirmed_at=joined, residency="short_term",
                    residence_country=nat, residency_answered_at=joined, created_at=joined, updated_at=joined)
        self.db.add(p)
        self.counts["patients"] += 1
        return p, lang, nat

    def request(self, t: Tenant, week: Week, menu, created: datetime, staff_id, mi: int, open_kind: str | None) -> None:
        rng, db = self.rng, self.db
        p, lang, nat = self.patient(created)
        db.flush()
        treat = _pick(rng, menu)
        lo, hi = next((x[1], x[2]) for x in menu if x[0] == treat)
        wish = _wish(rng, created, week)
        msg = rng.choice(REQ_MSG[lang]) if rng.random() < 0.3 else None
        req = BookingRequest(
            patient_id=p.id, tenant_id=t.id, hospital_id=t.hospital_id, status="pending", lang=lang, nationality=nat,
            contact_method="email", department_code="ophthalmology" if menu is TREATMENTS["ophthalmology"] else "dermatology",
            treatment=treat, visa_needed=rng.random() < 0.1, preferred_slots=[wish.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")],
            message_original=msg[0] if msg else None, message_translated=msg[1] if msg else None, patient_timezone=p.timezone,
            created_at=created.astimezone(timezone.utc), updated_at=created.astimezone(timezone.utc),
        )
        db.add(req)
        db.flush()
        self.counts["requests"] += 1
        db.add(Consent(patient_id=p.id, booking_request_id=req.id, kind="privacy", version=CURRENT_VERSIONS["privacy"],
                       lang=lang, agreed_at=created))
        if msg:
            db.add(Consent(patient_id=p.id, booking_request_id=req.id, kind="overseas_transfer", version=OVERSEAS_VERSION,
                           lang=lang, agreed_at=created))
        path: list[tuple[str, datetime, str, datetime | None, str | None]] = []  # (다음 상태, 시각, 누가, 정한 시간, 사유)

        def go(status, at, actor, slot=None, reason=None) -> bool:
            if at > self.now:
                return False
            path.append((status, at, actor, slot, reason))
            return True

        def fit(t: datetime, after: datetime) -> datetime:
            """처리 전으로 남기지 않을 요청: 처리 시각이 지금 뒤면 after와 지금 사이로 당김 (어느 날 돌려도 처리 전 ≤ 2건, 11/30 검토)"""
            return t if open_kind or t <= self.now else after + (self.now - after) / 2

        sat = wish.weekday() == 5
        slow = max(0.5, 1.6 - mi * 0.09)  # 오래전일수록 답이 늦음 (점점 빨라지는 모양)
        respond = fit(_add_clinic(created, int(rng.uniform(15, 300) * slow), week), created)
        if open_kind:  # 처리 전으로 남길 최근 요청: 확인 대기 1건 · 시간 제안 1건
            if open_kind == "proposed":
                go("proposed", respond, "staff", _wish(rng, respond, week))
        elif rng.random() < 0.06:  # 병원이 답하기 전에 환자가 취소
            go("cancelled", fit(created + timedelta(hours=rng.randint(2, 40)), created), "patient", reason=_pick(rng, CANCEL))
        else:
            if rng.random() < 0.45:  # 답장 먼저
                text = STAFF[0]
                if respond <= self.now:
                    db.add(Reply(request_id=req.id, kind="free", text_ko=text["ko"], text_translated=text[lang], approved_by=staff_id,
                                 sent_at=respond.astimezone(timezone.utc), created_at=respond.astimezone(timezone.utc)))
                    self.counts["replies"] += 1
                respond = fit(_add_clinic(respond, rng.randint(10, 120), week), respond)
            roll = rng.random()
            if roll < (0.25 if sat else 0.10):
                go("rejected", respond, "staff", reason=_pick(rng, REJECT))
            elif roll < (0.60 if sat else 0.30):  # 다른 시간 제안 (1~2번) → 환자 수락 또는 취소
                slot = _wish(rng, respond, week)
                ok = go("proposed", respond, "staff", slot)
                if ok and rng.random() < 0.2:
                    respond = fit(_add_clinic(respond, rng.randint(60, 600), week), respond)
                    slot = _wish(rng, respond, week)
                    ok = go("proposed", respond, "staff", slot)
                answer = fit(respond + timedelta(hours=rng.randint(2, 30)), respond)
                if ok and rng.random() < 0.8:
                    go("confirmed", answer, "patient", slot)
                elif ok:
                    go("cancelled", answer, "patient", reason=_pick(rng, CANCEL))
            else:
                go("confirmed", respond, "staff", wish)
            if path and path[-1][0] == "confirmed":
                visit = path[-1][3] or wish
                if visit <= self.now - timedelta(hours=3):
                    if rng.random() < 0.08:
                        go("no_show", visit + timedelta(hours=3), "staff")
                    else:
                        done = visit + timedelta(minutes=rng.randint(40, 120))
                        go("visited", done, "staff")
                        recent = visit > self.now - timedelta(days=5)
                        if not (recent and rng.random() < 0.5):
                            amount = rng.randrange(lo, hi + 1, 10_000)
                            if go("paid", done + timedelta(minutes=rng.randint(10, 60)), "staff"):
                                req.paid_amount, req.paid_method = amount, _pick(rng, METHODS)
                                self.counts["paid"] += 1
        prev = "pending"
        db.add(BookingEvent(request_id=req.id, from_status=None, to_status="pending", actor_type="patient",
                            created_at=created.astimezone(timezone.utc)))
        for status, at, actor, slot, reason in path:
            db.add(BookingEvent(request_id=req.id, from_status=prev, to_status=status, actor_type=actor, reason=reason,
                                proposed_slot=slot.astimezone(timezone.utc) if slot else None, created_at=at.astimezone(timezone.utc)))
            prev = status
            if slot is not None:
                req.confirmed_slot = slot.astimezone(timezone.utc)
            if status in ("cancelled", "rejected"):
                self.counts[status] += 1
        req.status = prev
        if path:
            req.updated_at = path[-1][1].astimezone(timezone.utc)
        if prev in ("visited", "paid") and rng.random() < 0.3:
            self.aftercare(t, req, lang, week, staff_id)
        elif prev in ("visited", "paid") and self.rng3.random() < TREND_EXTRA:
            self.aftercare(t, req, lang, week, staff_id, rng=self.rng3, trend_only=True)
        self.questions(req, lang, created, path, translated=bool(msg))
        if prev in ("visited", "paid"):
            self.satisfaction(req, path)

    def questions(self, req: BookingRequest, lang: str, created: datetime, path: list, translated: bool) -> None:
        """방문 전 질문 (요청 뒤 ~ 방문 전, 지금 이전). 번역은 번역 동의가 있는 요청서만 (결정 25)."""
        rng2 = self.rng2
        if rng2.random() >= 0.3:
            return
        visit = next((p[3] for p in reversed(path) if p[0] == "confirmed" and p[3]), None)
        until = min(visit or self.now, self.now)
        for _ in range(rng2.choice((1, 1, 1, 2))):
            if until <= created:
                return
            at = created + (until - created) * rng2.uniform(0.05, 0.9)
            text, ko = QUESTION_MSG[lang][rng2.choices(range(len(QUESTION_WEIGHTS)), weights=QUESTION_WEIGHTS)[0]]
            self.db.add(BookingQuestion(request_id=req.id, text_original=text, text_translated=ko if translated else None,
                                        created_at=at.astimezone(timezone.utc)))
            self.counts["questions"] += 1

    def satisfaction(self, req: BookingRequest, path: list) -> None:
        """방문 완료 뒤 약 40%가 만족도 (별점 + 칩 0~3개, 4~5점은 좋았던 점·1~3점은 아쉬운 점)."""
        rng2 = self.rng2
        done = next(p[1] for p in path if p[0] == "visited")
        self.visits.append((req, done))
        if rng2.random() >= 0.4:
            return
        at = done + timedelta(hours=rng2.randint(6, 96))
        if at > self.now:
            return
        self._rate(req, at)

    def top_up_satisfaction(self) -> None:
        """이번 달 만족도가 3건 안 되면 최근 3주 안 방문 중 아직 안 낸 건에 이번 달 날짜로 채움 (11/30 최종 검토 —
        시연 직전(12/3~4)에 다시 넣으면 '이번 달'이 며칠뿐이라 만족도 카드가 "집계 전"이었음). 방문 6시간 뒤 ~ 지금 1시간 전"""
        month_start = datetime.combine(self.today.replace(day=1), time(0), KST)
        have = sum(1 for at in self.rated.values() if at >= month_start)
        for req, done in sorted(self.visits, key=lambda x: x[1], reverse=True):
            if have >= 3:
                return
            if req.id in self.rated or done < month_start - timedelta(days=21):
                continue
            lo, hi = max(done + timedelta(hours=6), month_start + timedelta(hours=2)), self.now - timedelta(hours=1)
            if lo >= hi:
                continue
            self._rate(req, lo + (hi - lo) * self.rng2.uniform(0, 1))
            have += 1

    def _rate(self, req: BookingRequest, at: datetime) -> None:
        rng2 = self.rng2
        score = _pick(rng2, SAT_SCORES)
        menu = SAT_GOOD if score >= 4 else SAT_BAD
        tags: list[str] = []
        for _ in range(rng2.choice((0, 1, 1, 2, 3))):
            tag = _pick(rng2, menu)
            if tag not in tags:
                tags.append(tag)
        self.db.add(Satisfaction(request_id=req.id, score=score, tags=tags, created_at=at.astimezone(timezone.utc)))
        self.rated[req.id] = at
        self.counts["satisfaction"] += 1

    def aftercare(self, t: Tenant, req: BookingRequest, lang: str, week: Week, staff_id,
                  rng: random.Random | None = None, trend_only: bool = False, start_at: datetime | None = None,
                  reply_min: tuple[int, int] = (30, 500)) -> None:
        """사후관리 대화 1개. trend_only = 지난달에 시작하는 대화만 더 만듦 (지난달 한마디용, rng3).
        start_at·reply_min = 이번 달 채우기(top_up_aftercare)가 정한 첫 글 시각·답까지 진료시간 분"""
        rng, db = rng or self.rng, self.db
        visit = req.confirmed_slot.astimezone(KST)
        start = start_at or visit + timedelta(days=rng.randint(1, 4), hours=rng.randint(0, 6))
        if start > self.now:
            return
        in_trend = (start.year, start.month) == self.trend_month
        if trend_only and not in_trend:
            return
        dept = "ophthalmology" if req.department_code == "ophthalmology" else "dermatology"
        tags = rng.sample(TAGS[dept], rng.choice((1, 1, 2)))
        if in_trend and TREND_TAG[dept] not in tags and self.rng3.random() < TREND_HIT:
            tags = [TREND_TAG[dept], *tags][:2]
        text, ko = rng.choice(AFTER_MSG[lang])
        reply_at = _add_clinic(start, rng.randint(*reply_min), week)
        replied = reply_at <= self.now
        self.threaded.add(req.id)
        self.ac_month += replied and start >= self.month_start
        old = start < self.now - timedelta(days=10)
        th = AftercareThread(request_id=req.id, tenant_id=t.id, status="resolved" if replied and old else "in_progress" if replied else "new",
                             tags=tags, created_at=start.astimezone(timezone.utc),
                             last_message_at=(reply_at if replied else start).astimezone(timezone.utc),
                             resolved_at=(reply_at + timedelta(days=2)).astimezone(timezone.utc) if replied and old else None)
        db.add(th)
        db.flush()
        db.add(AftercareMessage(thread_id=th.id, sender="patient", text_original=text, text_translated=ko,
                                created_at=start.astimezone(timezone.utc)))
        if replied:
            line = rng.choice(STAFF[1:])
            db.add(AftercareMessage(thread_id=th.id, sender="staff", staff_id=staff_id, text_original=line["ko"],
                                    text_translated=line[lang], created_at=reply_at.astimezone(timezone.utc)))
        self.counts["threads"] += 1

    def top_up_aftercare(self, t: Tenant, week: Week, staff_id) -> None:
        """이번 달에 시작해 병원이 답한 사후관리 대화가 AC_MONTH_MIN건 안 되면, 최근 45일 안 방문 중 대화가 없는 환자의
        이번 달 문의를 채움 (12/1). 첫 글은 이번 달 진료시간 중(방문 6시간 뒤 이후), 답은 지금(17시) 전에 오는 것만"""
        rng = self.rng4
        for req, done in sorted(self.visits, key=lambda x: x[1], reverse=True):
            if self.ac_month >= AC_MONTH_MIN:
                return
            if req.id in self.threaded or done < self.month_start - timedelta(days=45):
                continue
            start = _next_open(max(done + timedelta(hours=6), self.month_start), week) + timedelta(minutes=5 * rng.randint(0, 12))
            mins = rng.randint(20, 90)
            if _add_clinic(start, mins, week) > self.now:
                continue
            self.aftercare(t, req, req.lang, week, staff_id, rng=rng, start_at=start, reply_min=(mins, mins))

    def page_views(self, hid: int, menu) -> None:
        rng = self.rng
        lo, hi = (8, 25) if hid == 9001 else (3, 12)
        langs = [(p[0], p[3]) for p in PROFILES]
        for back in range(60):
            d = self.today - timedelta(days=back)
            for i in range(rng.randint(lo, hi)):
                key = f"{VISITOR_PREFIX}{hid}{d:%Y%m%d}{i:03d}"
                at = datetime.combine(d, time(12), KST).astimezone(timezone.utc)
                self.db.add(PageEvent(hospital_id=hid, type="view", visitor_key=key, day=d, lang=_pick(rng, langs), created_at=at))
                self.counts["page_events"] += 1
                if self.rng2.random() < 0.35:  # 상세 버튼 1개
                    self.db.add(PageEvent(hospital_id=hid, type="click", target=_pick(self.rng2, CLICKS), visitor_key=key,
                                          day=d, created_at=at))
                    self.counts["clicks"] += 1
                if self.rng2.random() < 0.2:  # 관심 진료항목 1개 (그 병원 진료과 목록)
                    self.db.add(PageEvent(hospital_id=hid, type="interest", target=_pick(self.rng2, [(x[0], x[3]) for x in menu]),
                                          visitor_key=key, day=d, created_at=at))
                    self.counts["interests"] += 1

    def hospital(self, hid: int) -> None:
        db, rng = self.db, self.rng
        h = db.get(Hospital, hid)
        t = db.scalar(select(Tenant).where(Tenant.hospital_id == hid))
        if h is None or not h.is_demo or t is None:
            return
        depts = list(db.scalars(select(HospitalDepartment.dept_code).where(HospitalDepartment.hospital_id == hid)
                                .order_by(HospitalDepartment.dept_code)))
        menu = next((TREATMENTS[d] for d in depts if d in TREATMENTS), TREATMENTS["dermatology"])
        week = week_hours(db, hid)
        staff_id = db.scalar(select(StaffUser.id).where(StaffUser.tenant_id == t.id).limit(1))
        lo, hi = (16, 30) if hid == 9001 else (4, 9)
        created: list[tuple[datetime, int]] = []
        for mi, (y, m) in enumerate(_months_back(self.today, MONTHS)):
            last = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)).day
            if (y, m) == (self.today.year, self.today.month):
                last = self.today.day
            k = max(1, round(lo + (hi - lo) * mi / (MONTHS - 1)) + rng.randint(-1, 1))
            for _ in range(k):
                c = datetime.combine(date(y, m, rng.randint(1, last)), time(rng.choices(range(24), weights=HOUR_WEIGHTS)[0],
                                                                            rng.randint(0, 59)), KST)
                if c > self.now:
                    c = self.now - timedelta(hours=rng.randint(1, 8))
                created.append((c, mi))
        created.sort()
        recent = [i for i, (c, _) in enumerate(created) if c > self.now - timedelta(days=3)][-OPEN_MAX:]
        open_kind = dict(zip(recent, ("proposed", "pending")))  # 가장 최근 = 확인 대기
        self.visits, self.rated = [], {}
        self.threaded: set = set()  # 사후관리 대화가 있는 요청서 (병원별)
        self.ac_month = 0  # 이번 달에 시작해 병원이 답한 대화 수 (병원별)
        for i, (c, mi) in enumerate(created):
            self.request(t, week, menu, c, staff_id, mi, open_kind.get(i))
        self.top_up_satisfaction()
        self.top_up_aftercare(t, week, staff_id)
        self.page_views(hid, menu)
        for n, (code, name) in enumerate(PROMO):  # 홍보 링크 (저장만 — 방문·요청서 경로는 그대로 direct)
            db.add(PromoLink(tenant_id=t.id, name=name, code=f"dm{hid}{code}",
                             created_at=(self.now - timedelta(days=90 - 30 * n)).astimezone(timezone.utc)))
            self.counts["promo_links"] += 1


def build(db: Session, today: date, hospitals: tuple[int, ...] = HOSPITALS) -> dict[str, int]:
    """이전 시연 데이터를 지우고 새로 넣음 (commit은 부르는 쪽 — --dry-run이면 rollback). → 넣은 수"""
    remove(db)
    s = _Seeder(db, today)
    for hid in hospitals:
        s.hospital(hid)
    db.flush()
    keys = ("patients", "requests", "paid", "cancelled", "rejected", "replies", "threads", "page_events",
            "promo_links", "clicks", "interests", "questions", "satisfaction")
    return {k: s.counts[k] for k in keys}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="넣어 보고 숫자만 출력 (저장 안 함)")
    ap.add_argument("--remove", action="store_true", help="넣은 것만 지우고 끝")
    args = ap.parse_args()
    with Session(get_engine()) as db:
        if args.remove:
            n = remove(db)
            db.rollback() if args.dry_run else db.commit()
            print(f"지움: 가상 환자 {n}명과 그 기록, 방문 기록" + (" (dry-run, 저장 안 함)" if args.dry_run else ""))
            return
        counts = build(db, datetime.now(KST).date())
        print(counts)
        for hid in HOSPITALS:
            reqs = list(db.scalars(select(BookingRequest).where(BookingRequest.hospital_id == hid,
                                                                BookingRequest.patient_id.in_(select(Patient.id).where(Patient.email.like(EMAIL_LIKE))))))
            paid = [r.paid_amount or 0 for r in reqs if r.status == "paid"]
            print(f"  {hid}: 요청 {len(reqs)} · 결제 확인 {len(paid)}건 ₩{sum(paid):,} · 처리 전 "
                  f"{sum(r.status in ('pending', 'proposed') for r in reqs)}")
        if args.dry_run:
            db.rollback()
            print("dry-run: 저장 안 함")
        else:
            db.commit()
            print("저장함")


if __name__ == "__main__":
    main()
