"""Deterministic judgment gate for Deadline Keeper.

설계 원칙: LLM은 '말할지'를 제안하고, 실제 판단은 이 게이트가 확정한다.
Tyri 참고 설계와 같은 구조다 — LLM 제안 → 서버 규칙 → 실행/침묵.
게이트의 모든 검사는 근거와 함께 기록되므로, 왜 말했는지/왜 침묵했는지 사람이 따라갈 수 있다.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))

# USD 상금을 원화 기준선과 비교할 때 쓰는 고정 환율(문서에 명시, 실서비스에서는 일별 환율 API).
USD_KRW = 1350.0


def _coerce(raw: str):
    v = raw.strip()
    if v in ("", "null", "None"):
        return None
    if v.startswith("[") and v.endswith("]"):
        return [x.strip() for x in v[1:-1].split(",") if x.strip()]
    if v.lower() in ("true", "false"):
        return v.lower() == "true"
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    return v


def parse_snapshot(path: Path | str) -> dict:
    """소스 스냅샷(markdown)의 front-matter를 읽는다.

    실서비스에서는 LLM이 페이지에서 이 값을 추출한다. 이 저장소의 스냅샷에는
    사람이 확인한 값이 front-matter로 고정되어 있어 데모를 그대로 재현할 수 있다.
    """
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        raise ValueError(f"snapshot without front matter: {path}")
    meta: dict = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        k, _, v = line.partition(":")
        meta[k.strip()] = _coerce(v)
    meta["body"] = m.group(2).strip()
    meta["source_path"] = str(path)
    meta["content_hash"] = hashlib.sha256(
        json.dumps({k: v for k, v in meta.items() if k != "body"}, sort_keys=True,
                   ensure_ascii=False).encode() + meta["body"].encode()
    ).hexdigest()[:16]
    return meta


def prize_krw(snapshot: dict) -> int:
    """상금을 원화로 환산. prize_first_krw가 있으면 그것을, 없으면 총 상금을 쓴다."""
    first = snapshot.get("prize_first_krw")
    if first:
        return int(first)
    total = snapshot.get("prize_total_krw")
    if total:
        return int(total)
    usd = snapshot.get("prize_usd")
    if usd:
        return int(float(usd) * USD_KRW)
    return 0


def _diff(state: dict | None, snapshot: dict) -> list[dict]:
    if not state:
        return []
    changes = []
    for field in ("deadline_kst", "status", "prize_total_krw", "prize_first_krw",
                  "team_min", "team_max", "requirements"):
        before = (state.get("snapshot") or {}).get(field)
        after = snapshot.get(field)
        if before != after:
            changes.append({"field": field, "from": before, "to": after})
    return changes


def evaluate(snapshot: dict, state: dict | None, profile: dict,
             now: datetime | None = None) -> dict:
    """게이트 판정. verdict는 act 또는 silent, silent에는 이유가 붙는다."""
    now = now or datetime.now(KST)
    deadline = datetime.fromisoformat(snapshot["deadline_kst"])
    hours_left = (deadline - now).total_seconds() / 3600.0

    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str, hard: bool = True):
        checks.append({"check": name, "ok": bool(ok), "detail": detail, "hard": hard})

    status = snapshot.get("status")
    add("모집 상태", status == "open", f"status={status}")

    regions = snapshot.get("regions_allowed") or ["KR"]
    if isinstance(regions, str):
        regions = [regions]
    add("거주지 자격", profile.get("region") in regions,
        f"내 거주지 {profile.get('region')} / 허용 {regions}")

    age_min = int(snapshot.get("age_min") or 0)
    add("연령 자격", int(profile.get("age", 0)) >= age_min,
        f"만 {profile.get('age')}세 / 최소 {age_min}세")

    team_min = int(snapshot.get("team_min") or 1)
    team_max = int(snapshot.get("team_max") or 1)
    team_size = int(profile.get("team_size", 1))
    add("팀 규모", team_min <= team_size <= team_max,
        f"내 팀 {team_size}인 / 허용 {team_min}~{team_max}인")

    min_lead = float(profile.get("min_lead_hours", 0))
    add("남은 시간", hours_left >= min_lead,
        f"{hours_left / 24:.1f}일({hours_left:.1f}시간) 남음 / 최소 {min_lead:.0f}시간 필요")

    effort = float(snapshot.get("effort_hours") or 0)
    budget = float(profile.get("max_entry_hours", 999))
    add("필요 공수", effort <= budget,
        f"예상 {effort:.0f}시간 / 내 한도 {budget:.0f}시간")

    requirements = snapshot.get("requirements") or []
    if isinstance(requirements, str):
        requirements = [requirements]
    blocked_hits = []
    for blocked in profile.get("cannot_do", []):
        for req in requirements:
            if blocked in req:
                blocked_hits.append(f"{blocked} → {req}")
    add("금지 조건", not blocked_hits,
        "해당 없음" if not blocked_hits else "; ".join(blocked_hits))

    money = prize_krw(snapshot)
    threshold = int(profile.get("min_prize_krw", 0))
    total = snapshot.get("prize_total_krw")
    add("상금 기준", money >= threshold,
        (f"1등 {money:,}원 / 총 {int(total):,}원 / 내 기준선 {threshold:,}원" if total
         else f"{money:,}원 / 내 기준선 {threshold:,}원"), hard=False)

    changes = _diff(state, snapshot)
    hard_fail = [c for c in checks if c["hard"] and not c["ok"]]
    soft_fail = [c for c in checks if not c["hard"] and not c["ok"]]

    verdict, reason, detail = "act", None, None
    if state and state.get("handled"):
        verdict, reason, detail = "silent", "resolved", "이미 처리 완료로 표시된 건"
    elif status in ("closed", "full", "cancelled"):
        verdict, reason, detail = "silent", "resolved", f"모집 상태가 {status}로 바뀜"
    elif state and state.get("approval_status") == "rejected" and not changes:
        verdict, reason, detail = "silent", "approval_rejected", "지난 승인이 거절되어 외부 행동을 보류"
    elif hard_fail:
        verdict = "silent"
        reason = "ineligible"
        detail = "; ".join(f"{c['check']} 미달({c['detail']})" for c in hard_fail)
    elif soft_fail:
        verdict = "silent"
        reason = "below_threshold"
        detail = "; ".join(f"{c['check']} 미달({c['detail']})" for c in soft_fail)
    elif state and state.get("content_hash") == snapshot["content_hash"] and not changes:
        verdict, reason, detail = "silent", "duplicate", "같은 내용을 이미 판단한 건"
    elif state and not changes:
        verdict, reason, detail = "silent", "no_material_change", "지난 판단 이후 바뀐 내용이 없음"

    external = snapshot.get("external_actions") or []
    if isinstance(external, str):
        external = [external]
    approval_required = []
    for action in external:
        approval_required.append(f"{action} — 대표자 승인 필요")

    return {
        "opportunity_id": snapshot.get("id"),
        "title": snapshot.get("title"),
        "verdict": verdict,
        "silent_reason": reason,
        "silent_detail": detail,
        "hours_left": round(hours_left, 1),
        "days_left": round(hours_left / 24, 1),
        "deadline_kst": snapshot.get("deadline_kst"),
        "prize_krw": money,
        "prize_label": snapshot.get("prize_label"),
        "checks": checks,
        "changes": changes,
        "approval_required": approval_required,
        "sources": [snapshot.get("url"), snapshot.get("source_path")],
        "content_hash": snapshot["content_hash"],
        "snapshot": {k: snapshot.get(k) for k in
                     ("id", "title", "organizer", "url", "status", "deadline_kst",
                      "prize_total_krw", "prize_first_krw", "team_min", "team_max",
                      "requirements", "effort_hours")},
    }
