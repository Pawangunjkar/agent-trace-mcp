"""agent-trace-mcp tests on a temporary trace file."""

import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent_trace_mcp import server, trace_store as store  # noqa: E402


class TraceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "deep" / "traces.jsonl"
        patch = mock.patch.dict(os.environ, {"TRACE_FILE": str(self.file)})
        patch.start()
        self.addCleanup(patch.stop)

    def test_runs_are_grouped_and_counted(self):
        store.record(agent="a", tool="read", run_id="r1", tokens_in=10, tokens_out=5)
        store.record(agent="a", tool="write", run_id="r1", ok=False, error="x" * 900)
        store.record(agent="b", tool="read", run_id="r2", tokens_in=1)
        runs = {run["runId"]: run for run in store.list_runs()}
        self.assertEqual((2, 1, 15), tuple(runs["r1"][k] for k in ("spans", "errors", "tokens")))
        self.assertEqual({"spans": 3, "tokensIn": 11, "tokensOut": 5}, store.token_cost())
        self.assertEqual({"spans": 1, "tokensIn": 1, "tokensOut": 0}, store.token_cost("r2"))
        self.assertEqual(500, len(store.failed_tools()[0]["error"]))
        self.assertEqual([], store.get_run("nope"))

    def test_bad_lines_do_not_break_queries(self):
        store.record(agent="a", tool="read", run_id="r1", latency_ms=7)
        with self.file.open("ab") as handle:
            handle.write(b'not json\n[1]\n{"tool":"x"}\n\xff\xfe\n{"runId":"r9","tool":"t","latencyMs":"fast","tokensIn":null}\n')
        self.assertEqual({"r1", "r9"}, {run["runId"] for run in store.list_runs()})
        self.assertEqual(7, store.slowest_tools(1)[0]["latencyMs"])
        self.assertIn("spans=2", server.trace_status())

    def test_tool_stats(self):
        for ms in range(1, 101):
            store.record(agent="a", tool="read", latency_ms=ms, ok=ms > 10)
        store.record(agent="a", tool="once", latency_ms=3)
        first, second = store.tool_stats()
        self.assertEqual(
            {"tool": "read", "calls": 100, "errors": 10, "errorRate": 0.1, "p50Ms": 50, "p95Ms": 95, "maxMs": 100}, first
        )
        self.assertEqual((3, 3, 3), (second["p50Ms"], second["p95Ms"], second["maxMs"]))

    def test_every_tool_is_annotated(self):
        tools = asyncio.run(server.mcp.list_tools())
        self.assertEqual(8, len(tools))
        self.assertEqual(["trace_record"], [t.name for t in tools if not t.annotations.readOnlyHint])


if __name__ == "__main__":
    unittest.main()
