"""Uji server MCP read-only chino-dev-mcp lewat stdio JSON-RPC."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "home/.local/bin/chino-dev-mcp"


class DevMcpTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.home = self.tmp / "home"
        self.home.mkdir()
        vault = self.home / "Notes"
        vault.mkdir()
        (vault / "backend.md").write_text("# Laravel Setup\nGunakan PostgreSQL 18 via adminer.localhost\n")
        (self.home / ".config/obsidian").mkdir(parents=True)
        (self.home / ".config/obsidian/obsidian.json").write_text(
            json.dumps({"vaults": {"abc": {"path": str(vault)}}})
        )
        (self.home / ".local/state/chino").mkdir(parents=True)
        (self.home / ".local/state/chino/mode.json").write_text('{"mode": "ngoding"}')
        (self.home / "Projects/demo-app").mkdir(parents=True)

    def rpc(self, *messages):
        payload = "\n".join(json.dumps(m) for m in messages) + "\n"
        res = subprocess.run(
            [sys.executable, "-B", str(SCRIPT)],
            input=payload,
            env={**os.environ, "HOME": str(self.home)},
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        return [json.loads(line) for line in res.stdout.splitlines() if line.strip()]

    def test_initialize_list_and_read_only_tools(self):
        out = self.rpc(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "work_mode", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "list_projects", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "obsidian_search", "arguments": {"query": "PostgreSQL"}}},
        )
        self.assertEqual([r["id"] for r in out], [1, 2, 3, 4, 5])
        tools = out[1]["result"]["tools"]
        self.assertEqual(len(tools), 6)
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools))

        mode_data = json.loads(out[2]["result"]["content"][0]["text"])
        self.assertEqual(mode_data["mode"], "ngoding")

        proj_data = json.loads(out[3]["result"]["content"][0]["text"])
        self.assertEqual(proj_data["projects"], ["demo-app"])

        obs_data = json.loads(out[4]["result"]["content"][0]["text"])
        self.assertEqual(obs_data["matches"][0]["file"], "backend.md")
        self.assertEqual(obs_data["matches"][0]["line"], 2)


if __name__ == "__main__":
    unittest.main()
