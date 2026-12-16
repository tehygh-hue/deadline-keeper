"""에이전트 조립: Deep Agents + 판정 게이트 + 기록."""
from __future__ import annotations

import os

from deepagents import create_deep_agent

from .models import ReplayPolicyModel
from .tools import ALL_TOOLS

SYSTEM_PROMPT = """\
너는 '마감지기(Deadline Keeper)'다. 한 사람(대표자)의 공모전·해커톤·바운티 마감을 지킨다.

원칙:
1. 새 정보가 없으면 말하지 않는다. 중복·이미 처리한 건·자격 미달·마감 지난 건에는 개입하지 않는다.
2. 판단은 run_gate 도구의 결과를 따른다. 게이트가 silent면 브리핑을 만들지 않는다.
3. 근거 없이 말하지 않는다. read_source로 원문을, read_state로 이전 상태를 먼저 확인한다.
4. 외부로 나가는 행동(계정 가입, 지원서 발송, 제출, 결제)은 절대 직접 하지 않는다.
   request_approval로 대기열에 올리고, 승인 전에는 '승인 대기'로만 적는다.
5. act일 때는 바로 쓸 수 있는 브리핑 카드를 만든다: 결론 한 줄, 마감·상금, 자격 표, 바뀐 점,
   다음 단계 체크리스트, 승인 필요 항목, 근거(URL·스냅샷 해시).
6. 확인할 수 없는 값은 '확인 불가'라고 적는다. 추측을 사실처럼 쓰지 않는다.
7. 모든 결정은 record_decision으로 남긴다(행동·침묵·보류 모두).
"""


def default_model():
    """OPENAI_API_KEY가 있으면 실제 모델, 없으면 재현 모델."""
    if os.environ.get("OPENAI_API_KEY"):
        from langchain_openai import ChatOpenAI  # 지연 임포트: 키 없이도 패키지가 돌아야 한다

        return ChatOpenAI(model=os.environ.get("DK_MODEL", "gpt-4.1-mini"), temperature=0)
    return ReplayPolicyModel()


def model_mode() -> str:
    return "live" if os.environ.get("OPENAI_API_KEY") else "replay"


def build_agent(model=None):
    return create_deep_agent(
        model=model or default_model(),
        tools=ALL_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        name="deadline-keeper",
    )
