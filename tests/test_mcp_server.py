"""Smoke test for the MCP server (stdio JSON-RPC)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

try:
    import mcp  # noqa: F401
    HAS_MCP = True
except ImportError:
    HAS_MCP = False


def test_mcp_stdio_roundtrip() -> None:
    if not HAS_MCP:
        print("  (skipped: mcp package not installed)")
        return
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC)
    p = subprocess.Popen(
        [sys.executable, "-m", "exptree.mcp_server"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=env, text=True, encoding="utf-8", bufsize=1,
    )
    try:
        def send(obj):
            p.stdin.write(json.dumps(obj) + "\n")
            p.stdin.flush()

        def read():
            line = p.stdout.readline()
            return json.loads(line) if line.strip() else {}

        send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
              "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                         "clientInfo": {"name": "test", "version": "1"}}})
        init = read()
        assert "result" in init, init

        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        tools = [t["name"] for t in read()["result"]["tools"]]
        assert "exptree_prioritize" in tools and "exptree_advise" in tools
        assert "exptree_record" in tools and "exptree_coverage" in tools

        send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
              "params": {"name": "exptree_prioritize",
                         "arguments": {"tree_path": str(ROOT / "projects" / "surfactant-viscosity" / "tree.yaml"),
                                       "top": 2}}})
        res = read()
        text = res["result"]["content"][0]["text"]
        assert "PRE" in text and "root P" in text
    finally:
        p.stdin.close()
        p.terminate()


if __name__ == "__main__":
    test_mcp_stdio_roundtrip()
    print("ok test_mcp_stdio_roundtrip")
    print("1 tests passed")
