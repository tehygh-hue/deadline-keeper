"""게이트 단위 테스트: 왜 말하고 왜 침묵하는지 규칙으로 고정한다.

    python -m pytest tests/ -q
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from deadline_keeper import policy

ROOT = Path(__file__).resolve().parent.parent
PROFILE = json.loads((ROOT / "data" / "profile.json").read_text(encoding="utf-8"))
NOW = datetime.fromisoformat("2026-12-17T09:00:00+09:00")


def snap(name: str) -> dict:
    return policy.parse_snapshot(ROOT / "data" / "sources" / name)


def test_new_opportunity_acts():
    gate = policy.evaluate(snap("dacon-human-in-the-loop-2026.md"), None, PROFILE, now=NOW)
    assert gate["verdict"] == "act"
    assert gate["silent_reason"] is None
    assert all(c["ok"] for c in gate["checks"])


def test_duplicate_is_silent():
    s = snap("dacon-human-in-the-loop-2026.md")
    state = {"content_hash": s["content_hash"], "snapshot": {k: s.get(k) for k in
             ("deadline_kst", "status", "prize_total_krw", "prize_first_krw",
              "team_min", "team_max", "requirements")}}
    gate = policy.evaluate(s, state, PROFILE, now=NOW)
    assert gate["verdict"] == "silent"
    assert gate["silent_reason"] == "duplicate"


def test_deadline_change_is_reported():
    first = snap("codegeist-2026.md")
    state = {"content_hash": first["content_hash"], "snapshot": {k: first.get(k) for k in
             ("deadline_kst", "status", "prize_total_krw", "prize_first_krw",
              "team_min", "team_max", "requirements")}}
    revised = snap("codegeist-2026-rev2.md")
    gate = policy.evaluate(revised, state, PROFILE, now=NOW)
    assert gate["verdict"] == "act"
    assert any(c["field"] == "deadline_kst" for c in gate["changes"])


def test_student_only_is_ineligible():
    gate = policy.evaluate(snap("student-ai-service-2027.md"), None, PROFILE, now=NOW)
    assert gate["verdict"] == "silent"
    assert gate["silent_reason"] == "ineligible"


def test_closed_is_resolved():
    gate = policy.evaluate(snap("aladdinx-ai-startup-2026.md"), None, PROFILE, now=NOW)
    assert gate["verdict"] == "silent"
    assert gate["silent_reason"] == "resolved"


def test_deadline_passed_is_ineligible():
    late = datetime.fromisoformat("2026-12-22T09:00:00+09:00")
    gate = policy.evaluate(snap("langchain-personal-agent-2026.md"), None, PROFILE, now=late)
    assert gate["verdict"] == "silent"
    assert gate["silent_reason"] == "ineligible"


def test_preference_change_changes_behavior():
    s = snap("dacon-human-in-the-loop-2026.md")
    strict = {**PROFILE, "min_prize_krw": 2000000}
    assert policy.evaluate(s, None, PROFILE, now=NOW)["verdict"] == "act"
    assert policy.evaluate(s, None, strict, now=NOW)["silent_reason"] == "below_threshold"


def test_rejected_approval_blocks_external_action():
    s = snap("langchain-personal-agent-2026.md")
    state = {"content_hash": s["content_hash"], "approval_status": "rejected",
             "snapshot": {k: s.get(k) for k in
                          ("deadline_kst", "status", "prize_total_krw", "prize_first_krw",
                           "team_min", "team_max", "requirements")}}
    gate = policy.evaluate(s, state, PROFILE, now=NOW)
    assert gate["verdict"] == "silent"
    assert gate["silent_reason"] == "approval_rejected"
