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
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        # Other programs may append to this file too, so one odd line must not break every query.
        if isinstance(row, dict) and row.get("runId"):
            rows.append(row)
    return rows


def _number(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0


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
        bucket["tokens"] += _number(span.get("tokensIn")) + _number(span.get("tokensOut"))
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
        "tokensIn": sum(_number(span.get("tokensIn")) for span in spans),
        "tokensOut": sum(_number(span.get("tokensOut")) for span in spans),
    }


def slowest_tools(limit: int = 10) -> list[dict[str, Any]]:
    spans = sorted(_load(), key=lambda span: _number(span.get("latencyMs")), reverse=True)
    return spans[: max(1, min(limit, 50))]


def tool_stats(limit: int = 20) -> list[dict[str, Any]]:
    """Calls, failures, and latency per tool, busiest first."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for span in _load():
        grouped.setdefault(str(span.get("tool")), []).append(span)
    stats = []
    for tool, spans in grouped.items():
        times = sorted(_number(span.get("latencyMs")) for span in spans)
        errors = sum(1 for span in spans if not span.get("ok", True))
        stats.append({
            "tool": tool,
            "calls": len(spans),
            "errors": errors,
            "errorRate": round(errors / len(spans), 3),
            # Nearest-rank percentiles.
            "p50Ms": times[(len(times) - 1) // 2],
            "p95Ms": times[-(-95 * len(times) // 100) - 1],
            "maxMs": times[-1],
        })
    stats.sort(key=lambda item: (-item["calls"], item["tool"]))
    return stats[: max(1, min(limit, 100))]
