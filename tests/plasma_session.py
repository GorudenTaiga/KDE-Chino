"""Sesi Plasma terpisah tanpa layar untuk tes. Tidak menyentuh desktop atau home pengguna."""
import os
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path

from tests.fake_mouse import Mouse

NEEDED = ("kwin_wayland", "plasmashell", "dbus-daemon", "qdbus6", "dbus-update-activation-environment")


def available() -> bool:
    return all(shutil.which(p) for p in NEEDED)


class PlasmaSession:
    """`with PlasmaSession() as s: s.script("print(panels().length)")`"""

    def __init__(self, outputs: int = 1, prepare=None, timeout: float = 30):
        self.outputs, self.prepare, self.timeout = outputs, prepare, timeout
        self.procs = []

    def __enter__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="chino-plasma-"))
        self.home, self.run = self.tmp / "home", self.tmp / "run"
        for d in (self.home / ".config", self.home / ".local/share", self.home / ".cache", self.home / ".local/state"):
            d.mkdir(parents=True)
        self.run.mkdir(mode=0o700)
        self.log = open(self.tmp / "log", "w+")
        self.env = {
            "PATH": f"{self.home}/.local/bin:{os.environ['PATH']}", "USER": os.environ.get("USER", "uji"), "LANG": "C.UTF-8",
            "HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_DATA_HOME": str(self.home / ".local/share"), "XDG_CACHE_HOME": str(self.home / ".cache"),
            "XDG_STATE_HOME": str(self.home / ".local/state"), "XDG_RUNTIME_DIR": str(self.run),
            "XDG_CURRENT_DESKTOP": "KDE", "KDE_FULL_SESSION": "true", "KDE_SESSION_VERSION": "6",
            "QML_XHR_ALLOW_FILE_READ": "1", "QT_FORCE_STDERR_LOGGING": "1",
            "KWIN_WAYLAND_NO_PERMISSION_CHECKS": "1",  # untuk mouse tiruan
            # Tanpa bus sistem: layanan di sesi ini tidak boleh mengatur jaringan, daya, atau monitor asli.
            "DBUS_SYSTEM_BUS_ADDRESS": f"unix:path={self.run}/tidak-ada",
        }
        try:
            # KDE Connect akan mengumumkan diri ke jaringan; tidak perlu untuk tes.
            services = self.home / ".local/share/dbus-1/services"
            services.mkdir(parents=True)
            (services / "org.kde.kdeconnect.service").write_text(
                "[D-BUS Service]\nName=org.kde.kdeconnect\nExec=/usr/bin/false\n")
            if self.prepare:
                self.prepare(self.home)
            bus = f"unix:path={self.run}/bus"
            self._start("dbus-daemon", "--session", "--nofork", f"--address={bus}")
            self.env["DBUS_SESSION_BUS_ADDRESS"] = bus
            self._wait(lambda: (self.run / "bus").exists(), "bus")
            self.kwin = self._start("kwin_wayland", "--virtual", "--width", "1920", "--height", "1200",
                                    "--output-count", str(self.outputs), "--no-lockscreen", "--socket", "wl-uji")
            self._wait(lambda: (self.run / "wl-uji").exists(), "kwin")
            self.env.update(WAYLAND_DISPLAY="wl-uji", QT_QPA_PLATFORM="wayland")
            # Tanpa ini kactivitymanagerd tidak menemukan layar dan desktop tidak pernah muncul.
            subprocess.run(["dbus-update-activation-environment", "--all"], env=self.env, check=True,
                           stdout=self.log, stderr=self.log)
            self.start_shell()
        except BaseException:
            self.__exit__()
            raise
        return self

    def _start(self, *cmd):
        proc = subprocess.Popen(cmd, env=self.env, stdout=self.log, stderr=self.log, start_new_session=True)
        self.procs.append(proc)
        return proc

    def _wait(self, ready, what):
        end = time.monotonic() + self.timeout
        while time.monotonic() < end:
            if ready():
                return
            time.sleep(0.2)
        raise TimeoutError(f"{what} tidak siap; log:\n{self.output()[-2000:]}")

    def start_shell(self):
        self.shell = self._start("plasmashell", "--no-respawn")
        # Desktop layar yang tidak terhubung ikut terhitung, jadi jumlahnya bisa lebih banyak.
        def ready():
            code, out = self._call("print(desktops().length)")
            return code == 0 and out.strip().isdigit() and int(out) >= self.outputs
        self._wait(ready, "plasmashell")

    def mouse(self) -> Mouse:
        return Mouse(self.run / "wl-uji")

    def toggle_show_desktop(self):
        # Lewat pintasan, bukan showDesktop: KWin membatalkannya begitu pemanggil D-Bus-nya selesai.
        subprocess.run(["qdbus6", "org.kde.kglobalaccel", "/component/kwin",
                        "org.kde.kglobalaccel.Component.invokeShortcut", "Show Desktop"],
                       env=self.env, check=True, capture_output=True, timeout=10)

    def open_window(self, visibility: str, busy_title: bool = False):
        """Jendela kosong di layar pertama, misalnya "Maximized" atau "FullScreen"."""
        path = self.tmp / f"jendela-{visibility}.qml"
        path.write_text(f"""import QtQuick
import QtQuick.Window
Window {{ visibility: Window.{visibility}; color: "gray"; id: w; title: "uji"
    Timer {{ interval: 50; repeat: true; running: {str(busy_title).lower()}; onTriggered: w.title = "uji " + Date.now() }} }}
""")
        return self._start("qml6", str(path))

    def stop_shell(self):
        time.sleep(1)  # beri waktu Plasma menyimpan susunan
        self.shell.terminate()
        try:
            self.shell.wait(5)
        except subprocess.TimeoutExpired:
            # Kadang plasmashell menunggu thread-nya sendiri saat keluar. Di laptop, systemd mematikannya setelah batas waktu.
            self.shell.kill()
            self.shell.wait()

    def restart_shell(self):
        self.stop_shell()
        self.start_shell()

    def _call(self, js):
        try:
            r = subprocess.run(
                ["qdbus6", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", js],
                env=self.env, capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired:
            return 1, "plasmashell tidak menjawab dalam 10 detik"
        return r.returncode, r.stdout if r.returncode == 0 else r.stdout + r.stderr

    def script(self, js: str) -> str:
        code, out = self._call(js)
        if code:
            raise RuntimeError(out)
        return out

    def output(self) -> str:
        self.log.flush()
        return (self.tmp / "log").read_text(errors="ignore")

    def _mine(self):
        """Layanan yang dinyalakan lewat D-Bus sesi ini. KWin tidak terbaca di sini, jadi ada di self.procs."""
        mark = f"XDG_RUNTIME_DIR={self.run}".encode()
        for p in Path("/proc").glob("[0-9]*"):
            try:
                if mark in (p / "environ").read_bytes().split(b"\0"):
                    yield int(p.name)
            except OSError:
                pass

    def __exit__(self, *exc):
        for sig in (signal.SIGTERM, signal.SIGKILL):
            for pid in {*self._mine(), *(p.pid for p in self.procs if p.poll() is None)}:
                try:
                    os.kill(pid, sig)
                except ProcessLookupError:
                    pass
            end = time.monotonic() + 3
            while time.monotonic() < end and any(p.poll() is None for p in self.procs):
                time.sleep(0.1)
        for p in self.procs:
            p.wait()
        self.log.close()
        shutil.rmtree(self.tmp, ignore_errors=True)
