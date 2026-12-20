# 마감지기 (Deadline Keeper)

**매번 묻지 않아도 알아서 마감을 지키는, 말할 때만 말하는 개인 비서.**
LangChain Deep Agents로 만든 1인 사업자용 기회(공모전·해커톤·바운티) 감시 에이전트.

- 2026 LangChain Personal Agent Hackathon 출품작 (팀명: 이용균, 제출 마감 2026-12-22 20:00 KST)
- 공개 저장소: https://github.com/tehygh-hue/deadline-keeper
- 고정 커밋: 03c3c9f5bd6415c1cc40e66d58f1a79d00c430cb (이 패키지는 해당 커밋에 문서 표기 정정을 반영한 제출본)
- 실행 모드: 키 없이 재현 가능한 **replay** 모드 / 실제 LLM **live** 모드 (같은 도구·같은 게이트)

---

## 1. 무엇을 줄이는가

혼자 사업하는 사람은 공모전·해커톤·바운티 공고를 하루에도 십수 개 본다.
문제는 정보가 아니라 **선별과 마감**이다. 8할은 자격이 안 되거나, 이미 마감됐거나, 어제 본 그 공고다.
그래서 진짜로 쓸 수 있는 공고 하나를 놓치고, 볼 필요 없는 공고에 시간을 쓴다.

마감지기는 이렇게 동작한다.

- 저장해 둔 공고 페이지가 바뀌면(파일 도착) **원문과 이전 상태를 먼저 읽는다.**
- 자격·마감·상금·공수·중복을 규칙 게이트로 판정한다.
- **개입할 이유가 없으면 아무것도 만들지 않는다.** 중복·자격 미달·이미 마감·처리 완료 건은 조용히 넘긴다.
- 움직일 건이면 **바로 쓸 수 있는 브리핑 카드**를 만든다(결론 한 줄, 자격 표, 바뀐 점, 다음 단계, 근거).
- 외부로 나가는 일(가입·발송·제출)은 **승인 대기열**에만 올린다. 거절되면 그 뒤로는 손대지 않는다.
- 모든 판단(행동·침묵·보류)은 기록으로 남는다.

## 2. 30초 실행

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

python -m deadline_keeper.cli demo      # 시나리오 9개 연속 재생
cat outbox/briefings/*.md               # 생성된 브리핑 카드
cat outbox/decisions.jsonl              # 행동/침묵/보류 기록
ls runs/                                # 입력→도구호출→근거→최종행동 추적
```

이벤트 하나만 처리:

```bash
python -m deadline_keeper.cli run data/events/01_new_dacon.json
python -m deadline_keeper.cli status
python -m deadline_keeper.cli reset     # 상태·출력·기록 초기화
```

실제 LLM으로 돌리려면:

```bash
export OPENAI_API_KEY=sk-...            # langchain-openai 필요
export DK_MODEL=gpt-4.1-mini
python -m deadline_keeper.cli demo
```

## 3. 시나리오 9개 (제출용 핵심 실행 기록)

| # | 이벤트 | 게이트 판정 | 보여 주는 것 |
| --- | --- | --- | --- |
| 1 | 새 공고 도착 (데이콘 HUMAN IN THE LOOP) | **act** | 문제→브리핑 카드→승인 대기까지 한 번에 |
| 2 | 같은 공고 다시 저장 | silent · duplicate | 중복에 개입하지 않음 |
| 3 | Codegeist 최초 확인 | act | 큰 상금·영문 조건을 자격 표로 정리 |
| 4 | 같은 공고 마감일 변경(12-23 → 12-20) | **act + 변경점** | 정정 장면: 바뀐 값만 짚어 알림 |
| 5 | 학생 전용·팀 필수 공모전 | silent · ineligible | 자격 미달은 추천하지 않음 |
| 6 | 정원 마감된 공고 | silent · resolved | 해결/종료 건에 개입하지 않음 |
| 7 | 해커톤(마감 D-4) | act → 승인 요청 | 외부 행동은 승인 대기 |
| 8 | 승인 거절 후 같은 공고 재판정 | silent · approval_rejected | 거절이 이후 행동에 반영됨 |
| 9 | 상금 기준선을 200만원으로 올린 뒤 재판정 | silent · below_threshold | 선호가 바뀌면 행동이 달라짐 |

실행마다 `runs/<시각>-<시나리오>/trace.jsonl`(입력, 도구 호출, 도구 결과, 최종 메시지)과 `meta.json`(모델 모드·소요 시간)이 남는다.
`docs/execution-records.md`에 9건 요약이 있다.

## 4. 구조

```
data/events/*.json          수신 이벤트 (파일 도착·내용 변경·선호 변경)
data/sources/*.md           공고 원문 스냅샷 (front-matter + 근거 본문)
data/profile.json           사용자 정의: 거주지·1인 팀·상금 기준선·금지 조건
deadline_keeper/policy.py   판정 게이트(규칙). LLM 제안을 확정/거부하는 곳
deadline_keeper/tools.py    읽기·판정·결과물·승인·기록 도구 8종
deadline_keeper/models.py   live 모델 / replay 모델, 브리핑 문안 조립
deadline_keeper/agent.py    Deep Agents 조립 + 시스템 프롬프트
deadline_keeper/trace.py    실행 기록
deadline_keeper/cli.py      run / demo / approve / reject / reset / status
state/state.json            마지막 스냅샷 해시·판정·승인 결과 (다음 실행의 비교 기준)
outbox/                     briefings/ · approvals/ · decisions.jsonl
```

## 5. 판단은 누가 하는가 (중요)

이 저장소는 **"LLM이 제안하고, 규칙이 결정한다"** 구조를 택했다.

- Deep Agents는 ①무엇을 먼저 확인할지 ②브리핑을 어떻게 쓸지 ③언제 말을 멈출지를 맡는다.
- `run_gate`가 최종 판정을 낸다. 모델이 `act`를 임의로 만들 수 없다(게이트가 `silent`면 브리핑 도구를 부르지 않는다).
- 이렇게 해야 ①같은 입력에 같은 판단(재현 가능) ②판단 근거를 사람이 검토 가능 ③모델이 환각으로 "마감 지났는데 지원하세요"를 말하는 사고를 막을 수 있다.

`replay` 모드는 API 키 없이 심사위원이 그대로 돌려 볼 수 있도록 만든 결정론 모델이다.
고정 대본을 읽는 것이 아니라 앞선 도구 결과를 보고 다음 확인 단계를 고른다.
브리핑 문안은 게이트 근거로 조립되며, `live` 모드에서는 같은 입력으로 실제 모델이 문안을 쓴다.
**어느 모드로 돌았는지는 `runs/*/meta.json`의 `model_mode`에 남는다.**

## 6. 정직하게 밝히는 구현 범위

- 공고 **원문 수집(크롤링)은 구현 범위 밖**이다. 이벤트는 "저장된 페이지가 inbox에 들어옴"으로 재생한다
  (대회 규칙이 로컬 이벤트 재생을 실시간 연동과 동등하게 인정).
- 스냅샷 front-matter의 수치는 2026-12-17에 대회 공식 페이지에서 사람이 확인해 고정했다.
  실서비스에서는 모델이 원문에서 추출하고 같은 게이트로 검증한다.
- `data/sources/student-ai-service-2027.md`는 자격 미달 장면을 보여 주기 위한 **가상 데이터**다(문서에 표시).
- 상금 비교는 1등 상금 기준, USD는 고정 환율 1,350원(`policy.USD_KRW`)으로 환산한다.
- LangSmith 연결은 선택이다. 이 저장소는 자체 `trace.jsonl`로 같은 추적(입력·근거·도구호출·최종행동)을 남긴다.

## 7. 테스트

```bash
python -m pytest tests/ -q      # 게이트 규칙 8건
```

## 8. 라이선스

MIT. 예시 데이터의 공고 정보는 각 주최 공개 페이지에서 확인한 사실이며, 상표는 각 소유자에게 있다.
