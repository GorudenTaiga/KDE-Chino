"""Plymouth sungguhan di jendela X terpisah. Tidak menyentuh layar, terminal, udev, atau jaringan laptop."""
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

NEEDED = ("bwrap", "plymouthd", "kwin_wayland", "Xwayland", "import", "dbus-daemon", "setpriv")
THEMES = "/usr/share/plymouth/themes"
FONTS = "/usr/share/fonts"


def available() -> bool:
    return all(shutil.which(p) for p in NEEDED)


class PlymouthSession:
    """`with PlymouthSession(folder_tema) as p: p.tell("show-splash"); p.shot(file)`"""

    def __init__(self, theme: Path, mode: str = "boot", size: tuple = (1920, 1200)):
        self.theme, self.mode, self.size, self.procs = Path(theme), mode, size, []

    def __enter__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="chino-plymouth-"))
        try:
            run = self.tmp / "run"
            run.mkdir(mode=0o700)
            self.log = open(self.tmp / "log", "w+")
            w, h = map(str, self.size)
            env = {"PATH": os.environ["PATH"], "HOME": str(self.tmp), "XDG_RUNTIME_DIR": str(run), "LANG": "C.UTF-8",
                   "DBUS_SYSTEM_BUS_ADDRESS": f"unix:path={run}/tidak-ada"}
            bus = env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={run}/bus"
            self._start("dbus-daemon", "--session", "--nofork", f"--address={bus}", env=env)
            self._wait(lambda: (run / "bus").exists(), "bus")
            # Izin khusus KWin menghapus pdeathsig; di dalam bwrap ia mati bersama ruangnya.
            self._start("bwrap", "--die-with-parent", "--unshare-pid", "--dev-bind", "/", "/", "--proc", "/proc", "kwin_wayland", "--virtual", "--width", w, "--height", h, "--no-lockscreen", "--socket", self.tmp.name, env=env)
            self._wait(lambda: (run / self.tmp.name).exists(), "kwin")
            read, write = os.pipe()
            self._start("Xwayland", "-noreset", "-geometry", f"{w}x{h}", "-displayfd", str(write), env={**env, "WAYLAND_DISPLAY": self.tmp.name}, pass_fds=(write,))
            os.close(write)
            self.display = ":" + os.read(read, 16).decode().strip()
            os.close(read)
            if self.display == ":":
                raise RuntimeError("Xwayland tidak jalan:\n" + self.output())
            self.sockets = self.tmp / "plymouth"
            (self.tmp / "kerja").mkdir()
            conf = self.tmp / "plymouthd.conf"
            conf.write_text(f"[Daemon]\nTheme={self.theme.name}\nShowDelay=0\n")
            font = subprocess.run(["/usr/lib/plymouth/plymouth-font-file", "Sans"], capture_output=True, text=True).stdout.strip()
            # Isinya disamakan dengan initramfs: satu font, dan label-freetype karena label-pango tidak ikut.
            box = ["bwrap", "--unshare-all", "--die-with-parent", "--uid", "0", "--gid", "0", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
                   "--tmpfs", "/tmp", "--ro-bind", "/tmp/.X11-unix", "/tmp/.X11-unix", "--tmpfs", "/run", "--tmpfs", "/var/log", "--tmpfs", "/home",
                   "--bind", str(self.tmp / "kerja"), "/tmp/kerja",
                   "--tmpfs", THEMES, "--ro-bind", str(self.theme), f"{THEMES}/{self.theme.name}", "--ro-bind", str(conf), "/etc/plymouth/plymouthd.conf",
                   "--tmpfs", FONTS, "--ro-bind", font, f"{FONTS}/Plymouth.ttf",
                   "--ro-bind", "/usr/lib/plymouth/label-freetype.so", "/usr/lib/plymouth/label-pango.so",
                   "--clearenv", "--setenv", "PATH", "/usr/bin", "--setenv", "DISPLAY", self.display, "--setenv", "HOME", "/tmp", "--setenv", "GDK_BACKEND", "x11"]
            # Perintah dibaca dari berkas karena socket Plymouth hanya ada di dalam ruang ini.
            # `script` memberi terminal palsu; Plymouth tidak mau jalan tanpa terminal.
            # Masukannya dibiarkan terbuka: terminal yang sudah tertutup membuat Plymouth berputar tanpa henti.
            inside = f"""mkfifo /tmp/kerja/masukan; exec 3<>/tmp/kerja/masukan
script -qfc 'exec plymouthd --no-daemon --debug --debug-file=/tmp/kerja/debug --no-boot-log --mode={self.mode} \
--tty=$(tty) --kernel-command-line="quiet splash"' /dev/null < /tmp/kerja/masukan > /dev/null & d=$!
for i in $(seq 50); do plymouth --ping && break; sleep 0.1; done
: > /tmp/kerja/siap
n=1; while kill -0 $d 2>/dev/null; do
  if [ -e /tmp/kerja/$n ]; then sh /tmp/kerja/$n; : > /tmp/kerja/$n.selesai; n=$((n+1)); else sleep 0.05; fi
done"""
            self.count = 0
            self.box = self._start(*box, "sh", "-c", inside, env=env)
            self._wait(lambda: (self.tmp / "kerja/siap").exists(), "plymouthd")
        except BaseException:
            self.__exit__()
            raise
        return self

    def _start(self, *cmd, env, **more):
        # Ikut berhenti walaupun tesnya dimatikan paksa.
        proc = subprocess.Popen(["setpriv", "--pdeathsig", "KILL", *cmd], env=env, stdin=subprocess.DEVNULL, stdout=self.log, stderr=self.log, start_new_session=True, **more)
        self.procs.append(proc)
        return proc

    def _wait(self, ready, what):
        end = time.monotonic() + 15
        while not ready():
            if time.monotonic() > end:
                raise TimeoutError(f"{what} tidak siap:\n{self.output()[-3000:]}")
            time.sleep(0.05)

    def tell(self, *args: str):
        """Jalankan `plymouth ARGS`, misalnya tell("display-message", "--text=halo")."""
        self.count += 1
        step = self.tmp / "kerja" / str(self.count)
        text = "plymouth " + " ".join("'" + a.replace("'", "'\\''") + "'" for a in args)
        step.with_suffix(".baru").write_text(text + ("" if args[0] != "ask-for-password" else " &") + "\n")
        step.with_suffix(".baru").rename(step)
        self._wait(lambda: Path(f"{step}.selesai").exists() or self.box.poll() is not None, " ".join(args))

    def cpu_seconds(self) -> float:
        """Waktu CPU plymouthd sejauh ini."""
        todo = [self.box.pid]
        while todo:
            pid = todo.pop(0)
            if Path(f"/proc/{pid}/comm").read_text().strip() == "plymouthd":
                f = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
                return (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")
            for task in Path(f"/proc/{pid}/task").iterdir():
                todo += (task / "children").read_text().split()
        raise RuntimeError("plymouthd tidak ditemukan")

    def shot(self, path: Path):
        r = subprocess.run(["import", "-display", self.display, "-window", "root", str(path)], timeout=15, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"potret layar gagal: {r.stderr.strip()[:300]}")

    def output(self) -> str:
        self.log.flush()
        debug = self.tmp / "kerja/debug"
        return (self.tmp / "log").read_text(errors="ignore") + (debug.read_text(errors="ignore") if debug.exists() else "")

    def __exit__(self, *_):
        for p in reversed(self.procs):
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
        self.log.close()
        shutil.rmtree(self.tmp, ignore_errors=True)
