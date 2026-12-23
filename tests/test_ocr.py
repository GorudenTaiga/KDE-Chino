"""Salin teks dari layar: area dipilih, teksnya masuk clipboard."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "home/.local/bin/chino-salin-teks"
LINES = ["Pesanan Anda sudah dikirim pagi ini.", "The build finished without errors.", "Total: Rp 125.000"]
SHOT = """#!/usr/bin/python3
import os, pathlib, shutil, sys, time
args = sys.argv[1:]
open(os.environ["LOG"], "a").write("spectacle " + " ".join(args) + "\\n")
picture = os.environ.get("GAMBAR")
if os.environ.get("TERBUKA") and not {"-i", "--new-instance"} & set(args): sys.exit(0)  # diserahkan ke Spectacle yang sudah terbuka
if os.environ.get("LAMA"): time.sleep(float(os.environ["LAMA"]))
if picture: shutil.copy(picture, args[args.index("-o") + 1])
sys.exit(int(os.environ.get("KODE", "0")))
"""


@unittest.skipUnless(shutil.which("tesseract") and shutil.which("magick"), "butuh tesseract")
class CopyTextTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.log, self.clip, self.run_dir = self.tmp / "log", self.tmp / "clip", self.tmp / "run"
        self.log.touch()
        self.run_dir.mkdir()
        self.fake("spectacle", SHOT)
        self.fake("wl-copy", '#!/bin/sh\ncat > "$CLIP"\nsleep 3 &\n')  # wl-copy asli tetap hidup di latar
        for name in ("busctl", "notify-send"):
            self.fake(name, '#!/bin/sh\necho "${0##*/} $*" >> "$LOG"\n')

    def fake(self, name, text):
        folder = self.tmp / "bin"
        folder.mkdir(exist_ok=True)
        (folder / name).write_text(text)
        (folder / name).chmod(0o755)

    def picture(self, text, ink="#cdd6f4", paper="#1e1e2e", size=13):
        path = self.tmp / "gambar.png"
        subprocess.run(["magick", "-background", paper, "-fill", ink, "-font", "Noto-Sans-Regular", "-pointsize", str(size),
                        f"label:{text}", "-bordercolor", paper, "-border", "12", path], check=True)
        return path

    def run_script(self, picture=None, **env):
        r = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True, timeout=25, env={
            **os.environ, "PATH": f"{self.tmp}/bin:/usr/bin", "LOG": str(self.log), "CLIP": str(self.clip),
            "XDG_RUNTIME_DIR": str(self.run_dir), "TMPDIR": str(self.tmp), "GAMBAR": str(picture or ""), **env})
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(list(self.run_dir.rglob("*.png")) + list(self.run_dir.glob("chino-teks-*")), [])  # gambar layar tidak pernah tertinggal
        return r

    def told(self, prefix="busctl"):
        return [l for l in self.log.read_text().splitlines() if l.startswith(prefix)]

    def test_small_text_on_dark_and_light(self):
        for ink, paper in (("#cdd6f4", "#1e1e2e"), ("#222222", "#ffffff"), ("#a6adc8", "#313244")):
            with self.subTest(paper=paper):
                self.clip.unlink(missing_ok=True)
                self.assertEqual(self.run_script(self.picture("\\n".join(LINES), ink, paper)).returncode, 0)
                self.assertEqual(self.clip.read_text().splitlines(), LINES)
        self.assertIn("disalin", self.told()[0])

    def test_picture_stays_in_memory(self):
        self.run_script(self.picture("Halo"))
        target = re.search(r"-o (\S+)", self.log.read_text())[1]
        self.assertTrue(target.startswith(str(self.run_dir)))  # RAM, bukan disk

    def test_works_while_spectacle_is_open(self):
        self.run_script(self.picture("Halo semuanya"), TERBUKA="1")
        self.assertEqual(self.clip.read_text().strip(), "Halo semuanya")

    def test_second_press_while_selecting_is_ignored(self):
        env = {**os.environ, "PATH": f"{self.tmp}/bin:/usr/bin", "LOG": str(self.log), "CLIP": str(self.clip), "XDG_RUNTIME_DIR": str(self.run_dir),
               "GAMBAR": str(self.picture("Halo semuanya")), "LAMA": "1.5"}
        first = subprocess.Popen([sys.executable, SCRIPT], env=env)
        self.addCleanup(first.kill)
        deadline = time.time() + 8
        while not self.told("spectacle"):
            self.assertLess(time.time(), deadline)
            time.sleep(0.02)
        self.assertEqual(subprocess.run([sys.executable, SCRIPT], env=env, timeout=10).returncode, 0)
        self.assertEqual(first.wait(15), 0)
        self.assertEqual(len(self.told("spectacle")), 1)
        self.assertEqual(self.clip.read_text().strip(), "Halo semuanya")

    def test_cancelled_selection_is_silent(self):
        for code in ("0", "1"):
            r = self.run_script(None, KODE=code)
            self.assertEqual(r.returncode, 0)
        self.assertFalse(self.clip.exists())
        self.assertEqual(self.told() + self.told("notify-send"), [])

    def test_no_text(self):
        blank = self.tmp / "kosong.png"
        subprocess.run(["magick", "-size", "300x80", "xc:#1e1e2e", blank], check=True)
        self.run_script(blank)
        self.assertFalse(self.clip.exists())  # isi clipboard lama tetap
        self.assertIn("Tidak ada teks", self.told()[0])

    def test_failure_is_told(self):
        self.fake("tesseract", "#!/bin/sh\necho 'data rusak' >&2\nexit 1\n")
        self.assertNotEqual(self.run_script(self.picture("Halo")).returncode, 0)
        self.assertFalse(self.clip.exists())
        self.assertIn("data rusak", self.told("notify-send")[0])

    def test_shortcut_and_packages(self):
        rows = [r for r in json.loads((ROOT / "layout/kde.json").read_text()) if r["group"][-1] == "chino-salin-teks.desktop"]
        self.assertEqual([(r["key"], r["value"]) for r in rows], [("_launch", "Meta+Shift+C")])
        self.assertIn("Exec=@HOME@/.local/bin/chino-salin-teks\n", (ROOT / "home/.local/share/applications/chino-salin-teks.desktop").read_text())
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        listed = subprocess.run(["git", "-C", ROOT, "grep", "-lw", "tesseract-data-ind"], capture_output=True, text=True).stdout
        self.assertTrue(listed)


if __name__ == "__main__":
    unittest.main()
