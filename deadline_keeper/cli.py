"""CLI: 이벤트 하나를 처리하거나, 데모 시나리오 전체를 순서대로 재생한다.

    python -m deadline_keeper.cli reset
    python -m deadline_keeper.cli run data/events/01_new_dacon.json
    python -m deadline_keeper.cli demo            # 7개 시나리오 순차 실행
    python -m deadline_keeper.cli reject AP-xxxx  # 승인 거절 반영
    python -m deadline_keeper.cli status
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import time
from datetime import datetime
from pathlib import Path

from .agent import build_agent, model_mode
from .trace import write_trace

ROOT = Path(__file__).resolve().parent.parent
DEMO = ["01_new_dacon.json", "02_duplicate_dacon.json", "03a_codegeist_initial.json",
        "03b_codegeist_revised.json", "04_student_only.json", "05_closed_aladdinx.json",
        "06_approval_langchain.json", "06b_after_rejection.json", "07_profile_threshold.json"]


def _run_one(event_path: str) -> dict:
    agent = build_agent()
    started = time.time()
    result = agent.invoke({"messages": [{"role": "user",
                                         "content": json.dumps({"event_path": event_path},
                                                               ensure_ascii=False)}]})
    messages = result["messages"]
    final = [m for m in messages if m.type == "ai" and not getattr(m, "tool_calls", None)]
    last = final[-1].content if final else ""
    folder = write_trace(messages, {
        "scenario": Path(event_path).stem,
        "event_path": event_path,
        "model_mode": model_mode(),
        "duration_s": round(time.time() - started, 2),
    })
    return {"event": event_path, "final": last, "trace": str(folder.relative_to(ROOT)),
            "steps": len(messages)}


def cmd_run(args) -> None:
    out = _run_one(args.event)
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_demo(args) -> None:
    index = 1
    for name in DEMO:
        event = f"data/events/{name}"
        strict = name.startswith("07")
        if strict:
            os.environ["DK_PROFILE"] = "data/profile.strict.json"
        out = _run_one(event)
        if strict:
            os.environ.pop("DK_PROFILE", None)
        print(f"[{index}/{len(DEMO)}] {name}\n  -> {out['final']}\n  trace: {out['trace']}\n")
        index += 1
        if name == "06_approval_langchain.json":
            approval = _latest_pending("langchain-personal-agent-2026")
            if approval:
                _decide(approval, "rejected")
                print(f"  (승인 거절 반영: {approval} -> rejected)\n")


def _latest_pending(opportunity_id: str) -> str | None:
    folder = ROOT / "outbox" / "approvals"
    if not folder.exists():
        return None
    candidates = []
    for path in folder.glob("*.json"):
        rec = json.loads(path.read_text(encoding="utf-8"))
        if rec.get("opportunity_id") == opportunity_id and rec.get("status") == "pending":
            candidates.append(path)
    if not candidates:
        return None
    return json.loads(max(candidates, key=lambda p: p.stat().st_mtime).read_text(encoding="utf-8"))["approval_id"]


def _decide(approval_id: str, status: str) -> None:
    folder = ROOT / "outbox" / "approvals"
    path = folder / f"{approval_id}.json"
    rec = json.loads(path.read_text(encoding="utf-8"))
    rec["status"] = status
    rec["decided_at"] = datetime.now().isoformat()
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    state_path = ROOT / "state" / "state.json"
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        item = state.get(rec["opportunity_id"])
        if item is not None:
            item["approval_status"] = status
            item["approval_id"] = approval_id
            state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    with (ROOT / "outbox" / "decisions.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": datetime.now().isoformat(), "opportunity_id": rec["opportunity_id"],
                             "verdict": status, "reason": f"approval_{status}",
                             "note": rec["action"]}, ensure_ascii=False) + "\n")


def cmd_reject(args) -> None:
    _decide(args.id, "rejected")
    print(json.dumps({"approval_id": args.id, "status": "rejected"}, ensure_ascii=False))


def cmd_approve(args) -> None:
    _decide(args.id, "approved")
    print(json.dumps({"approval_id": args.id, "status": "approved"}, ensure_ascii=False))


def cmd_reset(args) -> None:
    for path in (ROOT / "state", ROOT / "outbox", ROOT / "runs"):
        if path.exists():
            shutil.rmtree(path)
    print(json.dumps({"reset": True}, ensure_ascii=False))


def cmd_status(args) -> None:
    state_path = ROOT / "state" / "state.json"
    decisions = ROOT / "outbox" / "decisions.jsonl"
    print(json.dumps({
        "model_mode": model_mode(),
        "tracked_opportunities": list(json.loads(state_path.read_text(encoding="utf-8")).keys())
        if state_path.exists() else [],
        "decisions": len(decisions.read_text(encoding="utf-8").splitlines()) if decisions.exists() else 0,
        "runs": len(list((ROOT / "runs").glob("*"))) if (ROOT / "runs").exists() else 0,
    }, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(prog="deadline_keeper")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run"); p_run.add_argument("event"); p_run.set_defaults(func=cmd_run)
    p_demo = sub.add_parser("demo"); p_demo.set_defaults(func=cmd_demo)
    p_rej = sub.add_parser("reject"); p_rej.add_argument("id"); p_rej.set_defaults(func=cmd_reject)
    p_app = sub.add_parser("approve"); p_app.add_argument("id"); p_app.set_defaults(func=cmd_approve)
    p_reset = sub.add_parser("reset"); p_reset.set_defaults(func=cmd_reset)
    p_status = sub.add_parser("status"); p_status.set_defaults(func=cmd_status)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
