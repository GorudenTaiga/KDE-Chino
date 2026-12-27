"""Uji ekstensi Chromium (New Tab + Companion Studio), managed policy, dan chino-webapp."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POLICY = ROOT / "system/etc/chromium/policies/managed/chino-chromium.json"
NEWTAB = ROOT / "home/.local/share/chino-chromium-newtab"
COMPANION = ROOT / "home/.local/share/chino-chromium-companion"
WEBAPP = ROOT / "home/.local/bin/chino-webapp"


def load_webapp():
    loader = SourceFileLoader("chino_webapp", str(WEBAPP))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("chino_webapp", loader))
    loader.exec_module(mod)
    return mod


class ChromiumToolsTest(unittest.TestCase):
    def test_managed_policy_schema(self):
        cfg = json.loads(POLICY.read_text(encoding="utf-8"))
        self.assertEqual(cfg["SpellcheckLanguage"], ["id", "en-US"])
        self.assertIn("*.localhost", cfg["TabDiscardingExceptions"])
        shortcuts = cfg["SiteSearchSettings"]
        self.assertGreaterEqual(len(shortcuts), 6)
        featured = [s for s in shortcuts if s.get("featured")]
        self.assertLessEqual(len(featured), 3)
        for s in shortcuts:
            self.assertIn("{searchTerms}", s["url"])
            self.assertFalse(s["shortcut"].startswith("@"))

    def test_companion_extension_manifest_and_files(self):
        mf = json.loads((COMPANION / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(mf["manifest_version"], 3)
        self.assertEqual(mf["omnibox"]["keyword"], "ch")
        self.assertLessEqual(len(mf["commands"]), 4)
        for rel in (
            mf["icons"]["128"],
            mf["side_panel"]["default_path"],
            mf["background"]["service_worker"],
            mf["devtools_page"],
            "sidepanel.css",
            "sidepanel.js",
            "devtools.js",
            "devtools-panel.html",
            "devtools-panel.js",
        ):
            self.assertTrue((COMPANION / rel).is_file(), f"Missing {rel}")

        if node := shutil.which("node"):
            for js in (*NEWTAB.glob("*.js"), *COMPANION.glob("*.js")):
                r = subprocess.run([node, "--check", str(js)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"{js.name}: {r.stderr}")

    def test_newtab_dom_ids_exist(self):
        html = (NEWTAB / "newtab.html").read_text(encoding="utf-8")
        js = (NEWTAB / "newtab.js").read_text(encoding="utf-8")
        html_ids = set(re.findall(r'id="([^"]+)"', html))
        js_ids = set(re.findall(r'getElementById\("([^"]+)"\)', js))
        self.assertEqual(sorted(js_ids - html_ids), [])

    def test_webapp_resolution_and_caddy_routes(self):
        mod = load_webapp()
        with tempfile.TemporaryDirectory() as tmp:
            routes = Path(tmp) / "proxy-routes.json"
            routes.write_text(json.dumps({"tokoku": 8000}))
            old = mod.PROXY_ROUTES
            try:
                mod.PROXY_ROUTES = routes
                self.assertEqual(mod.resolve_url("ai"), "https://ai.localhost")
                self.assertEqual(mod.resolve_url("tokoku"), "https://tokoku.localhost")
                self.assertEqual(mod.resolve_url("5173"), "http://127.0.0.1:5173")
                cmd = mod.build_command("tokoku", profile="Profile 2", browser_path="/usr/bin/chromium")
                self.assertEqual(cmd, [
                    "/usr/bin/chromium",
                    "--app=https://tokoku.localhost",
                    "--class=chino-webapp-tokoku",
                    "--profile-directory=Profile 2",
                ])
            finally:
                mod.PROXY_ROUTES = old


if __name__ == "__main__":
    unittest.main()
