"""Petunjuk di terminal: panah di menu riwayat, daftar flatpak, dan papan saat prompt kosong."""
import importlib.util
import json
import os
import shlex
import shutil
import sqlite3
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = Path.home() / ".local/share/zsh/plugins/zsh-autocomplete"
APPS = """org.mozilla.firefox\tFirefox\tFast, Private & Safe Web Browser
one.ablaze.floorp\tFloorp\tCustomizable Firefox-based browser from Japan
com.valvesoftware.Steam\tSteam\tLauncher for the Steam software distribution service
org.mozilla.firefox\tFirefox\tFast, Private & Safe Web Browser
"""


class Zsh(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        shutil.copy(ROOT / "home/.zshrc", self.home / ".zshrc")
        shutil.copytree(ROOT / "home/.config/zsh", self.home / ".config/zsh")
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        self.work = self.home / "kerja"
        self.work.mkdir()

    def zsh(self, code, **extra):
        env = {"HOME": str(self.home), "ZDOTDIR": str(self.home), "PATH": os.environ["PATH"], "TERM": "dumb",
               "USER": "uji", "LANG": "C.UTF-8", "FASTFETCH_SHOWN": "1", **extra}
        r = subprocess.run(["zsh", "-ic", f"cd {shlex.quote(str(self.work))}; print -r -- MULAI; {code}"],
                           env=env, capture_output=True, text=True, timeout=60)
        return r.stdout.split("MULAI\n", 1)[1].strip()


class MenuTest(Zsh):
    def setUp(self):
        super().setUp()
        if not PLUGIN.is_dir():
            self.skipTest("zsh-autocomplete tidak terpasang")
        target = self.home / ".local/share/zsh/plugins/zsh-autocomplete"
        target.parent.mkdir(parents=True)
        target.symlink_to(PLUGIN)

    def test_arrows_move_the_cursor_not_the_choice(self):
        out = self.zsh("for k in '^[[D' '^[OD' '^[[C' '^[OC'; do bindkey -M menuselect $k; done")
        self.assertEqual([line.split()[-1] for line in out.splitlines()],
                         [".backward-char", ".backward-char", ".forward-char", ".forward-char"])

    def test_slow_completions_get_more_than_a_second(self):
        self.assertEqual(self.zsh("zstyle -s ':autocomplete:x' timeout t; print -r -- $t"), "3")

    def test_hint_is_drawn_after_the_plugin_clears_the_area(self):
        out = self.zsh("functions '.autocomplete:async:complete:callback' _chino_autocomplete_callback")
        self.assertIn("_chino_hint_show", out)
        self.assertIn("zasync reply complete", out)


class HandedOverTest(Zsh):
    """Perintah yang dititipkan chino-proyek ke terminal baru."""

    def test_not_passed_on_to_programs(self):
        r = self.zsh("echo ${+CHINO_JALANKAN}${+CHINO_SIAPKAN}; echo $_chino_titip", CHINO_JALANKAN="npm run dev")
        self.assertEqual(r.split(), ["00", "npm", "run", "dev"])


class FlatpakTest(Zsh):
    def setUp(self):
        super().setUp()
        self.calls = self.home / "panggilan"
        fake = self.bin / "flatpak"
        fake.write_text(f"#!/bin/sh\necho x >> {self.calls}\ncat <<'D'\n{APPS}D\n")
        fake.chmod(0o755)
        self.cache = self.home / ".cache/zsh/flatpak-apps.tsv"

    def find(self, word):
        return self.zsh(f"_chino_flatpak_find '{word}'; print -rl -- $reply").splitlines()

    def test_finds_by_name_anywhere_without_duplicates(self):
        self.assertEqual(self.find("fire"), ["org.mozilla.firefox\tFast, Private & Safe Web Browser"])
        self.assertEqual(len(self.find("STEAM")), 1)

    def test_falls_back_to_the_description(self):
        self.assertEqual([x.split("\t")[0] for x in self.find("japan")], ["one.ablaze.floorp"])

    def test_special_characters_are_plain_text(self):
        self.assertEqual(self.find("*["), [])
        self.assertEqual(self.find("firefox$"), [])

    def test_empty_word_lists_everything(self):
        self.assertEqual(len(self.find("")), 3)

    def test_list_is_kept_and_refreshed_after_a_day(self):
        self.find("fire")
        self.find("fire")
        self.assertEqual(self.calls.read_text().count("x"), 1)
        old = time.time() - 2 * 86400
        os.utime(self.cache, (old, old))
        self.find("fire")
        end = time.time() + 5
        while self.calls.read_text().count("x") < 2 and time.time() < end:
            time.sleep(0.05)
        self.assertEqual(self.calls.read_text().count("x"), 2)

    def test_failed_download_does_not_erase_the_list(self):
        self.find("fire")
        (self.bin / "flatpak").write_text("#!/bin/sh\nexit 1\n")
        os.utime(self.cache, (1, 1))
        self.assertEqual(len(self.find("fire")), 1)
        time.sleep(0.5)
        self.assertEqual(len(self.find("fire")), 1)


class FlagTest(Zsh):
    def setUp(self):
        super().setUp()
        values = [{"value": "-B", "description": "tanpa pyc"}, {"value": "--all", "description": "semua"},
                  {"value": "-a", "description": "semua"}, {"value": "-m", "description": "modul\tpython"},
                  {"value": "--polos"}, {"value": "berkas.py", "description": "bukan parameter"}]
        self.args = self.home / "argumen"
        fake = self.bin / "carapace"
        fake.write_text(f"""#!/bin/sh
[ "$1" = _carapace ] && {{ echo '_carapace_completer() {{ : }}'; exit; }}
printf '[%s]' "$@" > {self.args}
cat <<'D'
{json.dumps({"values": values})}
D
""")
        fake.chmod(0o755)

    def flags(self, *words):
        line = " ".join(shlex.quote(w) for w in words)
        return self.zsh(f"_chino_flags {line}; print -rl -- $reply").splitlines()

    def test_short_and_long_form_share_one_line(self):
        self.assertIn("-a\t-a, --all\tsemua", self.flags("ls"))
        self.assertFalse([x for x in self.flags("ls") if x.startswith("--all")])

    def test_only_parameters_with_clean_text(self):
        out = self.flags("ls")
        self.assertIn("-m\t-m\tmodul python", out)
        self.assertIn("--polos\t--polos\t", [x + "\t" if x.count("\t") < 2 else x for x in out])
        self.assertFalse([x for x in out if "berkas" in x])

    def test_common_python_parameters_come_first(self):
        self.assertTrue(self.flags("python3")[0].startswith("-m\t"))
        self.assertTrue(self.flags("ls")[0].startswith("-B\t"))

    def test_words_before_the_cursor_are_passed_on(self):
        self.flags("/usr/bin/git", "commit", "dua kata")
        self.assertEqual(self.args.read_text(), "[git][export][git][commit][dua kata][-]")


class HintTest(Zsh):
    def setUp(self):
        super().setUp()
        self.db = self.home / ".atuin/data/history.db"
        self.db.parent.mkdir(parents=True)
        with sqlite3.connect(self.db) as con:
            con.execute("create table history (id integer primary key, timestamp integer, exit integer, command text, cwd text, deleted_at integer)")
        con.close()

    def ran(self, command, times=1, cwd=None, code=0):
        with sqlite3.connect(self.db) as con:
            for _ in range(times):
                con.execute("insert into history (timestamp, exit, command, cwd) values (?,?,?,?)",
                            (time.time_ns(), code, command, str(cwd or self.work)))
        con.close()

    def hint(self):
        return self.zsh("_chino_hint_lines; print -rl -- $reply")

    def test_frequent_commands_of_this_folder(self):
        self.ran("git push", 3)
        self.ran("just uji", 2)
        self.ran("gagal", 9, code=1)
        self.ran("di tempat lain", 9, cwd="/tmp")
        self.ran("cd ..", 9)
        first = self.hint().splitlines()[0]
        self.assertTrue(first.startswith("Sering di folder ini"), first)
        self.assertLess(first.index("git push"), first.index("just uji"))
        for no in ("gagal", "tempat lain", "cd .."):
            self.assertNotIn(no, first)

    def test_new_folder_uses_frequent_commands_elsewhere(self):
        self.ran("chino doctor", 2, cwd="/tmp")
        first = self.hint().splitlines()[0]
        self.assertTrue(first.startswith("Sering dipakai"), first)
        self.assertIn("chino doctor", first)

    def test_long_multiline_and_secret_commands_are_not_shown(self):
        self.ran("x" * 60, 5)
        self.ran("a\nb", 5)
        self.ran("export API_KEY=abc", 5)
        self.ran("mysql -p --password=abc", 5)
        self.ran("ff", 1)
        out = self.hint()
        self.assertIn("ff", out)
        for no in ("xxxx", "a\nb", "abc"):
            self.assertNotIn(no, out)

    def test_quote_in_folder_name(self):
        self.work = self.home / "it's"
        self.work.mkdir()
        self.ran("ff")
        self.assertIn("Sering di folder ini  ff", self.hint())

    def test_project_files(self):
        for name, text, want in (("compose.yaml", "", "docker compose up -d"), ("go.mod", "", "go run ."),
                                 ("artisan", "", "php artisan serve"), ("justfile", "", "just --list"),
                                 ("package.json", json.dumps({"scripts": {"dev": "vite"}}), "npm run dev")):
            with self.subTest(name):
                f = self.work / name
                f.write_text(text)
                self.assertIn(want, self.hint())
                f.unlink()

    def test_package_manager_follows_the_lock_file(self):
        (self.work / "package.json").write_text('{"scripts": {"dev": "vite"}}')
        (self.work / "pnpm-lock.yaml").touch()
        self.assertIn("pnpm run dev", self.hint())

    def test_always_offers_something(self):
        self.db.unlink()
        self.assertTrue(self.hint())
        self.assertFalse(self.db.exists())


class DiscordTest(unittest.TestCase):
    def test_idle_status_does_not_repeat_the_name(self):
        spec = importlib.util.spec_from_file_location("rpc", ROOT / "home/.local/bin/chino-discord-rpc.py")
        rpc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rpc)
        saved = ROOT / "home/.config/chino-rpc-config.json"
        for cfg in (rpc.load_config(Path("/tidak/ada")), rpc.load_config(saved)):
            cfg["display"]["idle_fallback"] = True
            act = rpc.get_idle_activity(cfg)
            self.assertEqual(len({act["name"], act["details"], act["state"]}), 3, act)


if __name__ == "__main__":
    unittest.main()
