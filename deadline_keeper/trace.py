"""실행 기록: 입력 → 도구 호출 → 근거 → 최종 행동/보류 사유를 한 폴더에 남긴다."""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"


def _trim(text, limit: int = 1600) -> str:
    text = text if isinstance(text, str) else json.dumps(text, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + f"… (+{len(text) - limit} chars)"


def write_trace(messages, meta: dict) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    name = meta.get("scenario") or Path(meta.get("event_path", "run")).stem
    folder = RUNS / f"{stamp}-{name}"
    folder.mkdir(parents=True, exist_ok=True)

    steps = []
    index = 0
    for msg in messages:
        kind = msg.type
        if kind == "human":
            steps.append({"step": index, "type": "input", "content": _trim(msg.content)})
            index += 1
        elif kind == "ai":
            calls = getattr(msg, "tool_calls", None) or []
            if calls:
                for call in calls:
                    steps.append({"step": index, "type": "tool_call", "tool": call["name"],
                                  "args": {k: _trim(v, 400) for k, v in call["args"].items()}})
                    index += 1
            elif msg.content:
                steps.append({"step": index, "type": "model", "content": _trim(msg.content)})
                index += 1
        elif kind == "tool":
            steps.append({"step": index, "type": "tool_result", "tool": getattr(msg, "name", None),
                          "content": _trim(msg.content)})
            index += 1

    with (folder / "trace.jsonl").open("w", encoding="utf-8") as fh:
        for step in steps:
            fh.write(json.dumps(step, ensure_ascii=False) + "\n")

    meta = {**meta, "steps": len(steps), "finished_at": datetime.now().isoformat()}
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return folder
