"""에이전트가 쓰는 도구들.

읽기 도구(read_event/read_source/read_state)와 판정 도구(run_gate),
결과물 도구(write_briefing), 승인 도구(request_approval), 기록 도구(save_state/record_decision).
외부로 나가는 도구는 없다 — request_approval은 대기열에 올릴 뿐이고 발송하지 않는다.
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime
from pathlib import Path

from langchain_core.tools import tool

from . import policy

ROOT = Path(os.environ.get("DK_HOME", Path(__file__).resolve().parent.parent))
STATE_PATH = ROOT / "state" / "state.json"
OUTBOX = ROOT / "outbox"


def _now() -> datetime:
    return datetime.now(policy.KST)


def _load_state() -> dict:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {}


def _save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else (ROOT / p)


def _load_event(event_path: str) -> dict:
    return json.loads(_resolve(event_path).read_text(encoding="utf-8"))


@tool
def read_event(path: str) -> str:
    """수신 이벤트(파일 도착/일정 변경) JSON을 읽는다. 어떤 공고가 언제 들어왔는지 확인하는 첫 단계."""
    event = _load_event(path)
    event["event_path"] = path
    return json.dumps(event, ensure_ascii=False)


@tool
def read_source(path: str) -> str:
    """공고 원문 스냅샷(markdown)을 그대로 읽는다. 마감·자격·제출물을 원문에서 확인할 때 쓴다."""
    p = _resolve(path)
    text = p.read_text(encoding="utf-8")
    return text[:6000]


@tool
def read_state(opportunity_id: str) -> str:
    """이 공고를 이전에 어떻게 판단했는지(마지막 스냅샷 해시·상태·승인 결과)를 읽는다."""
    state = _load_state().get(opportunity_id)
    if not state:
        return json.dumps({"exists": False, "opportunity_id": opportunity_id}, ensure_ascii=False)
    return json.dumps({"exists": True, **state}, ensure_ascii=False)


@tool
def run_gate(opportunity_id: str, event_path: str) -> str:
    """자격·중복·변경·마감을 규칙으로 판정한다. 말할지(act) 침묵할지(silent)와 그 이유를 돌려준다.

    이 도구의 결과가 최종 판단이다. 모델이 'act'를 임의로 만들 수 없다.
    """
    event = _load_event(event_path)
    snapshot = policy.parse_snapshot(_resolve(event["source_path"]))
    profile_path = ROOT / os.environ.get("DK_PROFILE", "data/profile.json")
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    now = _now()
    if event.get("now"):
        now = datetime.fromisoformat(event["now"])
    snapshot["id"] = snapshot.get("id") or opportunity_id
    snapshot["source_path"] = event["source_path"]
    state = _load_state().get(opportunity_id)
    gate = policy.evaluate(snapshot, state, profile, now=now)
    gate["event"] = {"event_path": event_path, "detected_at": event.get("detected_at"),
                     "note": event.get("note"), "judged_at": now.isoformat()}
    return json.dumps(gate, ensure_ascii=False)


@tool
def write_briefing(opportunity_id: str, markdown: str) -> str:
    """바로 쓸 수 있는 브리핑 카드(마크다운)를 outbox/briefings/에 저장한다."""
    OUTBOX.mkdir(parents=True, exist_ok=True)
    folder = OUTBOX / "briefings"
    folder.mkdir(exist_ok=True)
    stamp = _now().strftime("%Y%m%d-%H%M")
    path = folder / f"{stamp}-{opportunity_id}.md"
    path.write_text(markdown, encoding="utf-8")
    return json.dumps({"saved": True, "path": str(path.relative_to(ROOT)), "chars": len(markdown)},
                      ensure_ascii=False)


@tool
def request_approval(opportunity_id: str, action: str, payload: str) -> str:
    """외부에 영향을 주는 행동(가입·발송·제출)을 승인 대기열에 올린다. 발송하지는 않는다."""
    folder = OUTBOX / "approvals"
    folder.mkdir(parents=True, exist_ok=True)
    approval_id = "AP-" + uuid.uuid4().hex[:8]
    record = {
        "approval_id": approval_id,
        "opportunity_id": opportunity_id,
        "action": action,
        "payload": json.loads(payload) if payload.strip().startswith("{") else payload,
        "status": "pending",
        "requested_at": _now().isoformat(),
    }
    path = folder / f"{approval_id}.json"
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return json.dumps({"approval_id": approval_id, "status": "pending",
                       "path": str(path.relative_to(ROOT))}, ensure_ascii=False)


@tool
def save_state(opportunity_id: str, gate_json: str) -> str:
    """이번 판단의 스냅샷·해시·변경점을 상태 저장소에 남긴다(다음 실행의 비교 기준)."""
    gate = json.loads(gate_json, strict=False) if isinstance(gate_json, str) else gate_json
    state = _load_state()
    prev = state.get(opportunity_id, {})
    approvals = [p for p in (OUTBOX / "approvals").glob("*.json")] if (OUTBOX / "approvals").exists() else []
    approval_status = prev.get("approval_status")
    approval_id = prev.get("approval_id")
    for path in approvals:
        rec = json.loads(path.read_text(encoding="utf-8"))
        if rec.get("opportunity_id") == opportunity_id and rec.get("status") in ("approved", "rejected"):
            approval_status, approval_id = rec["status"], rec["approval_id"]
    state[opportunity_id] = {
        "content_hash": gate.get("content_hash"),
        "snapshot": gate.get("snapshot"),
        "last_verdict": gate.get("verdict"),
        "last_reason": gate.get("silent_reason"),
        "last_seen": _now().isoformat(),
        "handled": prev.get("handled", False),
        "approval_status": approval_status,
        "approval_id": approval_id,
    }
    _save_state(state)
    return json.dumps({"saved": True, "opportunity_id": opportunity_id}, ensure_ascii=False)


@tool
def record_decision(opportunity_id: str, verdict: str, reason: str, note: str) -> str:
    """행동/침묵/보류 결정을 한 줄 기록으로 남긴다(outbox/decisions.jsonl)."""
    OUTBOX.mkdir(parents=True, exist_ok=True)
    path = OUTBOX / "decisions.jsonl"
    row = {"at": _now().isoformat(), "opportunity_id": opportunity_id,
           "verdict": verdict, "reason": reason, "note": note}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return json.dumps({"recorded": True}, ensure_ascii=False)


ALL_TOOLS = [read_event, read_source, read_state, run_gate,
             write_briefing, request_approval, save_state, record_decision]
