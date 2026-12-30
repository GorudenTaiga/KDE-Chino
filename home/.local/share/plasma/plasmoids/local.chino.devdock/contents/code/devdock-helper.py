#!/usr/bin/env python3
"""Helper CLI for local.chino.devdock Plasma 6 widget.

Inspects & controls:
- ~/Projects/dev-env Docker Compose DB containers
- Ollama loaded models & NVIDIA GPU VRAM/temp
- Power profiles (powerprofilesctl)
- Work modes that set several of these at once (work_mode.py)
- Acer laptop mode & fans (acer-control, installed by `chino system`)
- Laptop & external monitor brightness (brightnessctl / ddcutil)
- Chino theme state
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

# Folder widget dicerminkan dari repo, jadi jangan tinggalkan __pycache__ di sana.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import work_mode  # noqa: E402

HOME = Path.home()
DEV_ENV_DIR = HOME / "Projects/dev-env"
COMPOSE_FILE = DEV_ENV_DIR / "docker-compose.yml"
ENV_FILE = DEV_ENV_DIR / ".env"
SERVICES = [
    {"name": "postgres", "container": "dev-postgres", "label": "PostgreSQL 18", "port": 5432},
    {"name": "mysql", "container": "dev-mysql", "label": "MySQL 8.4", "port": 3306},
    {"name": "sqlserver", "container": "dev-sqlserver", "label": "SQL Server 22", "port": 1433},
    {"name": "redis", "container": "dev-redis", "label": "Redis 7", "port": 6379},
    {"name": "mongo", "container": "dev-mongo", "label": "MongoDB 8", "port": 27017},
    {"name": "adminer", "container": "dev-adminer", "label": "Adminer UI", "port": 8080},
    {"name": "mailpit", "container": "dev-mailpit", "label": "Mailpit SMTP", "port": 8025},
    {"name": "minio", "container": "dev-minio", "label": "MinIO S3", "port": 9001},
    {"name": "dozzle", "container": "dev-dozzle", "label": "Dozzle Logs", "port": 8088},
    {"name": "qdrant", "container": "dev-qdrant", "label": "Qdrant Vector", "port": 6333},
]
CONTAINER_TO_SVC = {s["container"]: s["name"] for s in SERVICES}
WEB_SERVICES = {"adminer", "mailpit", "minio", "dozzle", "qdrant"}
KIRI_SOCK = Path("/run/kiri/docker.sock")
DOCKER_SOCK = Path("/run/docker.sock")
OLLAMA = "http://127.0.0.1:11434"
CACHE_DDC_FILE = HOME / ".cache/chino-devdock-ddc.json"

SYS = Path("/sys")
FAN_LEVEL = Path("/run/chino-fan-level")  # hanya ada selama kipas manual
ACER_CHOICE = HOME / ".local/state/chino/acer-mode.json"
BOOT_ID = Path("/proc/sys/kernel/random/boot_id")
ACER_CONTROL = "/usr/local/lib/chino/acer-control"
# Mode Acer -> mode daya KDE, supaya keduanya tidak berselisih
ACER_MODES = {
    "low-power": ("Hemat", "power-saver"),
    "quiet": ("Senyap", "power-saver"),
    "balanced": ("Seimbang", "balanced"),
    "balanced-performance": ("Performa", "performance"),
    "performance": ("Turbo", "performance"),
}
ACER_FANS = {"auto": "Otomatis", "50": "50%", "75": "75%", "100": "Maksimal"}


def run_cmd(cmd: list[str], timeout: int = 8, env: dict[str, str] | None = None) -> tuple[int, str, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
        return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()
    except Exception as e:
        return 1, "", str(e)


def _use_kiri() -> bool:
    """Utamakan Kiri bila terpasang dan tidak sedang memakai stub docker dari test."""
    if not shutil.which("kiri"):
        return False
    docker_bin = shutil.which("docker")
    if docker_bin and not docker_bin.startswith(("/usr/bin/", "/usr/lib/kiri/")):
        return False
    return True


def _kiri_env() -> dict[str, str]:
    return {**os.environ, "DOCKER_HOST": f"unix://{KIRI_SOCK}"}


def _engine_active() -> bool:
    if _use_kiri():
        return KIRI_SOCK.exists()
    return True


def ensure_container_engine() -> tuple[bool, str]:
    if not _use_kiri():
        return True, ""
    if KIRI_SOCK.exists():
        return True, ""
    rc, _, err = run_cmd(["systemctl", "start", "kiri.service"], timeout=10)
    if rc != 0:
        return False, err or "gagal menyalakan kiri.service"
    for _ in range(50):
        if KIRI_SOCK.exists():
            return True, ""
        time.sleep(0.1)
    return False, "soket kiri.service tidak muncul"


def maybe_stop_container_engine() -> None:
    if not _use_kiri() or not KIRI_SOCK.exists():
        return
    rc, out, _ = run_cmd(["kiri", "ps", "-q"], timeout=5, env=_kiri_env())
    if rc == 0 and not out.strip():
        run_cmd(["systemctl", "stop", "kiri.service"], timeout=8)
        maybe_stop_caddy()


def maybe_start_caddy(service_name: str = "") -> None:
    if not _use_kiri() or not shutil.which("caddy"):
        return
    if not service_name or service_name in WEB_SERVICES:
        if run_cmd(["systemctl", "is-active", "--quiet", "caddy.service"], timeout=2)[0] != 0:
            run_cmd(["systemctl", "start", "caddy.service"], timeout=5)


def maybe_stop_caddy() -> None:
    if not _use_kiri() or not shutil.which("caddy"):
        return
    if run_cmd(["systemctl", "is-active", "--quiet", "caddy.service"], timeout=2)[0] != 0:
        return
    routes_file = HOME / ".config/chino/proxy-routes.json"
    if routes_file.is_file():
        try:
            if json.loads(routes_file.read_text(encoding="utf-8")):
                return
        except (OSError, ValueError):
            pass
    if KIRI_SOCK.exists():
        rc, out, _ = run_cmd(["kiri", "ps", "--format", "{{.Names}}"], timeout=4, env=_kiri_env())
        if rc == 0 and any(f"dev-{w}" in out.splitlines() for w in WEB_SERVICES):
            return
    run_cmd(["systemctl", "stop", "caddy.service"], timeout=5)


def get_docker_info() -> tuple[list[dict], str]:
    use_kiri = _use_kiri()
    cli = "kiri" if use_kiri else "docker"
    if not shutil.which(cli):
        return [], f"{cli} not found"
    if use_kiri and not KIRI_SOCK.exists():
        rows = [{
            "name": s["name"], "container": s["container"], "label": s["label"], "port": s["port"],
            "running": False, "status": "Kiri mati (on-demand)", "mem": "",
        } for s in SERVICES]
        return rows, ""
    env = _kiri_env() if use_kiri else None
    rc, out, err = run_cmd([cli, "ps", "-a", "--format", "{{.Names}}\t{{.State}}\t{{.Status}}"], timeout=5, env=env)
    if rc != 0:
        return [], err or f"{cli} unavailable"

    states: dict[str, dict] = {}
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0] in CONTAINER_TO_SVC:
            states[parts[0]] = {
                "running": parts[1].lower() == "running",
                "state": parts[1],
                "status": parts[2] if len(parts) > 2 else parts[1],
            }

    running_names = [c for c, info in states.items() if info["running"]]
    mem_map: dict[str, str] = {}
    if running_names:
        rc_s, out_s, _ = run_cmd(
            [cli, "stats", "--no-stream", "--format", "{{.Name}}\t{{.MemUsage}}", *running_names],
            timeout=6,
            env=env,
        )
        if rc_s == 0:
            for line in out_s.splitlines():
                parts = line.split("\t")
                if len(parts) >= 2:
                    mem_map[parts[0]] = parts[1].split("/")[0].strip()

    rows = []
    for s in SERVICES:
        st = states.get(s["container"], {"running": False, "state": "stopped", "status": "not created"})
        rows.append({
            "name": s["name"],
            "container": s["container"],
            "label": s["label"],
            "port": s["port"],
            "running": st["running"],
            "status": st["status"],
            "mem": mem_map.get(s["container"], ""),
        })
    return rows, ""


def get_ollama_models() -> list[dict] | None:
    """Model yang sedang dimuat, atau None jika Ollama mati."""
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/ps", timeout=1.5) as resp:
            rows = json.loads(resp.read().decode("utf-8")).get("models") or []
        return [{"name": m.get("name") or m.get("model") or "",
                 "vram_mb": round(int(m.get("size_vram") or m.get("size") or 0) / (1024 * 1024))} for m in rows]
    except Exception:
        return None


def unload_model(name: str) -> tuple[bool, str]:
    try:
        req = urllib.request.Request(
            f"{OLLAMA}/api/generate",
            data=json.dumps({"model": name, "keep_alive": 0}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            if resp.status == 200:
                return True, ""
        err = "Unload failed"
    except Exception as e:
        err = str(e)
    if shutil.which("ollama"):
        rc, _, err = run_cmd(["ollama", "stop", name], timeout=8)
        return rc == 0, err
    return False, err


def get_ollama_info() -> dict:
    models = get_ollama_models()
    gpu = {"name": "", "used_mb": 0, "total_mb": 0, "temp": 0, "util": 0}
    if shutil.which("nvidia-smi"):
        rc, out, _ = run_cmd([
            "nvidia-smi",
            "--query-gpu=name,memory.used,memory.total,temperature.gpu,utilization.gpu",
            "--format=csv,noheader,nounits",
        ], timeout=3)
        if rc == 0 and out:
            parts = [p.strip() for p in out.splitlines()[0].split(",")]
            if len(parts) >= 5:
                try:
                    gpu = {
                        "name": parts[0],
                        "used_mb": int(float(parts[1])),
                        "total_mb": int(float(parts[2])),
                        "temp": int(float(parts[3])),
                        "util": int(float(parts[4])),
                    }
                except Exception:
                    pass
    return {"online": models is not None, "models": models or [], "gpu": gpu}


def get_power_profile() -> str:
    if not shutil.which("powerprofilesctl"):
        return ""
    rc, out, _ = run_cmd(["powerprofilesctl", "get"], timeout=2)
    return out.strip() if rc == 0 else ""


def get_acer() -> dict:
    def read(path: Path) -> str:
        try:
            return path.read_text().strip()
        except OSError:
            return ""

    hwmon = next((n.parent for n in SYS.glob("class/hwmon/hwmon*/name") if read(n) == "acer"), None)
    if not hwmon or not (hwmon / "pwm1").exists():
        return {"available": False, "mode": "", "fan": "auto", "rpm": []}
    rpm = [read(hwmon / f"fan{i}_input") for i in (1, 2)]
    return {
        "available": True,
        "mode": read(SYS / "firmware/acpi/platform_profile"),
        "fan": read(FAN_LEVEL) or "auto",
        "rpm": [int(r) for r in rpm] if all(r.isdigit() for r in rpm) else [],
    }


def save_acer_choice(mode: str) -> None:
    ACER_CHOICE.parent.mkdir(parents=True, exist_ok=True)
    ACER_CHOICE.write_text(json.dumps({"mode": mode, "boot": BOOT_ID.read_text().strip()}), encoding="utf-8")


def set_acer_mode(mode: str) -> tuple[int, str, str]:
    # KDE dulu: ia ikut memilih mode Acer, lalu pilihan yang tepat ditulis sesudahnya.
    result = run_cmd(["powerprofilesctl", "set", ACER_MODES[mode][1]], timeout=4)
    if result[0] == 0:
        result = run_cmd(["pkexec", ACER_CONTROL, "mode", mode], timeout=15)
    if result[0] == 0:
        save_acer_choice(mode)
    return result


def restore_acer_mode() -> tuple[int, str, str]:
    """Sekali per boot. Layanan daya KDE hanya mengingat tiga mode: Performa kembali sebagai Turbo, Senyap sebagai Hemat."""
    try:
        choice = json.loads(ACER_CHOICE.read_text(encoding="utf-8"))
        mode, boot = choice["mode"], choice["boot"]
    except (OSError, ValueError, KeyError, TypeError):
        return 0, "", ""
    if mode not in ACER_MODES or boot == BOOT_ID.read_text().strip():
        return 0, "", ""
    save_acer_choice(mode)
    now = get_acer()["mode"]
    if now == mode or now not in ACER_MODES or ACER_MODES[now][1] != ACER_MODES[mode][1]:
        return 0, "", ""  # sudah diganti lewat KDE
    return run_cmd(["pkexec", ACER_CONTROL, "mode", mode], timeout=15)


def get_laptop_brightness() -> int:
    if not shutil.which("brightnessctl"):
        return -1
    rc, out, _ = run_cmd(["brightnessctl", "-m"], timeout=2)
    if rc == 0 and out:
        for field in out.split(","):
            if field.endswith("%"):
                try:
                    return int(field[:-1])
                except ValueError:
                    pass
    return -1


def load_ddc_cache() -> dict:
    if CACHE_DDC_FILE.is_file():
        try:
            return json.loads(CACHE_DDC_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"available": False, "brightness": -1, "bus": ""}


def probe_ddc() -> dict:
    if not shutil.which("ddcutil"):
        return {"available": False, "brightness": -1, "bus": ""}
    rc, out, _ = run_cmd(["ddcutil", "getvcp", "10", "--brief"], timeout=5)
    val = -1
    if rc == 0 and out:
        m = re.search(r"VCP\s+10\s+C\s+(\d+)\s+(\d+)", out)
        if m:
            cur, mx = int(m.group(1)), max(1, int(m.group(2)))
            val = round(cur * 100 / mx)
    res = {"available": rc == 0 and val >= 0, "brightness": val, "bus": ""}
    try:
        CACHE_DDC_FILE.parent.mkdir(parents=True, exist_ok=True)
        CACHE_DDC_FILE.write_text(json.dumps(res), encoding="utf-8")
    except Exception:
        pass
    return res


def get_theme_mode() -> str:
    try:
        saved = (HOME / ".config/chino-theme-state").read_text(encoding="utf-8").strip().lower()
    except OSError:
        saved = ""
    return saved if saved in ("mocha", "latte") else "mocha"


def get_health(fresh: bool = False) -> list[dict]:
    """Hasil `chino doctor`, paling sering 5 menit sekali. Kosong berarti tidak bisa memeriksa."""
    saved = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "chino/health.json"
    try:
        if not fresh and 0 <= time.time() - saved.stat().st_mtime < 300:
            return json.loads(saved.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    _, out, _ = run_cmd([str(HOME / ".local/bin/chino"), "doctor", "--json"], timeout=20)
    try:
        checks = json.loads(out)
        if not (isinstance(checks, list) and checks and all({"name", "ok", "text", "fix", "note"} <= c.keys() for c in checks)):
            return []
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_text(json.dumps(checks), encoding="utf-8")
    except (OSError, ValueError, AttributeError):
        return []
    return checks


def get_bg_mode() -> str:
    try:
        m = str(json.loads((HOME / ".config/chino/backgrounds.json").read_text(encoding="utf-8")).get("mode", "chino"))
        return m if m in ("chino", "glass", "solid") else "chino"
    except (OSError, ValueError):
        return "chino"


def get_auto_theme() -> bool:
    rc, out, _ = run_cmd(["systemctl", "--user", "is-enabled", "chino-theme-auto.timer"], timeout=2)
    return rc == 0 and out.strip() == "enabled"


def get_dev_ports() -> list[dict]:
    """Server pengembangan lokal (port < 32768, bukan port container devenv atau sistem internal)."""
    skip_ports = {22, 53, 80, 443, 631, 2019, 11434, 18789} | {s["port"] for s in SERVICES}
    rc, out, _ = run_cmd(["ss", "-Hltnp"], timeout=3)
    if rc != 0 or not out:
        return []
    found: dict[int, dict] = {}
    for line in out.splitlines():
        cols = line.split()
        if len(cols) < 4:
            continue
        pstr = cols[3].rpartition(":")[2]
        if not pstr.isdigit():
            continue
        port = int(pstr)
        if port >= 32768 or port in skip_ports or port in found:
            continue
        m = re.search(r'"([^"]+)",pid=(\d+)', line)
        if not m:
            continue
        found[port] = {"port": port, "name": m.group(1), "pid": int(m.group(2))}
    return [found[p] for p in sorted(found)][:8]


def cmd_status(refresh_ddc: bool = False) -> dict:
    services, docker_err = get_docker_info()
    ollama = get_ollama_info()
    ddc = probe_ddc() if refresh_ddc else load_ddc_cache()
    return {
        "ok": True,
        "services": services,
        "dockerError": docker_err,
        "ollama": ollama,
        "powerProfile": get_power_profile(),
        "acer": get_acer(),
        "workMode": work_mode.current(),
        "bgMode": get_bg_mode(),
        "devPorts": get_dev_ports(),
        "laptopBrightness": get_laptop_brightness(),
        "ddc": ddc,
        "themeMode": get_theme_mode(),
        "autoTheme": get_auto_theme(),
    }


def compose_cmd(*args: str) -> tuple[int, str, str]:
    if not COMPOSE_FILE.is_file():
        return 1, "", f"{COMPOSE_FILE} not found"
    use_kiri = _use_kiri()
    verb = args[0] if args else ""
    if use_kiri:
        if verb == "stop" and not KIRI_SOCK.exists():
            return 0, "", ""
        ok, err = ensure_container_engine()
        if not ok:
            return 1, "", err
    cmd = ["kiri" if use_kiri else "docker", "compose"]
    if ENV_FILE.is_file():
        cmd += ["--env-file", str(ENV_FILE)]
    cmd += ["-f", str(COMPOSE_FILE), *args]
    res = run_cmd(cmd, timeout=60, env=_kiri_env() if use_kiri else None)
    if use_kiri and res[0] == 0:
        if verb == "up":
            targets = [a for a in args[1:] if not a.startswith("-") and a != "never"]
            if not targets or any(t in WEB_SERVICES for t in targets):
                maybe_start_caddy(targets[0] if len(targets) == 1 else "")
        elif verb in ("stop", "down"):
            maybe_stop_caddy()
            maybe_stop_container_engine()
    return res


def main() -> None:
    action = sys.argv[1] if len(sys.argv) > 1 else "status"
    arg = sys.argv[2] if len(sys.argv) > 2 else ""

    if action == "status":
        print(json.dumps(cmd_status(refresh_ddc=(arg == "ddc"))))
        return

    if action == "docker_up":
        if arg and arg not in CONTAINER_TO_SVC.values():
            print(json.dumps({"ok": False, "error": f"Unknown service: {arg}"}))
            return
        rc, _, err = compose_cmd("up", "-d", *([arg] if arg else []))
        res = cmd_status()
        res["ok"] = rc == 0
        res["message"] = f"Started {arg or 'all'}" if rc == 0 else (err or "Failed to start")
        print(json.dumps(res))
        return

    if action == "docker_stop":
        if arg and arg not in CONTAINER_TO_SVC.values():
            print(json.dumps({"ok": False, "error": f"Unknown service: {arg}"}))
            return
        rc, _, err = compose_cmd("stop", *([arg] if arg else []))
        res = cmd_status()
        res["ok"] = rc == 0
        res["message"] = f"Stopped {arg or 'all'}" if rc == 0 else (err or "Failed to stop")
        print(json.dumps(res))
        return

    if action == "ollama_unload":
        if not arg:
            print(json.dumps({"ok": False, "error": "Model name required"}))
            return
        ok, err = unload_model(arg)
        res = cmd_status()
        res["ok"] = ok
        res["message"] = f"Unloaded {arg}" if ok else (err or "Unload failed")
        print(json.dumps(res))
        return

    if action == "power_set":
        if arg not in ("power-saver", "balanced", "performance"):
            print(json.dumps({"ok": False, "error": "Invalid profile"}))
            return
        rc, _, err = run_cmd(["powerprofilesctl", "set", arg], timeout=4)
        res = cmd_status()
        res["ok"] = rc == 0
        res["message"] = f"Power profile: {arg}" if rc == 0 else err
        print(json.dumps(res))
        return

    if action == "mode_set":
        if arg not in work_mode.LABELS:
            print(json.dumps({"ok": False, "error": "Mode tidak dikenal"}))
            return
        done = work_mode.set_mode(sys.modules[__name__], arg)
        print(json.dumps({**cmd_status(), **done}))
        return

    if action == "health":
        print(json.dumps({"ok": True, "health": get_health(fresh=arg == "baru")}))
        return

    if action == "restore":
        # Mode kerja lebih dulu: ia bisa mengembalikan mode Acer yang benar.
        done = work_mode.restore(sys.modules[__name__])
        rc, _, err = restore_acer_mode()
        problems = [p for p in (done.get("error"), (err or "Mode Acer gagal dikembalikan") if rc else "") if p]
        print(json.dumps({"ok": not problems, **({"error": "; ".join(problems)} if problems else {})}))
        return

    if action == "mode_restore":
        print(json.dumps(work_mode.restore(sys.modules[__name__])))
        return

    if action == "acer_restore":
        rc, _, err = restore_acer_mode()
        print(json.dumps({"ok": rc == 0, **({"error": err or "Mode Acer gagal dikembalikan"} if rc else {})}))
        return

    if action in ("acer_mode", "acer_fan"):
        choices = ACER_MODES if action == "acer_mode" else ACER_FANS
        if arg not in choices:
            print(json.dumps({"ok": False, "error": "Pilihan tidak dikenal"}))
            return
        if action == "acer_mode":
            message = f"Mode: {choices[arg][0]}"
            rc, _, err = set_acer_mode(arg)
        else:
            message = f"Kipas: {choices[arg]}"
            rc, _, err = run_cmd(["pkexec", ACER_CONTROL, "fan", arg], timeout=15)
        res = cmd_status()
        res["ok"] = rc == 0
        res["message"] = message if rc == 0 else f"⚠ {err or 'Gagal mengatur laptop'}"
        print(json.dumps(res))
        return

    if action == "brightness_laptop":
        try:
            pct = max(5, min(100, int(arg)))
        except ValueError:
            print(json.dumps({"ok": False, "error": "Invalid percentage"}))
            return
        rc, _, err = run_cmd(["brightnessctl", "set", f"{pct}%"], timeout=3)
        res = cmd_status()
        res["ok"] = rc == 0
        res["message"] = f"Laptop brightness: {pct}%" if rc == 0 else err
        print(json.dumps(res))
        return

    if action == "brightness_ext":
        try:
            pct = max(0, min(100, int(arg)))
        except ValueError:
            print(json.dumps({"ok": False, "error": "Invalid percentage"}))
            return
        rc, _, err = run_cmd(["ddcutil", "setvcp", "10", str(pct)], timeout=6)
        if rc == 0:
            try:
                CACHE_DDC_FILE.parent.mkdir(parents=True, exist_ok=True)
                CACHE_DDC_FILE.write_text(json.dumps({"available": True, "brightness": pct, "bus": ""}), encoding="utf-8")
            except Exception:
                pass
        res = cmd_status()
        res["ok"] = rc == 0
        res["message"] = f"Monitor DP-2 brightness: {pct}%" if rc == 0 else (err or "ddcutil failed")
        print(json.dumps(res))
        return

    if action == "toggle_theme":
        script = HOME / ".local/bin/chino-theme"
        if script.is_file():
            subprocess.Popen(["python3", str(script), "toggle"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(json.dumps({"ok": True, "message": "Toggling Chino Theme..."}))
        else:
            print(json.dumps({"ok": False, "error": "chino-theme not found"}))
        return

    if action == "toggle_auto_theme":
        currently = get_auto_theme()
        sub = "disable" if currently else "enable"
        rc, _, err = run_cmd(["systemctl", "--user", sub, "--now", "chino-theme-auto.timer"], timeout=5)
        if rc == 0 and not currently:
            script = HOME / ".local/bin/chino-theme"
            if script.is_file():
                subprocess.Popen(["python3", str(script), "auto"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        res = cmd_status()
        res["ok"] = rc == 0
        res["message"] = (
            "Auto-Theme siang/malam dimatikan (Mocha-First)" if currently
            else "Auto-Theme aktif mengikuti jam matahari"
        ) if rc == 0 else (err or "Gagal mengubah timer Auto-Theme")
        print(json.dumps(res))
        return

    if action == "bg_mode":
        if arg not in ("chino", "glass", "solid"):
            print(json.dumps({"ok": False, "error": "Mode latar tidak dikenal"}))
            return
        rc, _, err = run_cmd([str(HOME / ".local/bin/chino-bg"), "mode", arg], timeout=12)
        res = cmd_status()
        res["ok"] = rc == 0
        res["message"] = f"Latar: {arg}" if rc == 0 else (err or "Gagal mengubah latar")
        print(json.dumps(res))
        return

    if action == "bg_random":
        rc, _, err = run_cmd([str(HOME / ".local/bin/chino-bg"), "random"], timeout=12)
        res = cmd_status()
        res["ok"] = rc == 0
        res["message"] = "Sprite Kafuu Chino diacak!" if rc == 0 else (err or "Gagal mengacak sprite")
        print(json.dumps(res))
        return

    if action == "open_port" and arg.isdigit():
        subprocess.Popen(["xdg-open", f"http://127.0.0.1:{arg}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(json.dumps({"ok": True, "message": f"Membuka http://127.0.0.1:{arg}"}))
        return

    if action == "kill_port" and arg.isdigit():
        try:
            os.kill(int(arg), 15)
            time.sleep(0.3)
            res = cmd_status()
            res["ok"] = True
            res["message"] = f"Proses {arg} dihentikan"
            print(json.dumps(res))
        except OSError as e:
            print(json.dumps({"ok": False, "error": str(e)}))
        return

    print(json.dumps({"ok": False, "error": f"Unknown action: {action}"}))


if __name__ == "__main__":
    main()
