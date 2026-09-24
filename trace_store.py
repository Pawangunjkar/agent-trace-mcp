"""JSONL flight recorder for agent and MCP tool spans."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def trace_path() -> Path:
    explicit = os.environ.get("TRACE_FILE", "").strip()
    if explicit:
        path = Path(explicit)
    else:
        directory = Path(os.environ.get("TRACE_DIR", "") or (Path.home() / ".agent-trace-mcp"))
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "traces.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load() -> list[dict[str, Any]]:
    path = trace_path()
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def record(
    *,
    agent: str,
    tool: str,
    run_id: str = "",
    latency_ms: int = 0,
    ok: bool = True,
    error: str = "",
    tokens_in: int = 0,
    tokens_out: int = 0,
    args_preview: str = "",
) -> dict[str, Any]:
    span = {
        "spanId": uuid.uuid4().hex[:12],
        "runId": run_id or uuid.uuid4().hex[:12],
        "agent": agent,
        "tool": tool,
        "latencyMs": latency_ms,
        "ok": ok,
        "error": error[:500],
        "tokensIn": tokens_in,
        "tokensOut": tokens_out,
        "argsPreview": args_preview[:300],
        "at": _now(),
    }
    with trace_path().open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(span) + "\n")
    return span


def list_runs(limit: int = 20) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for span in _load():
        run_id = span["runId"]
        bucket = grouped.setdefault(
            run_id,
            {"runId": run_id, "agent": span.get("agent"), "spans": 0, "errors": 0, "tokens": 0, "started": span.get("at")},
        )
        bucket["spans"] += 1
        bucket["errors"] += 0 if span.get("ok", True) else 1
        bucket["tokens"] += int(span.get("tokensIn") or 0) + int(span.get("tokensOut") or 0)
        bucket["agent"] = span.get("agent") or bucket["agent"]
    runs = list(grouped.values())
    runs.sort(key=lambda item: item.get("started") or "", reverse=True)
    return runs[: max(1, min(limit, 100))]


def get_run(run_id: str) -> list[dict[str, Any]]:
    return [span for span in _load() if span.get("runId") == run_id]


def failed_tools(limit: int = 20) -> list[dict[str, Any]]:
    rows = [span for span in _load() if not span.get("ok", True)]
    return rows[-max(1, min(limit, 100)) :]


def token_cost(run_id: str = "") -> dict[str, int]:
    spans = get_run(run_id) if run_id else _load()
    return {
        "spans": len(spans),
        "tokensIn": sum(int(span.get("tokensIn") or 0) for span in spans),
        "tokensOut": sum(int(span.get("tokensOut") or 0) for span in spans),
    }


def slowest_tools(limit: int = 10) -> list[dict[str, Any]]:
    spans = sorted(_load(), key=lambda span: int(span.get("latencyMs") or 0), reverse=True)
    return spans[: max(1, min(limit, 50))]
