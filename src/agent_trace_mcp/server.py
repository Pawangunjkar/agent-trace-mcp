"""
Agent trace MCP Server.

Author: Pawan Gunjkar (pawangunjkar@gmail.com)

Record and query agent tool spans: latency, errors, and token counts.
"""

from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP

from agent_trace_mcp.trace_store import failed_tools, get_run, list_runs, record, slowest_tools, token_cost, trace_path

mcp = FastMCP(
    "agent-trace",
    instructions=(
        "Agent trace MCP. Call trace_record after each tool call in an agent run. "
        "Query with trace_list_runs, trace_get_run, trace_failed_tools, trace_token_cost, "
        "and trace_slowest_tools. Spans are appended to a local JSONL file. "
        "Set TRACE_FILE to choose the path. Do not put secrets in args_preview."
    ),
)


@mcp.tool()
def trace_record(
    agent: str,
    tool: str,
    run_id: str = "",
    latency_ms: int = 0,
    ok: bool = True,
    error: str = "",
    tokens_in: int = 0,
    tokens_out: int = 0,
    args_preview: str = "",
) -> str:
    """Append one agent or MCP tool span. Reuse run_id for every span in the same user turn."""
    span = record(
        agent=agent,
        tool=tool,
        run_id=run_id,
        latency_ms=latency_ms,
        ok=ok,
        error=error,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        args_preview=args_preview,
    )
    return json.dumps(span, indent=2)


@mcp.tool()
def trace_list_runs(limit: int = 20) -> str:
    """List recent agent runs with span counts, errors, and token totals."""
    return json.dumps(list_runs(limit), indent=2)


@mcp.tool()
def trace_get_run(run_id: str) -> str:
    """Return every span for one run id."""
    return json.dumps(get_run(run_id), indent=2)


@mcp.tool()
def trace_failed_tools(limit: int = 20) -> str:
    """Return recent spans that failed."""
    return json.dumps(failed_tools(limit), indent=2)


@mcp.tool()
def trace_token_cost(run_id: str = "") -> str:
    """Sum input and output tokens. Omit run_id to sum the whole file."""
    return json.dumps(token_cost(run_id), indent=2)


@mcp.tool()
def trace_slowest_tools(limit: int = 10) -> str:
    """Return the slowest spans by latency_ms."""
    return json.dumps(slowest_tools(limit), indent=2)


@mcp.tool()
def trace_status() -> str:
    """Show the JSONL path and how many spans are stored."""
    rows = token_cost()
    return f"file={trace_path()}\nspans={rows['spans']} tokensIn={rows['tokensIn']} tokensOut={rows['tokensOut']}"


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
