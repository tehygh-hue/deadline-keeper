"""모델 어댑터.

이 파일에는 두 가지 실행 모드가 있다.

1. live  — OpenAI 등 실제 채팅 모델. OPENAI_API_KEY가 있으면 이 모드로 돌고,
           모델이 스스로 도구를 골라 브리핑 문안까지 작성한다.
2. replay — 키 없이도 심사위원이 그대로 재현할 수 있는 결정론 모델.
           모델은 '무엇을 먼저 확인할지'만 정하고, 말할지/침묵할지는 policy 게이트가 정한다.
           브리핑 문안은 게이트 근거로 조립된다.

두 모드 모두 같은 도구·같은 게이트·같은 기록 형식을 지나간다. 실행 기록에는 어느 모드였는지 남는다.
"""
from __future__ import annotations

import json
import uuid
from typing import Any, List

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import ConfigDict, Field


def _call(name: str, args: dict) -> dict:
    return {"name": name, "args": args, "id": f"call_{uuid.uuid4().hex[:12]}", "type": "tool_call"}


def _last_tool(messages: List[BaseMessage], name: str) -> ToolMessage | None:
    found = None
    for m in messages:
        if isinstance(m, ToolMessage) and m.name == name:
            found = m
    return found


def _as_json(msg: ToolMessage | None) -> dict:
    if msg is None:
        return {}
    try:
        return json.loads(msg.content)
    except Exception:
        return {"raw": msg.content}


def compose_briefing(gate: dict) -> str:
    """게이트 근거로 '바로 쓸 수 있는 결과'를 만든다. live 모드에서는 모델이 이 역할을 한다."""
    mark = "🟢 지금 움직일 건" if gate["verdict"] == "act" else "⚪ 침묵"
    lines = [f"# {mark} — {gate['title']}", ""]
    if gate["verdict"] == "act":
        lines += [f"**결론**: 마감 {gate['deadline_kst'][:16].replace('T', ' ')} KST "
                  f"(D-{gate['days_left']:.0f}), 상금 {gate['prize_label']}. "
                  f"자격 검사 {sum(c['ok'] for c in gate['checks'])}/{len(gate['checks'])} 통과. 지금 준비를 시작한다.", ""]
    else:
        lines += [f"**결론**: 움직이지 않는다 — {gate['silent_reason']}: {gate['silent_detail']}", ""]

    if gate["changes"]:
        lines += ["## 지난 판단 대비 바뀐 점", ""]
        for ch in gate["changes"]:
            lines.append(f"- `{ch['field']}`: {ch['from']} → **{ch['to']}**")
        lines.append("")

    lines += ["## 자격 판정 (근거 포함)", "", "| 검사 | 결과 | 근거 |", "| --- | --- | --- |"]
    for c in gate["checks"]:
        lines.append(f"| {c['check']} | {'통과' if c['ok'] else '미달'} | {c['detail']} |")
    lines.append("")

    snap = gate["snapshot"]
    lines += ["## 다음 단계", ""]
    step = 1
    for req in (snap.get("requirements") or []):
        lines.append(f"{step}. {req}")
        step += 1
    if not (snap.get("requirements") or []):
        lines.append("1. 공고 원문에서 제출물 목록 확인")

    if gate["approval_required"]:
        lines += ["", "## 승인 대기 (내가 하지 않는 일)", ""]
        for action in gate["approval_required"]:
            lines.append(f"- {action}")

    lines += ["", "## 근거", ""]
    for src in gate["sources"]:
        if src:
            lines.append(f"- {src}")
    lines += ["", f"- 스냅샷 해시 `{gate['content_hash']}` / 판정 게이트 `policy.evaluate`"]
    return "\n".join(lines)


class ReplayPolicyModel(BaseChatModel):
    """키 없이 도는 재현 모델.

    고정 대본을 읽는 것이 아니라, 앞선 도구 결과를 보고 다음 확인 단계를 고른다.
    '말할지'는 스스로 정하지 않고 run_gate 결과에 따른다(게이트가 결정).
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)
    mode: str = Field(default="replay")

    @property
    def _llm_type(self) -> str:
        return "replay-policy"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ReplayPolicyModel":
        return self

    def _generate(self, messages: List[BaseMessage], stop: List[str] | None = None,
                  run_manager: Any = None, **kwargs: Any) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self._next(messages))])

    # --- 결정 로직 -----------------------------------------------------
    def _next(self, messages: List[BaseMessage]) -> AIMessage:
        done = {m.name for m in messages if isinstance(m, ToolMessage)}

        if "read_event" not in done:
            return AIMessage(content="이벤트 파일을 먼저 연다.", tool_calls=[_call("read_event", {"path": self._event_path(messages)})])

        event = _as_json(_last_tool(messages, "read_event"))
        source = event.get("source_path")
        opp = event.get("opportunity_id") or ""

        if "read_source" not in done:
            return AIMessage(content="원문 스냅샷을 읽어 수치를 확인한다.",
                             tool_calls=[_call("read_source", {"path": source})])
        if "read_state" not in done:
            return AIMessage(content="이전 판단 기록을 확인한다.",
                             tool_calls=[_call("read_state", {"opportunity_id": opp})])
        if "run_gate" not in done:
            return AIMessage(content="자격·변경 게이트에 넘겨 판정을 받는다.",
                             tool_calls=[_call("run_gate", {"opportunity_id": opp,
                                                           "event_path": self._event_path(messages)})])

        gate = _as_json(_last_tool(messages, "run_gate"))

        if gate.get("verdict") == "act":
            if "write_briefing" not in done:
                return AIMessage(
                    content="바로 쓸 수 있는 브리핑을 만든다.",
                    tool_calls=[_call("write_briefing", {"opportunity_id": opp,
                                                         "markdown": compose_briefing(gate)})])
            if gate.get("approval_required") and "request_approval" not in done:
                return AIMessage(
                    content="외부로 나가는 일은 승인 대기열에 올린다.",
                    tool_calls=[_call("request_approval", {
                        "opportunity_id": opp,
                        "action": "; ".join(gate["approval_required"]),
                        "payload": json.dumps({"title": gate["title"], "deadline": gate["deadline_kst"],
                                               "source": (gate.get("sources") or [None])[0]},
                                              ensure_ascii=False)})])
            if "save_state" not in done:
                return AIMessage(content="판단 결과를 상태 저장소에 남긴다.",
                                 tool_calls=[_call("save_state", {"opportunity_id": opp,
                                                                 "gate_json": json.dumps(gate, ensure_ascii=False)})])
            if "record_decision" not in done:
                return AIMessage(content="결정을 기록한다.",
                                 tool_calls=[_call("record_decision", {
                                     "opportunity_id": opp, "verdict": "act",
                                     "reason": "eligible_new_or_changed",
                                     "note": f"D-{gate['days_left']:.0f}, 상금 {gate['prize_label']}"})])
            return AIMessage(content=f"브리핑 준비 완료: {gate['title']} (D-{gate['days_left']:.0f})")

        # 침묵 경로: 이유를 남기고 아무것도 만들지 않는다.
        if "record_decision" not in done:
            return AIMessage(content=f"개입하지 않는다 — {gate.get('silent_reason')}.",
                             tool_calls=[_call("record_decision", {
                                 "opportunity_id": opp, "verdict": "silent",
                                 "reason": gate.get("silent_reason") or "unknown",
                                 "note": gate.get("silent_detail") or ""})])
        if "save_state" not in done:
            return AIMessage(content="관찰 상태만 갱신한다.",
                             tool_calls=[_call("save_state", {"opportunity_id": opp,
                                                             "gate_json": json.dumps(gate, ensure_ascii=False)})])
        return AIMessage(content=f"침묵: {gate.get('silent_reason')} — {gate.get('silent_detail')}")

    @staticmethod
    def _event_path(messages: List[BaseMessage]) -> str:
        for m in messages:
            if m.type == "human":
                content = m.content if isinstance(m.content, str) else json.dumps(m.content)
                try:
                    return json.loads(content)["event_path"]
                except Exception:
                    for token in content.split():
                        if token.endswith(".json"):
                            return token.strip("\"'")
        raise ValueError("이벤트 경로를 사람 메시지에서 찾지 못했습니다")
