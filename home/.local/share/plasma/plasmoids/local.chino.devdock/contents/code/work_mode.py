"""Mode kerja DevDock: mengatur laptop sesuai pekerjaan, lalu mengembalikannya.

Setiap hal yang diubah dicatat bersama nilai sebelumnya. Nilai yang bukan buatan mode berarti
sudah diganti pengguna, jadi nilai itulah yang dianggap keadaan semula.
"""
import fcntl
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

LABELS = {"biasa": "Biasa", "fokus": "Fokus", "ngoding": "Ngoding", "gaming": "Gaming", "hemat": "Hemat"}
HOLDS_NOTIFICATIONS = ("fokus", "gaming")
FREES_RESOURCES = ("gaming", "hemat")
ACER = {"gaming": "performance", "hemat": "low-power"}
POWER = {"gaming": "performance", "hemat": "power-saver"}
CODING = ["postgres", "redis"]
MIN_HZ = 59


class StepError(Exception):
    pass


def _mode_file() -> Path:
    return Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "chino/mode"


def current() -> str:
    try:
        name = _mode_file().read_text().strip()
    except OSError:
        return "biasa"
    return name if name in LABELS else "biasa"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(path.name + ".baru")
    new.write_text(text, encoding="utf-8")
    new.replace(path)


class Laptop:
    """Membaca dan mengatur satu hal. Kuncinya: "laptop", "layar:eDP-1", atau "container:postgres"."""

    def __init__(self, helper):
        self.h = helper
        self._running = None

    def _check(self, result) -> None:
        code, _, err = result
        if code:
            raise StepError((err or "gagal").splitlines()[-1][:160])

    # --- mode laptop ---
    def _acer(self) -> bool:
        return self.h.get_acer()["available"]

    # --- layar ---
    def _screens(self) -> dict:
        code, out, err = self.h.run_cmd(["kscreen-doctor", "-j"])
        self._check((code, out, err))
        try:
            outputs = json.loads(out)["outputs"]
        except (ValueError, KeyError, TypeError):
            raise StepError("daftar layar tidak terbaca") from None
        return {o["name"]: o for o in outputs if o["name"].startswith("eDP") and o.get("enabled")}

    def _slowest(self, screen) -> str | None:
        modes = {m["id"]: m for m in screen["modes"]}
        now = modes.get(screen["currentModeId"])
        same = [m for m in modes.values() if now and m["size"] == now["size"] and m["refreshRate"] >= MIN_HZ]
        return min(same, key=lambda m: m["refreshRate"])["id"] if same else None

    # --- container dev-env ---
    def _containers(self) -> set:
        if self._running is None:
            use_kiri = getattr(self.h, "_use_kiri", lambda: False)()
            if use_kiri:
                if not getattr(self.h, "KIRI_SOCK").exists():
                    self._running = set()
                    return self._running
                code, out, err = self.h.run_cmd(
                    ["kiri", "ps", "-a", "--format", "{{.Names}}\t{{.State}}"],
                    env=self.h._kiri_env(),
                )
            else:
                code, out, err = self.h.run_cmd(["docker", "ps", "-a", "--format", "{{.Names}}\t{{.State}}"])
            self._check((code, out, err))
            rows = [line.split("\t") for line in out.splitlines()]
            self._running = {self.h.CONTAINER_TO_SVC[r[0]] for r in rows
                             if len(r) >= 2 and r[1] == "running" and r[0] in self.h.CONTAINER_TO_SVC}
        return self._running

    # --- umum ---
    def wanted(self, mode: str, coding: list, problems: list) -> dict:
        """Nilai yang diminta mode ini. Yang tidak disebut kembali ke semula."""
        want = {}
        if mode in ACER:
            want["laptop"] = ACER[mode] if self._acer() else POWER[mode]
        if mode == "hemat":
            try:
                for name, screen in self._screens().items():
                    if slowest := self._slowest(screen):
                        want[f"layar:{name}"] = slowest
            except StepError as e:
                problems.append(f"layar ({e})")
        if mode == "ngoding":
            want.update({f"container:{s}": True for s in coding})
        if mode in FREES_RESOURCES:
            want.update({f"container:{s}": False for s in self.h.CONTAINER_TO_SVC.values()})
        return want

    def read(self, key: str):
        kind, _, name = key.partition(":")
        if kind == "laptop":
            return (self.h.get_acer()["mode"] if self._acer() else self.h.get_power_profile()) or None
        if kind == "layar":
            return self._screens().get(name, {}).get("currentModeId")
        return name in self._containers()

    def write(self, kind: str, values: dict) -> dict:
        """Mengatur semua hal sejenis. Mengembalikan {kunci: galat}."""
        errors = {}
        if kind == "container":
            stop = [k.partition(":")[2] for k, v in values.items() if not v]
            if stop:
                self._try(errors, [f"container:{s}" for s in stop], self.h.compose_cmd, "stop", *stop)
            for key in (k for k, v in values.items() if v):  # satu per satu: port yang dipakai tidak menggagalkan yang lain
                self._try(errors, [key], self.h.compose_cmd, "up", "-d", "--pull", "never", key.partition(":")[2])
        for key, value in values.items():
            if kind == "laptop":
                if self._acer():
                    self._try(errors, [key], self.h.set_acer_mode, value)
                else:
                    self._try(errors, [key], self.h.run_cmd, ["powerprofilesctl", "set", value])
            if kind == "layar":
                name = key.partition(":")[2]
                self._try(errors, [key], self.h.run_cmd, ["kscreen-doctor", f"output.{name}.mode.{value}"])
                end = time.monotonic() + 3
                try:
                    while key not in errors and self.read(key) != value:
                        if time.monotonic() > end:
                            errors[key] = "layar tidak berubah"
                        time.sleep(0.1)
                except StepError as e:
                    errors[key] = str(e)
        return errors

    def _try(self, errors, keys, run, *args) -> None:
        try:
            self._check(run(*args))
        except StepError as e:
            errors.update({k: str(e) for k in keys})


NAMES = {"laptop": "mode laptop", "layar": "layar", "container": "container"}


class Store:
    def __init__(self, helper):
        self.path = helper.HOME / ".local/state/chino/work-mode.json"
        self.boot = helper.BOOT_ID.read_text().strip()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            records = {k: r for k, r in data["records"].items() if "before" in r and isinstance(r["ours"], list)}
            self.session, same_boot = data["session"], data["boot"] == self.boot
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            records, self.session, same_boot = {}, "", True
        # Container dev-env memang mati setelah boot, jadi catatannya tidak berlaku lagi.
        self.records = {k: r for k, r in records.items() if same_boot or not k.startswith("container:")}

    def save(self, session: str) -> None:
        if self.records or session:
            _write(self.path, json.dumps({"session": session, "boot": self.boot, "records": self.records}, indent=1))
        else:
            self.path.unlink(missing_ok=True)


@contextmanager
def _locked(helper):
    path = helper.HOME / ".local/state/chino/work-mode.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def _session(helper) -> str:
    """Berubah setiap kali masuk ke Plasma, tetapi tidak saat plasmashell dimulai ulang."""
    return helper.run_cmd(["systemctl", "--user", "show", "plasma-kwin_wayland.service", "-p", "InvocationID", "--value"])[1]


def _hold(helper, on: bool) -> str:
    code, _, err = helper.run_cmd(["systemctl", "--user", "start" if on else "stop", "chino-dnd@mode.service"])
    return f"notifikasi ({err or 'gagal'})" if code else ""


def _coding(helper) -> tuple[list, str]:
    try:
        names = json.loads((helper.HOME / ".config/chino/modes.json").read_text(encoding="utf-8"))["ngoding"]
        names = [n for n in names if isinstance(n, str)]
    except (OSError, ValueError, KeyError, TypeError):
        return CODING, ""
    known = [n for n in names if n in helper.CONTAINER_TO_SVC.values()]
    other = [n for n in names if n not in known]
    return known, f"container ({', '.join(other)} tidak ada di dev-env)" if other else ""


def _apply(helper, mode: str) -> list[str]:
    """Menjalankan semua langkah. Mengembalikan daftar yang gagal."""
    problems, laptop, store = [], Laptop(helper), Store(helper)
    coding, problem = _coding(helper) if mode == "ngoding" else ([], "")
    if problem:
        problems.append(problem)
    want, steps = laptop.wanted(mode, coding, problems), {}
    for kind in NAMES:
        try:
            for key in sorted({k for k in (*want, *store.records) if k.partition(":")[0] == kind}, key=[*want, *store.records].index):
                now, old = laptop.read(key), store.records.get(key)
                ours = bool(old) and now in old["ours"]
                before = old["before"] if ours else now
                target = want.get(key, before)
                if now is None or target is None:
                    if kind == "layar":  # tutup laptop sedang ditutup; catatannya disimpan untuk dicoba lagi
                        problems.append(f"layar ({key.partition(':')[2]} sedang mati)")
                    continue
                if key in want or now != target:
                    store.records[key] = {"before": before, "ours": [*(old["ours"] if ours else []), target]}
                else:
                    store.records.pop(key, None)
                if now != target:
                    steps.setdefault(kind, {})[key] = target
        except StepError as e:
            if (text := f"{NAMES[kind]} ({e})") not in problems:
                problems.append(text)
    # Disimpan sebelum langkah pertama, supaya tetap bisa kembali jika terputus.
    session = _session(helper) if mode != "biasa" else ""
    store.save(session or store.session)

    if text := _hold(helper, mode in HOLDS_NOTIFICATIONS):
        problems.append(text)
    for kind, values in steps.items():
        errors = laptop.write(kind, values)
        if errors:
            names = [k.partition(":")[2] for k in errors if ":" in k]
            problems.append(f"{NAMES[kind]} ({' '.join(names)}{': ' if names else ''}{next(iter(errors.values()))})")
        for key in values.keys() - errors.keys():
            if key in want:
                store.records[key]["ours"] = [want[key]]
            else:
                store.records.pop(key, None)
    store.save(session)
    if mode in FREES_RESOURCES:
        for model in helper.get_ollama_models() or []:
            ok, err = helper.unload_model(model["name"])
            if not ok:
                problems.append(f"model {model['name']} ({err})")
    return problems


def set_mode(helper, mode: str) -> dict:
    with _locked(helper):
        problems = _apply(helper, mode)
        if mode == "biasa":
            _mode_file().unlink(missing_ok=True)
        else:
            _write(_mode_file(), mode)
    label = LABELS[mode]
    return {"ok": not problems, "message": f"⚠ {label} aktif, tetapi gagal: {'; '.join(problems)}" if problems else f"Mode: {label}"}


def restore(helper) -> dict:
    """Dipanggil saat DevDock dimuat: mode tetap jika hanya plasmashell yang dimulai ulang, selain itu kembali ke Biasa."""
    with _locked(helper):
        store, mode = Store(helper), current()
        if mode != "biasa" and store.session and store.session == _session(helper):
            problems = [p for p in [_hold(helper, True) if mode in HOLDS_NOTIFICATIONS else ""] if p]
        elif mode != "biasa" or store.session:  # sisa Biasa yang gagal hanya dicoba lagi lewat klik
            problems = _apply(helper, "biasa")
            _mode_file().unlink(missing_ok=True)
        else:
            problems = []
    return {"ok": not problems, **({"error": "; ".join(problems)} if problems else {})}
