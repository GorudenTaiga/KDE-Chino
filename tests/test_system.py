"""`chino system` dan `chino install` dengan program palsu; tidak ada sudo atau systemd asli yang dipanggil."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVICE = """#!/bin/sh
echo "systemctl $*" >> "$LOG"
case "$*" in
  *try-restart*ollama*) exit 5;;
  *show*) for a; do last=$a; done
     case "$last" in tidak-ada*|ollama) echo LoadState=not-found; exit;; esac
     case "$last" in saat-boot*) echo LoadState=loaded; echo UnitFileState=disabled; echo ActiveState=inactive; exit;; esac
     echo LoadState=loaded; echo UnitFileState=enabled; echo ConditionResult=yes
     if [ "$last" = "$DOWN" ] ; then echo ActiveState=failed; else echo ActiveState=active; fi;;
esac
"""


class SystemTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.repo, self.root, self.home, self.bin = (self.tmp / n for n in ("repo", "akar", "rumah", "bin"))
        for d in (self.repo, self.root, self.home, self.bin):
            d.mkdir()
        shutil.copy(ROOT / "chino", self.repo)
        shutil.copytree(ROOT / "chinolib", self.repo / "chinolib", ignore=shutil.ignore_patterns("__pycache__"))
        (self.repo / "manifest.toml").write_text(
            '[services]\nuser = ["satu.service"]\nsystem = ["earlyoom", "tidak-ada"]\nnvidia = []\nboot = ["saat-boot"]\n')
        self.put("system/etc/default/earlyoom", "baru\n")
        self.put("system/etc/systemd/zram-generator.conf", "zram\n")
        self.put("home/.config/a", "a\n")
        self.put("packages/inti.txt", "kitty\naur/gagal\naur/sukses\n")
        self.log = self.tmp / "log"
        self.log.touch()
        self.fake("systemctl", SERVICE)
        self.fake("sudo", '#!/bin/sh\necho "sudo $*" >> "$LOG"\nexec "$@"\n')
        self.fake("id", "#!/bin/sh\necho kelompok docker\n")
        self.fake("pacman", '#!/bin/sh\necho "pacman $*" >> "$LOG"\n')
        self.fake("yay", '#!/bin/sh\necho "yay $*" >> "$LOG"\ncase "$*" in *gagal*) exit 1;; esac\n')
        # Sama seperti aslinya: --add-service dan --add-port tidak boleh dalam satu perintah.
        self.fake("firewall-cmd", '#!/bin/sh\necho "firewall-cmd $*" >> "$LOG"\n'
                                  'case "$*" in *--add-service*--add-port*|*--add-port*--add-service*) exit 2;; esac\n')
        for name in ("sysctl", "chsh", "uv", "nvim", "code", "flatpak", "modprobe", "usermod"):
            self.fake(name, f'#!/bin/sh\necho "{name} $*" >> "$LOG"\n')

    def put(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def fake(self, name, text):
        (self.bin / name).write_text(text)
        (self.bin / name).chmod(0o755)

    def chino(self, *args, answer="", down=""):
        env = {"PATH": f"{self.bin}:/usr/bin", "HOME": str(self.home), "LANG": "C.UTF-8", "LOG": str(self.log), "DOWN": down,
               "SHELL": "/usr/bin/zsh", "USER": "uji", "CHINO_ROOT": str(self.root), "PYTHONDONTWRITEBYTECODE": "1"}
        r = subprocess.run([self.repo / "chino", *args], env=env, input=answer, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_system_dry_run_needs_no_sudo(self):
        code, out = self.chino("system", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("etc/default/earlyoom", out)
        self.assertNotIn("sudo", self.log.read_text())
        self.assertFalse((self.root / "etc").exists())

    def test_system_installs_backs_up_and_restarts(self):
        old = self.root / "etc/default/earlyoom"
        old.parent.mkdir(parents=True)
        old.write_text("lama\n")
        code, out = self.chino("system", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(old.read_text(), "baru\n")
        self.assertEqual(old.stat().st_mode & 0o777, 0o644)
        (saved,) = (self.home / ".local/state/chino/backup").rglob("earlyoom")
        self.assertEqual(saved.read_text(), "lama\n")
        log = self.log.read_text()
        self.assertIn("sudo systemctl restart earlyoom", log)
        self.assertIn("--add-service=kdeconnect", log)
        self.assertIn("--add-port=53317/udp", log)
        self.assertNotIn("swapoff", log)
        self.assertIn("reboot", out)
        self.assertIn("tidak-ada", out)

    @unittest.skipUnless(shutil.which("node"), "butuh node")
    def test_polkit_rule_only_allows_starting_ollama(self):
        rule = (ROOT / "system/usr/local/share/polkit-1/rules.d/49-chino-ollama.rules").read_text()
        ok = {"id": "org.freedesktop.systemd1.manage-units", "unit": "ollama.service", "verb": "start",
              "local": True, "active": True, "group": "wheel"}
        cases = [({}, "YES"), ({"verb": "stop"}, None), ({"verb": "restart"}, None), ({"unit": "docker.service"}, None),
                 ({"unit": "ollama.service.evil"}, None), ({"active": False}, None), ({"local": False}, None),
                 ({"group": "users"}, None), ({"id": "org.freedesktop.systemd1.manage-unit-files"}, None)]
        code = """const polkit = {Result: {YES: "YES"}, addRule: f => { globalThis.rule = f }}
            %s
            const out = %s.map(c => rule({id: c.id, lookup: k => c[k]},
                {local: c.local, active: c.active, isInGroup: g => g === c.group}) ?? null)
            console.log(JSON.stringify(out))""" % (rule, json.dumps([{**ok, **c} for c, _ in cases]))
        out = subprocess.run(["node", "-e", code], capture_output=True, text=True)
        self.assertEqual(json.loads(out.stdout or "null"), [want for _, want in cases], out.stderr)

    def test_firewall_opens_service_and_ports(self):
        self.chino("system", "--yes")
        calls = [line for line in self.log.read_text().splitlines() if line.startswith("firewall-cmd")]
        self.assertEqual(calls, ["firewall-cmd --permanent --add-service=kdeconnect",
                                 "firewall-cmd --permanent --add-port=53317/tcp --add-port=53317/udp",
                                 "firewall-cmd --reload"])

    def test_new_polkit_rule_is_loaded(self):
        self.put("system/usr/local/share/polkit-1/rules.d/49-chino-ollama.rules", "x\n")
        self.chino("system", "--yes")
        self.assertIn("sudo systemctl try-restart polkit", self.log.read_text())

    def acer(self, product):
        with (self.repo / "manifest.toml").open("a") as f:
            f.write('[[only]]\nproduct = "Nitro ANV16-71"\npath = ["usr/local/lib/chino/*", "etc/modprobe.d/chino-acer.conf"]\n')
        self.put("system/usr/local/lib/chino/acer-control", "#!/bin/sh\n")
        (self.repo / "system/usr/local/lib/chino/acer-control").chmod(0o755)
        self.put("system/etc/modprobe.d/chino-acer.conf", "options\n")
        dmi = self.root / "sys/class/dmi/id/product_name"
        dmi.parent.mkdir(parents=True)
        dmi.write_text(product + "\n")
        code, out = self.chino("system", "--yes")
        self.assertEqual(code, 0, out)
        return out

    def test_acer_files_are_installed_on_this_model(self):
        out = self.acer("Nitro ANV16-71")
        script = self.root / "usr/local/lib/chino/acer-control"
        self.assertEqual(script.stat().st_mode & 0o777, 0o755)
        self.assertEqual((self.root / "etc/modprobe.d/chino-acer.conf").stat().st_mode & 0o777, 0o644)
        self.assertIn("sudo systemctl stop chino-fan", self.log.read_text())
        self.assertIn("Mode dan kipas Acer berlaku setelah reboot", out)

    def test_acer_files_are_skipped_on_other_laptops(self):
        out = self.acer("ThinkPad X1")
        self.assertFalse((self.root / "usr").exists())
        self.assertFalse((self.root / "etc/modprobe.d").exists())
        self.assertNotIn("cer", out)
        self.assertTrue((self.root / "etc/default/earlyoom").exists())

    def test_every_acer_file_is_limited_to_the_model(self):
        import tomllib
        from fnmatch import fnmatch
        (only,) = tomllib.loads((ROOT / "manifest.toml").read_text())["only"]
        names = [str(f.relative_to(ROOT / "system")) for f in (ROOT / "system").rglob("*") if f.is_file()]
        limited = {n for n in names if any(fnmatch(n, p) for p in only["path"])}
        self.assertEqual(limited, {n for n in names if "acer" in n or "chino-fan" in n})
        self.assertEqual(len(limited), 5)

    def test_system_without_ollama_reaches_the_end(self):
        self.put("system/etc/systemd/system/ollama.service.d/override.conf", "x\n")
        code, out = self.chino("system", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("enable saat-boot", self.log.read_text())

    def test_login_screen_is_enabled_but_not_started(self):
        code, out = self.chino("system", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("sudo systemctl enable saat-boot\n", self.log.read_text())
        self.assertNotIn("--now saat-boot", self.log.read_text())
        self.assertIn("saat-boot: mulai menyala setelah reboot", out)

    def test_system_stops_when_service_stays_down(self):
        code, out = self.chino("system", "--yes", down="earlyoom")
        self.assertEqual(code, 1, out)
        self.assertIn("earlyoom", out.splitlines()[-1])

    def test_system_refuses_without_answer(self):
        code, out = self.chino("system", answer="n\n")
        self.assertEqual(code, 0, out)
        self.assertNotIn("sudo", self.log.read_text())

    def test_install_continues_after_failed_aur_package(self):
        code, out = self.chino("install", "--yes")
        self.assertEqual(code, 1, out)
        log = self.log.read_text()
        self.assertIn("pacman -Syu --needed --noconfirm kitty", log)
        self.assertLess(log.index("yay -S --needed --noconfirm gagal"), log.index("yay -S --needed --noconfirm sukses"))
        self.assertIn("systemctl --user enable --now satu.service", log)
        self.assertEqual((self.home / ".config/a").read_text(), "a\n")
        end = out[out.index("Yang gagal"):]
        self.assertIn("gagal", end)
        self.assertNotIn("sukses", end)
        self.assertIn("chino system", out)

    def test_install_sets_theme_and_command_once(self):
        self.put("home/.local/bin/chino-theme", '#!/bin/sh\necho "tema $*" >> "$LOG"\necho "$1" > "$HOME/.config/chino-theme-state"\n')
        (self.repo / "home/.local/bin/chino-theme").chmod(0o755)
        self.chino("install", "--yes")
        self.assertEqual((self.home / ".local/bin/chino").resolve(), (self.repo / "chino").resolve())
        self.chino("install", "--yes")
        self.assertEqual(self.log.read_text().count("tema mocha"), 1)

    def test_apply_names_services_to_restart(self):
        self.put("home/.config/systemd/user/satu.service", "[Service]\n")
        code, out = self.chino("apply", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("systemctl --user daemon-reload && systemctl --user restart satu.service", out)

    def test_apply_with_new_arrangement_still_names_services(self):
        """Pesan susunan panel pernah menimpa manifest, sehingga apply berhenti dengan error di akhir."""
        (self.home / ".config").mkdir()
        (self.home / ".config/plasma-org.kde.plasma.desktop-appletsrc").write_text(
            "[Containments][1]\nItemGeometriesHorizontal=Applet-2:0,0,160,160,0;\nactivityId=a\nlastScreen=0\n"
            "location=0\nplugin=org.kde.plasma.folder\nwallpaperplugin=org.kde.image\n\n"
            "[Containments][1][Applets][2]\nimmutability=1\nplugin=org.kde.plasma.clearclock\n")
        self.put("layout/plasma.json", '{"desktops": [], "panels": []}')
        self.assertEqual(self.chino("sync")[0], 0)
        saved = json.loads((self.repo / "layout/plasma.json").read_text())
        saved["desktops"][0]["widgets"][0]["geometry"] = [16, 16, 160, 160]
        (self.repo / "layout/plasma.json").write_text(json.dumps(saved))
        self.put("home/.config/systemd/user/satu.service", "[Service]\n")
        code, out = self.chino("apply", "--yes")
        self.assertIn("ubah org.kde.plasma.clearclock", out)
        self.assertEqual(code, 0, out)
        self.assertIn("systemctl --user restart satu.service", out)

    def test_install_asks_before_overwriting(self):
        (self.home / ".config").mkdir()
        (self.home / ".config/a").write_text("suntingan saya\n")
        code, out = self.chino("install", answer="y\n")
        self.assertEqual((self.home / ".config/a").read_text(), "suntingan saya\n", out)
        self.assertIn("Terapkan?", out)

    def test_install_dry_run_changes_nothing(self):
        code, out = self.chino("install", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("kitty", out)
        self.assertNotRegex(self.log.read_text(), "sudo|yay|enable")
        self.assertFalse((self.home / ".config").exists())


if __name__ == "__main__":
    unittest.main()
