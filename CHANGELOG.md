# Changelog

## [Unreleased]

### Added
- `trace_tool_stats`: calls, error rate, and p50/p95 latency per tool.
- All tools carry MCP annotations. Tests.

### Fixed
- One odd line in the trace file (not an object, no run id, text instead of a number) broke every query.
- `uv sync --locked` failed because the lock file held an old project name.
- Locked libraries with published security fixes were updated (checked with `deps-mcp`).
