# Agent Trace MCP Server

> A lightweight Python **Model Context Protocol (MCP)** server for recording and querying AI agent tool-call spans — capturing latency, success/error status, and token usage in a local JSONL log.

[![Tests](https://github.com/Pawangunjkar/agent-trace-mcp/actions/workflows/tests.yml/badge.svg)](https://github.com/Pawangunjkar/agent-trace-mcp/actions/workflows/tests.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![MCP Protocol](https://img.shields.io/badge/protocol-MCP-green.svg)](https://modelcontextprotocol.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Overview

Application metrics (Prometheus) and service logs (Loki) monitor backend services, while **Agent Trace MCP** captures what an AI agent actually did during a turn: which tools were invoked, how long each call took, which ones failed, and how many input/output tokens were consumed.

- **Append-only JSONL store:** Every `trace_record` call appends one JSON line to `~/.agent-trace-mcp/traces.jsonl` (or `TRACE_FILE`).
- **Turn correlation:** Pass a shared `run_id` across every tool call in a user turn to inspect full traces, slowest spans, failures, and token totals.
- **Secret-safe previews:** `args_preview` is truncated to 300 characters — keep secrets out of previews before recording.

---

## How It Works

```mermaid
flowchart TB
  subgraph L1["Layer 1 — AI Agent / Runtime"]
    AG["Agent Loop"]
    HUB["MCP Tool Caller"]
  end

  subgraph L2["Layer 2 — MCP Server"]
    SRV["agent-trace-mcp (FastMCP)"]
  end

  subgraph L3["Layer 3 — Append-Only Store"]
    FILE["traces.jsonl"]
  end

  subgraph L4["Layer 4 — Query Tools"]
    RUNS["trace_list_runs / trace_get_run"]
    FAIL["trace_failed_tools"]
    COST["trace_token_cost / trace_slowest_tools"]
  end

  AG --> HUB
  HUB -->|"trace_record"| SRV
  SRV --> FILE
  FILE --> RUNS
  FILE --> FAIL
  FILE --> COST
```

1. **Record spans:** After each tool call, invoke `trace_record(agent, tool, run_id, latency_ms, ok, error, tokens_in, tokens_out, args_preview)`.
2. **Persist locally:** `trace_store.py` writes one structured JSON span per line to `TRACE_FILE`.
3. **Query runs:** Inspect recent runs (`trace_list_runs`), drill into a single turn (`trace_get_run`), surface failures (`trace_failed_tools`), rank slow tools (`trace_slowest_tools`), or sum token usage (`trace_token_cost`).

---

## Project Layout

```text
agent-trace-mcp/
├── src/agent_trace_mcp/
│   ├── __init__.py      # Package version
│   ├── __main__.py      # `python -m agent_trace_mcp` entry point
│   ├── server.py        # FastMCP server and 8 trace_* tools
│   └── trace_store.py   # JSONL append & aggregation helpers
├── tests/
├── .env.example
└── pyproject.toml
```

---

## Installation & Configuration

Requires **Python 3.10+** and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Pawangunjkar/agent-trace-mcp.git
cd agent-trace-mcp
uv sync
uv run agent-trace-mcp
```

### Cursor / Claude Desktop / Windsurf / Cline

```json
{
  "mcpServers": {
    "agent-trace": {
      "command": "uv",
      "args": ["run", "--directory", "/absolute/path/to/agent-trace-mcp", "agent-trace-mcp"],
      "env": {
        "TRACE_FILE": "/path/to/traces.jsonl"
      }
    }
  }
}
```

### Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `TRACE_FILE` | `~/.agent-trace-mcp/traces.jsonl` | Path to the JSONL trace log file. |

---

## Tools (8)

| Tool | Description |
|---|---|
| `trace_record` | Append one span (`agent`, `tool`, `run_id`, `latency_ms`, `ok`, `error`, `tokens_in`, `tokens_out`, `args_preview`). |
| `trace_list_runs` | List recent runs with span, error, and token counts. |
| `trace_get_run` | Return every span recorded for a given `run_id`. |
| `trace_failed_tools` | Return recent spans where `ok=false`. |
| `trace_token_cost` | Sum input/output tokens for a specific `run_id` or the whole log. |
| `trace_slowest_tools` | Return spans ordered by highest `latency_ms`. |
| `trace_tool_stats` | Calls, error rate, and p50/p95 latency per tool. |
| `trace_status` | Show the active `TRACE_FILE` path and total spans/tokens stored. |

Tests: `uv run --with pytest pytest -q`

---

## Author & License

**Pawan Gunjkar** — pawangunjkar@gmail.com · [GitHub](https://github.com/Pawangunjkar)

MIT License — see [LICENSE](LICENSE).
