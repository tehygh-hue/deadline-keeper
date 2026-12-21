# AIFactory 제출 안내 — 2026 LangChain Personal Agent Hackathon

- 대회 페이지: https://aifactory.space/ko/competitions/9326
- 제출 페이지: https://aifactory.space/ko/competitions/9326/submission
- 제출 마감: **2026-12-22 20:00 KST** (연장됨)
- 상금: LangSmith 크레딧 총 $6,000 (1등 $3,000, 2등 $2,000, 3등 $1,000)
- 공개 저장소: https://github.com/tehygh-hue/deadline-keeper

## 제출 구조 (2026-12-21 확인)

- 파일 업로드 1칸: ZIP 또는 PDF, 100MB 이하
- 메모: 선택, 최대 500자 (본인에게만 보임)
- 마감 전까지 재제출 가능

## 제출물

| 요건 | 산출물 |
| --- | --- |
| 10쪽 설명서 | `docs/writeup-10p.md` · `docs/writeup-10p.pdf` (정확히 10쪽) |
| 3분 이내 영상 | `docs/demo-video.mp4` (1분 46초, 한국어 내레이션·자막) |
| 소스 + README + 예제 데이터 + 실행 방법 | 이 저장소 · `README.md` · `data/` |
| 핵심 실행 기록 5건 이상 | `docs/execution-records.md` (9건) · `runs/` 추적 로그 |

작품명: 마감지기 (Deadline Keeper) · 팀명: 이용균

재현: `pip install -r requirements.txt` 후 `python -m deadline_keeper.cli demo`
(API 키 불필요, replay 모드)
