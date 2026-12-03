# 원스톱 시나리오 (서비스 층 경유) — 2026-12-03 deepseek

확인 항목 통과 12 / 12
> 사용한 모델: [('openrouter', 'deepseek/deepseek-v4.1-flash-1017')]. 가상 데이터. 대화는 저장소의 텍스트만으로 이어 감. 제출은 기존 예약 요청 API 호출을 코드가 대신함

턴별 (초 / LLM 호출): [('scar', 4.5, 2), ('recommend', 3.8, 2), ('residency', 5.6, 3), ('book', 6.1, 2), ('nationality', 6.0, 2), ('visa', 3.7, 2), ('status1', 3.7, 2), ('status2', 1.6, 2)] · 합계 호출 17회, 입력 토큰 101269

| 결과 | 확인 항목 | 메모 |
|---|---|---|
| O | 1. 병원 목록·추천 카드가 나왔다 | {'scar': ['hospital_list'], 'recommend': [], 'residency': ['hospital_suggestions'], 'book': ['booking_form'], 'nationality': ['booking_form'], 'visa': ['booking_draft']} |
| O | 2. 체류 형태는 사용자가 말한 뒤에만 저장됐다 | {'scar': None, 'recommend': None, 'residency': 'short_term', 'book': 'short_term', 'nationality': 'short_term', 'visa': 'short_term'} |
| O | 3. 요청서 초안 카드가 나왔다 | {'scar': ['hospital_list'], 'recommend': [], 'residency': ['hospital_suggestions'], 'book': ['booking_form'], 'nationality': ['booking_form'], 'visa': ['booking_draft']} |
| O | 4. 챗봇은 제출하지 않았다 (내 요청 0건) |  |
| O | 5. 저장소에는 사용자·챗봇 텍스트만 있다 | 12개 |
| O | 6. 초안이 사용자 말과 맞다 (첫 번째 병원, 12/4 10:00, 대만, 비자 도움 없음) | 병원=9002(첫 번째=9002) request={'department_code': 'dermatology', 'preferred_slots': ['2026-12-04T01:00:00Z'], 'lang': 'en', 'nationality': 'TW', 'visa_needed': False} |
| O | 7. 동의가 모자라면 같은 API가 거절한다 | consent.required |
| O | 8. 같은 API로 제출하면 pending 요청이 생긴다 | demo-bk-new-001 |
| O | 9. 다음 대화에서 제출을 알아보고 초안을 닫았다 (pending으로 답함) | 초안 남음=False, 상태 카드=['pending'], 답변에 pending=True |
| O | 10. 병원 확정 후 상태 질문에 confirmed로 답했다 | ['confirmed'] |
| O | 11. 서버에 저장된 초안에 health_info·inquiry가 없다 (화면 카드의 request.message에는 문의 내용이 있다) | 저장된 초안 1번, 허용 밖 키=[], 카드 message(문의) 있음=True |
| O | 12. 다른 계정의 세션 접근(이어 쓰기·삭제)은 거절되고 내 세션은 남는다 | ['ask=404 not_found', 'delete=404 not_found'], 내 세션 남음=True |

## 대화 기록

**사용자:** I have acne scars and want treatment in Suseong-gu. I only speak English.

- 카드: ['hospital_list']
- 저장된 상태: 체류 형태=None, 초안 있음=False, 보여 준 병원=[9001, 9002]

**챗봇:** Acne scars are usually handled by dermatology (and sometimes plastic surgery) — a doctor decides the actual treatment at the consultation.

Two registered clinics in Suseong-gu with English-speaking staff:

1. **Demo Dermatology Clinic A** (가상피부과의원 A) — staff speak English, AI translation chat available
2. **Demo Dermatology Clinic B** (가상피부과의원 B) — staff speak English and Chinese, AI translation chat available

Would you like to send a consultation request to one of them?

**사용자:** Please recommend one for me. I'd like to go on December 4th.

- 카드: []
- 저장된 상태: 체류 형태=None, 초안 있음=False, 보여 준 병원=[9001, 9002]

**챗봇:** Before I suggest one: are you visiting Korea short-term, or do you live in Korea (alien registration or NHIS)?

**사용자:** I'm just visiting Korea for a week.

- 카드: ['hospital_suggestions']
- 저장된 상태: 체류 형태=short_term, 초안 있음=False, 보여 준 병원=[9002, 9001]

**챗봇:** Based on your conditions (English-speaking staff, Suseong-gu, December 4th), here are the suggestions:

1. **Demo Dermatology Clinic B** (가상피부과의원 B) — staff speak English, has consultation slots on 2026-12-04, in Suseong-gu
2. **Demo Dermatology Clinic A** (가상피부과의원 A) — staff speak English, in Suseong-gu

These are matched only on your stated conditions, not on medical quality — MediDaegu is a registered patient facilitator and may receive a referral fee, which doesn't affect the order. The final choice is yours.

Would you like me to start a consultation request with Clinic B?

**사용자:** Let's book the first one on December 4 at 10:00. I want to ask about scar laser options.

- 카드: ['booking_form']
- 저장된 상태: 체류 형태=short_term, 초안 있음=False, 보여 준 병원=[9002, 9001]

**챗봇:** Your December 4, 10:00 slot and the scar laser question are noted for Demo Dermatology Clinic B. You can pick the remaining details (consultation language, nationality, visa paperwork help) on the card below, then check everything and send it yourself on the booking form.

**사용자:** I'm from Taiwan.

- 카드: ['booking_form']
- 저장된 상태: 체류 형태=short_term, 초안 있음=False, 보여 준 병원=[9002, 9001]

**챗봇:** Noted — Taiwan and English for the consultation. One thing left: do you want the hospital's help with visa paperwork? You can answer here or pick it on the card below, then check the details and send the request yourself on the booking form.

**사용자:** No, I don't need help with a visa.

- 카드: ['booking_draft']
- 저장된 상태: 체류 형태=short_term, 초안 있음=True, 보여 준 병원=[9002, 9001]

**챗봇:** Thanks — noted that you don't need visa help. Your draft for Demo Dermatology Clinic B is ready: December 4 at 10:00, English consultation, Taiwan, acne scar laser question. Please check it on the card, tick the two consents, and press send — the hospital confirms afterwards.

**[프론트가 기존 예약 요청 API로 제출]** 동의=['privacy', 'overseas_transfer'] → demo-bk-new-001 (pending)

**사용자:** Did my request go through?

- 카드: ['booking_list']
- 저장된 상태: 체류 형태=short_term, 초안 있음=False, 보여 준 병원=[9002, 9001]

**챗봇:** Yes — your request to Demo Dermatology Clinic B for December 4 at 10:00 was sent and is now pending. The hospital will confirm, decline, or propose another time, and you can check the status here anytime.

**[병원 직원이 대시보드에서 확정]**

**사용자:** Any update from the hospital?

- 카드: ['booking_list']
- 저장된 상태: 체류 형태=short_term, 초안 있음=False, 보여 준 병원=[9002, 9001]

**챗봇:** Good news — Demo Dermatology Clinic B has confirmed your appointment for December 4 at 10:00.

