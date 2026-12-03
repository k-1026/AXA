"""테이블·컬럼·API의 한국어 설명. 이름은 db.json · api.json과 같아야 한다 (없거나 남으면 make_blueprint.py가 멈춤)."""

COMMON = {"created_at": "만든 때", "updated_at": "마지막으로 고친 때", "tenant_id": "입점 병원", "patient_id": "환자", "request_id": "예약 요청서",
          "hospital_id": "병원", "password_hash": "비밀번호 해시 (argon2id)", "visitor_key": "무작위 방문자 값 (하루마다 바뀜)"}

# 테이블: (한국어 이름, 설명, {컬럼: 설명})  — COMMON에 있는 컬럼은 생략 가능
TABLES = {
    "hospitals": ("병원 공공 정보", "심평원 자료로 채움. 행은 지우지 않음", {
        "id": "병원 번호", "ykiho": "심평원 기관 기호", "name_ko": "한국어 이름", "name_en": "영어 이름", "type_code": "종별 코드", "type_name_ko": "종별 이름 (의원 등)",
        "sggu": "구·군", "addr_ko": "한국어 주소", "addr_en": "영어 주소", "tel": "전화번호", "lat": "위도", "lng": "경도", "homepage": "홈페이지",
        "is_registered_facility": "외국인환자 유치 등록 여부", "status_verdict": "normal · closed · unknown", "is_demo": "시연용 가상 병원 여부",
        "source": "출처", "fetched_at": "자료를 받은 때"}),
    "hospital_hours": ("병원 진료시간", "병원 1곳에 요일별 1행", {
        "day": "요일 (mon~sun)", "day_order": "요일 순서 (0=월)", "open_time": "진료 시작", "close_time": "진료 끝", "lunch_start": "점심 시작", "lunch_end": "점심 끝",
        "memo_ko": "휴무 안내 원문", "state": "open · closed · unknown", "source": "출처", "checked_at": "확인한 때"}),
    "departments": ("진료과 코드", "", {"code": "진료과 코드", "hira_code": "심평원 진료과 코드"}),
    "hospital_departments": ("병원별 진료과", "병원과 진료과를 잇는 표", {"dept_code": "진료과 코드"}),
    "page_events": ("병원 페이지 기록", "개인정보 없이 하루 1번만 셈", {
        "id": "번호", "type": "view · click · interest", "target": "누른 버튼·진료항목 코드", "day": "한국 날짜", "lang": "화면 언어"}),
    "patients": ("환자 계정", "탈퇴하면 행을 바로 삭제", {
        "id": "환자 번호", "email": "이메일 (소문자)", "display_name": "부를 이름 (실명 아니어도 됨)", "preferred_lang": "선호 언어 (6개 중)", "timezone": "시간대",
        "age14_confirmed_at": "만 14세 이상 확인한 때", "residency": "short_term · resident", "residence_country": "거주국 (2자리)", "residency_answered_at": "체류 형태를 답한 때"}),
    "auth_sessions": ("환자 로그인 세션", "로그아웃하면 토큰이 바로 막힘", {"id": "세션 번호 (토큰 sid)", "expires_at": "끝나는 때", "revoked_at": "로그아웃한 때"}),
    "consents": ("동의 기록", "탈퇴해도 동의 증명은 남김", {
        "id": "동의 번호", "booking_request_id": "요청서 (요청별 동의)", "kind": "terms · privacy · health · overseas_transfer", "version": "동의 문서 버전",
        "lang": "동의한 화면 언어", "agreed_at": "동의한 때", "withdrawn_at": "철회한 때"}),
    "push_subscriptions": ("웹 푸시 구독", "기기·브라우저마다 1행", {"id": "번호", "endpoint": "푸시 서비스 주소", "p256dh": "암호화 공개 키", "auth": "인증 값"}),
    "notifications": ("환자 알림", "글 내용 없이 종류와 상태만", {
        "id": "번호", "kind": "status · reply · aftercare · reminder", "status": "바뀐 상태 또는 48h·24h·2h", "read_at": "읽은 때"}),
    "chat_sessions": ("챗봇 대화", "마지막 대화 30일 뒤 삭제", {
        "id": "대화 번호", "lang": "대화 언어", "title": "제목 (개인정보 가림)", "state": "체류 형태·요청서 초안 등", "last_message_at": "마지막 대화 때"}),
    "chat_messages": ("챗봇 메시지", "개인정보를 가린 글만 저장", {
        "id": "번호", "session_id": "챗봇 대화", "role": "user · assistant", "content": "글 (개인정보 가림)", "refused": "고정 문구로 답했는지"}),
    "tenants": ("입점 병원 계정", "병원 1곳에 계정 1개", {
        "id": "계정 번호", "display_name": "화면에 보이는 이름", "registration_no": "유치의료기관 등록번호", "requests_enabled": "예약 요청 받기", "aftercare_enabled": "사후관리 받기",
        "joined_at": "입점한 때", "status": "pending · approved · rejected · suspended", "reject_reason": "반려 사유 코드", "reviewed_at": "승인·반려한 때", "plan": "basic · premium",
        "requested_plan": "희망 등급", "premium_start": "프리미엄 시작일", "premium_end": "프리미엄 끝나는 날", "premium_paid": "연회비 확인 (기록만)",
        "direct_languages": "직원이 응대하는 언어", "interpret_languages": "통역으로 지원하는 언어"}),
    "staff_users": ("병원 직원", "자기 병원 데이터만 봄", {
        "id": "직원 번호", "email": "이메일 (소문자)", "role": "owner · staff", "disabled_at": "사용을 막은 때", "last_login_at": "마지막 로그인"}),
    "booking_requests": ("예약 요청서", "환자가 병원 1곳에 보낸 요청", {
        "id": "요청서 번호", "patient_id": "환자 (탈퇴하면 비움)", "status": "상태 9가지 (아래 그림)", "lang": "상담 언어", "nationality": "국적 (2자리)", "contact_method": "연락 방법",
        "preferred_slots": "희망 일시 1~3개 (UTC)", "department_code": "진료과 코드", "treatment": "관심 진료항목 코드", "visa_needed": "비자 서류 필요 여부",
        "message_original": "환자가 쓴 글", "message_translated": "한국어 번역", "health_info": "건강정보 (동의 필요)", "patient_timezone": "환자 시간대", "channel": "들어온 경로 코드",
        "confirmed_slot": "제안·확정된 시간", "paid_amount": "결제 확인 금액 (원)", "paid_method": "card · cash · transfer · other"}),
    "booking_events": ("예약 상태 이력", "상태가 바뀔 때마다 1행", {
        "id": "번호", "from_status": "바뀌기 전 상태", "to_status": "바뀐 뒤 상태", "actor_type": "patient · staff · system", "actor_id": "바꾼 사람 번호",
        "proposed_slot": "제안한 시간", "reason": "취소·거절 사유 코드"}),
    "booking_questions": ("방문 전 질문", "환자가 병원에 묻는 글", {"id": "번호", "text_original": "환자가 쓴 글", "text_translated": "한국어 번역"}),
    "replies": ("병원 답장", "직원이 보낸 것만 환자에게 보임", {
        "id": "답장 번호", "kind": "template · free", "text_ko": "한국어 글", "text_translated": "환자 언어 번역", "ai_draft": "AI 초안에서 시작했는지", "approved_by": "보낸 직원",
        "sent_at": "보낸 때 (비면 초안)"}),
    "satisfaction": ("방문 만족도", "병원 내부용, 요청서당 1번", {"id": "번호", "score": "별점 1~5", "tags": "고른 이유 코드"}),
    "aftercare_threads": ("사후관리 대화", "요청서 1건에 대화 1개", {
        "id": "대화 번호", "status": "new · in_progress · resolved", "tags": "키워드", "summary": "AI 요약", "last_message_at": "마지막 메시지 때", "resolved_at": "해결한 때"}),
    "aftercare_messages": ("사후관리 메시지", "해당 병원 직원과 환자만 봄", {
        "id": "번호", "thread_id": "사후관리 대화", "sender": "patient · staff", "staff_id": "보낸 직원", "text_original": "보낸 사람이 쓴 글", "text_translated": "받는 사람 언어 번역",
        "has_photo": "사진 있음", "attachments": "사진·영상 경로 목록"}),
    "staff_notifications": ("병원 알림", "병원 화면을 바로 새로 고침", {
        "id": "번호", "kind": "request · status · question · aftercare", "status": "환자가 바꾼 상태"}),
    "manual_bookings": ("수기 예약", "전화·방문 접수. 수수료와 무관", {
        "id": "예약 번호", "slot": "예약 시간 (UTC)", "name": "호칭 (실명 대신)", "treatment": "진료 내용", "memo": "메모", "status": "confirmed · visited · no_show · cancelled"}),
    "promo_links": ("홍보 링크", "지금은 링크 저장까지만", {"id": "번호", "name": "링크 이름", "code": "링크 코드", "disabled_at": "끈 때"}),
    "audit_logs": ("열람 기록", "직원이 무엇을 봤는지 (내용 제외)", {"id": "번호", "actor": "직원 번호", "action": "한 일 (예: booking.view)", "ref": "대상 (종류:번호)"}),
    "admin_logs": ("관리자 변경 기록", "승인·등급 변경·메모", {"id": "번호", "action": "approve · reject · update · memo", "detail": "바뀐 값 또는 메모"}),
    "exchange_rates": ("환율", "하루 1번 갱신", {
        "currency": "통화 코드", "rate": "1원의 외화 값", "base_date": "한국은행 기준일", "applied_on": "안내하는 날", "fetched_at": "받은 때"}),
    "site_visits": ("사이트 방문", "관리자 화면의 접속자 수", {"id": "번호", "day": "한국 날짜"}),
    "translation_attempts": ("번역 재시도 기록", "실패한 번역만 기록", {
        "id": "번호", "source": "글이 있는 테이블", "row_id": "그 테이블의 번호", "attempts": "시도한 횟수", "last_tried_at": "마지막 시도"}),
}

# API: (묶음, [(메서드, 경로, 하는 일, 응답)])
APIS = [
    ("인증", "auth", [
        ("POST", "/auth/patient/signup", "환자 회원가입", "토큰"), ("POST", "/auth/patient/login", "환자·관리자 로그인", "토큰"),
        ("POST", "/auth/patient/logout", "로그아웃 (토큰 바로 막힘)", "없음"), ("POST", "/auth/staff/signup", "병원 입점 신청", "토큰"), ("POST", "/auth/staff/login", "병원 직원 로그인", "토큰")]),
    ("내 정보", "patient", [
        ("GET", "/me", "내 정보 보기", "환자 정보"), ("PATCH", "/me", "이름·언어·시간대 바꾸기", "환자 정보"), ("PUT", "/me/residency", "체류 형태 다시 답하기", "환자 정보"),
        ("DELETE", "/me", "탈퇴", "없음")]),
    ("병원 정보·환율", "hospital", [
        ("GET", "/hospitals", "등록 병원 목록·필터", "병원 목록"), ("GET", "/hospitals/{hospital_id}", "병원 상세·진료시간·출처", "병원 상세"),
        ("GET", "/tenant/language-support", "병원별 응대·통역 언어", "언어 목록"), ("GET", "/exchange-rates", "오늘 환율", "환율"),
        ("POST", "/hospitals/page-views", "병원 페이지 조회·클릭 기록", "없음"), ("POST", "/site-visits", "사이트 방문 기록 (하루 1번)", "없음")]),
    ("챗봇", "chatbot", [
        ("POST", "/chatbot/ask", "질문하고 답 받기", "답 글 + 카드"), ("POST", "/chatbot/ask/stream", "질문하고 답을 조금씩 받기", "NDJSON 흐름"),
        ("GET", "/chatbot/sessions", "지난 대화 목록", "대화 목록"), ("GET", "/chatbot/sessions/{session_id}", "지난 대화 보기", "메시지 목록"),
        ("DELETE", "/chatbot/sessions/{session_id}", "대화 삭제", "없음"), ("POST", "/chatbot/sessions/{session_id}/booking-sent", "예약 신청 완료 안내 남기기", "메시지 1건")]),
    ("예약 (환자)", "booking", [
        ("POST", "/hospitals/{hospital_id}/booking-requests", "예약 요청 보내기", "예약 1건"), ("GET", "/me/booking-requests", "내 예약 목록", "예약 목록"),
        ("GET", "/me/booking-requests/{request_id}", "내 예약 보기", "예약 1건"), ("POST", "/me/booking-requests/{request_id}/accept", "병원이 제안한 시간 수락", "예약 1건"),
        ("POST", "/me/booking-requests/{request_id}/cancel", "예약 취소", "예약 1건"), ("POST", "/me/booking-requests/{request_id}/questions", "방문 전 질문 보내기", "예약 1건"),
        ("POST", "/me/booking-requests/{request_id}/satisfaction", "방문 만족도 남기기 (1번)", "예약 1건")]),
    ("사후관리 (환자)", "aftercare", [
        ("GET", "/me/aftercare", "내 사후관리 대화 목록", "대화 목록"), ("GET", "/me/booking-requests/{request_id}/aftercare", "사후관리 대화 보기", "대화 1건"),
        ("POST", "/me/booking-requests/{request_id}/aftercare/messages", "메시지 보내기", "대화 1건"), ("POST", "/me/booking-requests/{request_id}/aftercare/uploads", "사진·영상 올릴 주소 받기", "업로드 주소")]),
    ("알림", "notification", [
        ("GET", "/me/notifications", "내 알림 (최근 50개)", "알림 목록"), ("POST", "/me/notifications/read", "읽음으로 바꾸기", "바뀐 개수"),
        ("POST", "/me/notifications/realtime-token", "환자 실시간 알림 토큰", "토큰 (1시간)"), ("POST", "/tenant/notifications/realtime-token", "병원 실시간 알림 토큰", "토큰 (1시간)"),
        ("GET", "/me/push/key", "웹 푸시 공개 키", "공개 키"), ("POST", "/me/push/subscriptions", "웹 푸시 켜기", "없음"), ("DELETE", "/me/push/subscriptions", "웹 푸시 끄기", "없음")]),
    ("예약 (병원)", "tenant", [
        ("GET", "/tenant/booking-requests", "받은 요청 목록", "요청 목록"), ("GET", "/tenant/booking-requests/{request_id}", "요청 보기", "요청 1건"),
        ("POST", "/tenant/booking-requests/{request_id}/{action}", "확정·제안·거절·방문·결제 처리", "요청 1건"), ("POST", "/tenant/booking-requests/{request_id}/replies", "상담 답장 보내기", "답장 1건"),
        ("POST", "/tenant/booking-requests/{request_id}/reply-draft", "AI 답장 초안 (저장 안 함)", "초안 글"), ("POST", "/tenant/translations/retry", "빠진 번역 다시 하기", "처리 개수"),
        ("GET", "/tenant/manual-bookings", "수기 예약 목록", "수기 예약 목록"), ("POST", "/tenant/manual-bookings", "수기 예약 추가", "수기 예약"),
        ("PATCH", "/tenant/manual-bookings/{booking_id}", "수기 예약 고치기", "수기 예약"), ("DELETE", "/tenant/manual-bookings/{booking_id}", "수기 예약 삭제", "없음")]),
    ("사후관리 (병원)", "tenant", [
        ("GET", "/tenant/aftercare", "대화 목록", "대화 목록"), ("GET", "/tenant/aftercare/{thread_id}", "대화 보기", "대화 1건"), ("PATCH", "/tenant/aftercare/{thread_id}", "처리 상태·키워드 바꾸기", "대화 1건"),
        ("POST", "/tenant/aftercare/{thread_id}/messages", "답장 보내기", "대화 1건"), ("POST", "/tenant/aftercare/{thread_id}/summary", "AI 요약·키워드", "대화 1건")]),
    ("병원 통계", "tenant", [
        ("GET", "/tenant/analytics/summary", "기간 성과 요약", "지표"), ("GET", "/tenant/analytics/series", "그래프용 기간별 숫자", "구간별 지표"), ("GET", "/tenant/analytics/inflow", "언어·진료항목별 관심", "지표"),
        ("GET", "/tenant/analytics/booking", "첫 답변 시간·취소 사유", "지표"), ("GET", "/tenant/analytics/aftercare", "키워드·첫 답변 시간", "지표"),
        ("GET", "/tenant/analytics/revenue", "월별 결제 확인 금액", "월별 금액"), ("GET", "/tenant/analytics/share", "전체 이용자 중 우리 병원 비율", "비율")]),
    ("병원 설정·기록", "tenant", [
        ("GET", "/tenant/me", "우리 병원 계정 보기", "병원 계정"), ("PATCH", "/tenant/me", "사후관리·응대 언어 설정", "병원 계정"), ("POST", "/tenant/me/plan-request", "회원 등급 변경 요청", "병원 계정"),
        ("DELETE", "/tenant/me/plan-request", "등급 변경 요청 취소", "병원 계정"), ("GET", "/tenant/promo-links", "홍보 링크 목록", "링크 목록"), ("POST", "/tenant/promo-links", "홍보 링크 만들기", "링크 1건"),
        ("POST", "/tenant/promo-links/{link_id}/disable", "홍보 링크 끄기", "링크 1건"), ("GET", "/tenant/audit-logs", "열람 기록 보기", "기록 목록")]),
    ("관리자", "admin", [
        ("GET", "/admin/summary", "새 회원·접속자 수", "숫자 3개"), ("GET", "/admin/tenants", "입점 병원·월 정산 목록", "병원 목록"), ("POST", "/admin/tenants/{tenant_id}/approve", "입점 승인", "병원 1곳"),
        ("POST", "/admin/tenants/{tenant_id}/reject", "입점 반려", "병원 1곳"), ("PATCH", "/admin/tenants/{tenant_id}", "등급·기간·상태 바꾸기", "병원 1곳"),
        ("POST", "/admin/tenants/{tenant_id}/plan-request/{decision}", "등급 변경 수락·거절", "병원 1곳"), ("GET", "/admin/tenants/{tenant_id}/settlement", "월 정산 건별 내역", "정산 내역"),
        ("GET", "/admin/tenants/{tenant_id}/logs", "변경 기록 보기", "기록 목록"), ("POST", "/admin/tenants/{tenant_id}/memo", "메모 남기기", "없음")]),
    ("시스템", "internal", [
        ("GET", "/health", "서버 상태 확인", "ok"), ("GET/POST", "/internal/purge", "오래된 대화·파일 삭제 (매일)", "지운 개수"), ("GET/POST", "/internal/reminders", "방문 전 알림 (1시간마다)", "보낸 개수"),
        ("GET/POST", "/internal/translations", "실패한 번역 다시 (1시간마다)", "처리 개수")]),
]
