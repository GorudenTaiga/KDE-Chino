import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from collections import namedtuple
from pathlib import Path
from unittest import mock

from chinolib import doctor

Usage = namedtuple("Usage", "total used free")


class DoctorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        env = mock.patch.dict(os.environ, {"PATH": f"{self.bin}:/usr/bin", "GIT_CONFIG_GLOBAL": "/dev/null"})
        env.start()
        self.addCleanup(env.stop)

    def fake(self, name, body):
        (self.bin / name).write_text("#!/bin/sh\n" + body)
        (self.bin / name).chmod(0o755)
        return self.bin / name

    def bad(self, check, *words):
        self.assertFalse(check.ok, check)
        self.assertTrue(check.fix, "harus ada perintah perbaikan")
        for w in words:
            self.assertIn(w, check.text + check.fix)

    def test_swap(self):
        swaps = self.tmp / "swaps"
        swaps.write_text("Filename\tType\tSize\tUsed\tPriority\n")
        self.bad(doctor.swap(swaps), "zram")
        swaps.write_text(swaps.read_text() + "/dev/zram0 partition 8126460 1024 100\n")
        self.assertTrue(doctor.swap(swaps).ok)
        self.assertIn("7,7 GB", doctor.swap(swaps).text)

    def test_disk(self):
        for free, ok in ((9, False), (11, True)):
            with mock.patch("shutil.disk_usage", return_value=Usage(100 * 2**30, 0, free * 2**30)):
                check = doctor.disk()
            self.assertEqual(check.ok, ok)
        with mock.patch("shutil.disk_usage", return_value=Usage(100 * 2**30, 0, 9 * 2**30)):
            self.bad(doctor.disk(), "9,0 GB", "paccache")

    def test_backup(self):
        script = self.fake("chino-backup", "echo 'Backup terakhir: kemarin'\n")
        self.assertTrue(doctor.backup(script).ok)
        self.fake("chino-backup", "echo 'Belum pernah ada backup yang berhasil.'; exit 1\n")
        self.bad(doctor.backup(script), "Belum pernah", "chino-backup")
        self.bad(doctor.backup(self.tmp / "tidak-ada"), "chino apply")

    def test_acer(self):
        self.assertIsNone(doctor.acer(self.tmp))  # laptop lain
        conf = self.tmp / "etc/modprobe.d/chino-acer.conf"
        conf.parent.mkdir(parents=True)
        conf.touch()
        self.bad(doctor.acer(self.tmp), "reboot")
        hwmon = self.tmp / "sys/class/hwmon/hwmon4"
        hwmon.mkdir(parents=True)
        (hwmon / "name").write_text("acer\n")
        self.bad(doctor.acer(self.tmp), "reboot")  # tanpa kendali kipas
        (hwmon / "pwm1").touch()
        self.assertTrue(doctor.acer(self.tmp).ok)

    def test_boot(self):
        root = self.tmp / "akar"
        note = root / "var/lib/chino/boot/terpasang"
        for folder in (note, root / "boot/chino", root / "etc/mkinitcpio.d", root / "etc/kernel"):
            folder.mkdir(parents=True)
        (root / "boot/vmlinuz-linux").write_text("kernel")
        (root / "etc/kernel/cmdline").write_text("root=x rw\n")
        (root / "etc/kernel/cmdline-chino").write_text("root=x rw quiet splash plymouth.use-simpledrm\n")
        for name in ("chino", "aman"):
            (note / f"arch-{name}").write_text(hashlib.sha256(b"kernel").hexdigest())
        preset = root / "etc/mkinitcpio.d/linux.preset"
        preset.write_text("PRESETS=('default')\n")
        self.assertIsNone(doctor.boot(root))  # belum dipasang: bukan masalah
        preset.write_text("# >>> boot chino\n")
        self.bad(doctor.boot(root), "tidak terpasang")
        with mock.patch("os.path.ismount", return_value=True):
            self.assertTrue(doctor.boot(root).ok, doctor.boot(root).text)
            with mock.patch("shutil.disk_usage", return_value=mock.Mock(free=20 * 2**20)):
                self.bad(doctor.boot(root), "ruang")
            (root / "etc/kernel/cmdline").write_text("root=y rw\n")
            self.bad(doctor.boot(root), "parameter", "boot_chino.py pasang")
            (root / "boot/vmlinuz-linux").write_text("kernel baru")
            self.bad(doctor.boot(root), "Jangan reboot", "mkinitcpio -P", "boot-periksa")
            (note / "arch-chino").unlink()  # pembuatannya gagal dan pacman sudah menghapus yang lama
            self.bad(doctor.boot(root), "Jangan reboot")

    def test_services(self):
        self.fake("systemctl", 'for a; do l=$a; done\necho LoadState=loaded; echo UnitFileState=enabled; echo ConditionResult=yes\n'
                               'case $l in mati*) echo ActiveState=failed;; *) echo ActiveState=active;; esac\n')
        good, broken = doctor.services({"user": ["a.service"], "system": ["mati"], "nvidia": []})
        self.assertTrue(good.ok)
        self.bad(broken, "mati", "chino system")

    def test_ollama_off_is_not_a_problem(self):
        self.fake("systemctl", "exit 3\n")
        check = doctor.ollama()
        self.assertTrue(check.ok)
        self.assertIn("mati", check.text)

    def git(self, *cmd, cwd):
        subprocess.run(["git", "-c", "user.name=u", "-c", "user.email=u@example.com", *cmd], cwd=cwd, check=True, capture_output=True)

    def test_repo_unpushed_and_dirty(self):
        remote, repo = self.tmp / "remote", self.tmp / "repo"
        subprocess.run(["git", "init", "-q", "--bare", remote], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
        self.git("commit", "--allow-empty", "-m", "a", cwd=repo)
        self.bad(doctor.git(repo), "git push")
        self.git("remote", "add", "origin", str(remote), cwd=repo)
        self.git("push", "-u", "origin", "main", cwd=repo)
        self.assertTrue(doctor.git(repo).ok)
        self.git("commit", "--allow-empty", "-m", "b", cwd=repo)
        self.bad(doctor.git(repo), "1 commit", "git push")
        (repo / "x").write_text("x")
        self.bad(doctor.git(repo), "belum di-commit")

    def test_differences(self):
        self.assertTrue(doctor.differences(0).ok)
        self.bad(doctor.differences(3), "3", "chino sync", "chino apply")

    def test_aur_debug(self):
        self.assertTrue(doctor.aur_debug(["yay-bin", "spotify"]).ok)
        self.bad(doctor.aur_debug(["foo-debug", "bar"]), "foo-debug", "pacman -Rns")

    def test_json_matches_the_text(self):
        home = self.tmp / "home"
        (home / ".config").mkdir(parents=True)
        env = {**os.environ, "HOME": str(home), "CHINO_ROOT": str(self.tmp), "XDG_CONFIG_HOME": str(home / ".config")}
        chino = Path(doctor.__file__).resolve().parent.parent / "chino"
        plain, data = (subprocess.run([chino, "doctor", *extra], env=env, capture_output=True, text=True, timeout=60)
                       for extra in ([], ["--json"]))
        rows = json.loads(data.stdout)
        self.assertEqual(plain.returncode, data.returncode)
        self.assertEqual("\n".join(str(doctor.Check(r["name"], r["ok"], r["text"], r["fix"])) for r in rows), plain.stdout.strip())
        self.assertEqual({r["name"] for r in rows if r["note"]}, {"Repo", "Isi laptop"})
        self.assertGreater(len(rows), 10)


if __name__ == "__main__":
    unittest.main()
