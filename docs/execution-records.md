# 핵심 실행 기록 — 마감지기 (Deadline Keeper)

`python -m deadline_keeper.cli demo` 1회 실행으로 생성된 기록이다.
각 항목은 입력 → 도구 호출 → 근거 → 최종 행동/보류 사유를 `runs/<폴더>/trace.jsonl`에 그대로 남긴다.

| # | 시나리오 | 판정 | 도구 호출 순서 | 최종 메시지 | 기록 폴더 |
| --- | --- | --- | --- | --- | --- |
| 1 | 01_new_dacon | act | read_event → read_source → read_state → run_gate → write_briefing → request_approval → save_state → record_decision | 브리핑 준비 완료: 월간 해커톤 HUMAN IN THE LOOP (D-18) | `runs/20261220-235047-01_new_dacon` |
| 2 | 02_duplicate_dacon | silent · duplicate | read_event → read_source → read_state → run_gate → record_decision → save_state | 침묵: duplicate — 같은 내용을 이미 판단한 건 | `runs/20261220-235047-02_duplicate_dacon` |
| 3 | 03a_codegeist_initial | act | read_event → read_source → read_state → run_gate → write_briefing → request_approval → save_state → record_decision | 브리핑 준비 완료: Codegeist 2026 Build with context Ship with confidence (D-6) | `runs/20261220-235047-03a_codegeist_initial` |
| 4 | 03b_codegeist_revised | act | read_event → read_source → read_state → run_gate → write_briefing → request_approval → save_state → record_decision | 브리핑 준비 완료: Codegeist 2026 Build with context Ship with confidence (D-3) | `runs/20261220-235047-03b_codegeist_revised` |
| 5 | 04_student_only | silent · ineligible | read_event → read_source → read_state → run_gate → record_decision → save_state | 침묵: ineligible — 팀 규모 미달(내 팀 1인 / 허용 2~4인); 금지 조건 미달(재학생 → 재학생 증명서 제출 필수; 학생 → 재학생 증명서 제출 필수) | `runs/20261220-235047-04_student_only` |
| 6 | 05_closed_aladdinx | silent · resolved | read_event → read_source → read_state → run_gate → record_decision → save_state | 침묵: resolved — 모집 상태가 full로 바뀜 | `runs/20261220-235047-05_closed_aladdinx` |
| 7 | 06_approval_langchain | act | read_event → read_source → read_state → run_gate → write_briefing → request_approval → save_state → record_decision | 브리핑 준비 완료: 2026 LangChain Personal Agent Hackathon (D-5) | `runs/20261220-235047-06_approval_langchain` |
| 8 | 06b_after_rejection | silent · approval_rejected | read_event → read_source → read_state → run_gate → record_decision → save_state | 침묵: approval_rejected — 지난 승인이 거절되어 외부 행동을 보류 | `runs/20261220-235047-06b_after_rejection` |
| 9 | 07_profile_threshold | silent · below_threshold | read_event → read_source → read_state → run_gate → record_decision → save_state | 침묵: below_threshold — 상금 기준 미달(1등 600,000원 / 총 1,000,000원 / 내 기준선 2,000,000원) | `runs/20261220-235047-07_profile_threshold` |

## 결정 로그 (outbox/decisions.jsonl)

```
{"at": "2026-12-21T08:50:47.103377+09:00", "opportunity_id": "dacon-human-in-the-loop-2026", "verdict": "act", "reason": "eligible_new_or_changed", "note": "D-18, 상금 총 100만원 (1등 60만·2등 30만·3등 10만)"}
{"at": "2026-12-21T08:50:47.170398+09:00", "opportunity_id": "dacon-human-in-the-loop-2026", "verdict": "silent", "reason": "duplicate", "note": "같은 내용을 이미 판단한 건"}
{"at": "2026-12-21T08:50:47.270814+09:00", "opportunity_id": "codegeist-2026", "verdict": "act", "reason": "eligible_new_or_changed", "note": "D-6, 상금 총 $120,000 (1등 $15,000 x 3, 보너스 $1,500 x 24)"}
{"at": "2026-12-21T08:50:47.358728+09:00", "opportunity_id": "codegeist-2026", "verdict": "act", "reason": "eligible_new_or_changed", "note": "D-3, 상금 총 $120,000 (1등 $15,000 x 3, 보너스 $1,500 x 24)"}
{"at": "2026-12-21T08:50:47.434814+09:00", "opportunity_id": "student-ai-service-2027", "verdict": "silent", "reason": "ineligible", "note": "팀 규모 미달(내 팀 1인 / 허용 2~4인); 금지 조건 미달(재학생 → 재학생 증명서 제출 필수; 학생 → 재학생 증명서 제출 필수)"}
{"at": "2026-12-21T08:50:47.511901+09:00", "opportunity_id": "aladdinx-ai-startup-2026", "verdict": "silent", "reason": "resolved", "note": "모집 상태가 full로 바뀜"}
{"at": "2026-12-21T08:50:47.606503+09:00", "opportunity_id": "langchain-personal-agent-2026", "verdict": "act", "reason": "eligible_new_or_changed", "note": "D-5, 상금 LangSmith 크레딧 총 $6,000 (1등 $3,000, 2등 $2,000, 3등 $1,000)"}
{"at": "2026-12-20T23:50:47.615211", "opportunity_id": "langchain-personal-agent-2026", "verdict": "rejected", "reason": "approval_rejected", "note": "AIFactory 참가 신청·Luma 등록, 데모 영상 유튜브 업로드, 저장소 공개, 최종 제출 — 대표자 승인 필요"}
{"at": "2026-12-21T08:50:47.685263+09:00", "opportunity_id": "langchain-personal-agent-2026", "verdict": "silent", "reason": "approval_rejected", "note": "지난 승인이 거절되어 외부 행동을 보류"}
{"at": "2026-12-21T08:50:47.763101+09:00", "opportunity_id": "dacon-human-in-the-loop-2026", "verdict": "silent", "reason": "below_threshold", "note": "상금 기준 미달(1등 600,000원 / 총 1,000,000원 / 내 기준선 2,000,000원)"}
```

- 실행 건수: 9 / 모델 모드: replay
- 모드 설명: `replay` = API 키 없이 재현되는 결정론 모델, `live` = 실제 LLM
