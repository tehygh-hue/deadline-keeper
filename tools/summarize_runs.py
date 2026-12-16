#!/usr/bin/env python3
"""runs/ 폴더와 결정 로그로 제출용 '핵심 실행 기록' 문서를 만든다.

    python tools/summarize_runs.py > docs/execution-records.md
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"
DECISIONS = ROOT / "outbox" / "decisions.jsonl"


def main() -> None:
    rows = []
    for folder in sorted(RUNS.glob("*")):
        meta_path = folder / "meta.json"
        trace_path = folder / "trace.jsonl"
        if not meta_path.exists():
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        steps = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines()]
        tools = [s["tool"] for s in steps if s["type"] == "tool_call"]
        final = [s["content"] for s in steps if s["type"] == "model"]
        gates = [s["content"] for s in steps
                 if s["type"] == "tool_result" and s.get("tool") == "run_gate"]
        verdict = "?"
        if gates:
            head = gates[0]
            m = re.search(r'"verdict":\s*"(\w+)"', head)
            r = re.search(r'"silent_reason":\s*"(\w+)"', head)
            verdict = m.group(1) if m else "?"
            if r:
                verdict += f" · {r.group(1)}"
        rows.append({
            "scenario": meta["scenario"],
            "model_mode": meta["model_mode"],
            "verdict": verdict,
            "tools": " → ".join(tools),
            "final": (final[-1] if final else "").replace("\n", " ")[:160],
            "trace": str(folder.relative_to(ROOT)),
            "steps": meta.get("steps"),
            "duration_s": meta.get("duration_s"),
        })

    print("# 핵심 실행 기록 — 마감지기 (Deadline Keeper)\n")
    print("`python -m deadline_keeper.cli demo` 1회 실행으로 생성된 기록이다.")
    print("각 항목은 입력 → 도구 호출 → 근거 → 최종 행동/보류 사유를 `runs/<폴더>/trace.jsonl`에 그대로 남긴다.\n")
    print("| # | 시나리오 | 판정 | 도구 호출 순서 | 최종 메시지 | 기록 폴더 |")
    print("| --- | --- | --- | --- | --- | --- |")
    for index, row in enumerate(rows, 1):
        print(f"| {index} | {row['scenario']} | {row['verdict']} | {row['tools']} | {row['final']} | `{row['trace']}` |")

    if DECISIONS.exists():
        print("\n## 결정 로그 (outbox/decisions.jsonl)\n")
        print("```")
        print(DECISIONS.read_text(encoding="utf-8").strip())
        print("```")

    modes = {row["model_mode"] for row in rows}
    print(f"\n- 실행 건수: {len(rows)} / 모델 모드: {', '.join(sorted(modes))}")
    print("- 모드 설명: `replay` = API 키 없이 재현되는 결정론 모델, `live` = 실제 LLM")


if __name__ == "__main__":
    main()
