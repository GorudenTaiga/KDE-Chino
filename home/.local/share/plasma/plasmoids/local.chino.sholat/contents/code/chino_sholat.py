#!/usr/bin/env python3
"""Jadwal sholat Kemenag untuk widget panel.

    status | perbarui | lokasi | cari KATA | pilih ID

Internet hanya dipakai sekali sebulan. Yang dikirim ke layanan jadwal hanya kode kota dan bulan.
Koordinat dibulatkan sekitar 1 km, dipakai sekali untuk mencari nama kota, lalu dibuang.
"""
import calendar
import fcntl
import json
import os
import re
import selectors
import subprocess
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

API = "https://api.myquran.com/v2/sholat"
PLACE = "https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=10&accept-language=id"
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "chino/sholat.json"
CITIES = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "chino/kota-sholat.json"
WHERE = Path("/usr/lib/geoclue-2.0/demos/where-am-i")

ORDER = ("imsak", "subuh", "terbit", "dzuhur", "ashar", "maghrib", "isya")
AHEAD = 3  # hari; jadwal bulan berikutnya diambil sebelum yang lama habis
GOOD, ROUGH = 5000, 25000  # meter: cukup teliti untuk berhenti mencari; terlalu kasar untuk memastikan kota
LOCATE_SECONDS = 15


class Problem(Exception):
    """Pesannya ditampilkan di popup."""


def fetch(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": "prayer-widget/1.0"})
    with urllib.request.urlopen(request, timeout=15) as r:
        return json.load(r)


def online(url: str):
    try:
        return fetch(url)
    except (OSError, ValueError):
        raise Problem("Tidak bisa mengambil data dari internet.") from None


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(f".{path.name}.{os.getpid()}")
    draft.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    draft.replace(path)


def load() -> dict:
    empty = {"id": "", "city": "", "source": "", "approx": False, "days": {}}
    try:
        data = json.loads(DATA.read_text(encoding="utf-8"))
        if all(isinstance(data[key], type(value)) for key, value in empty.items()):
            return {key: data[key] for key in empty}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return empty


def month(city: str, year: int, number: int) -> dict:
    """{tanggal: {sholat: jam}} untuk satu bulan penuh, atau Problem jika ada yang tidak masuk akal."""
    answer = online(f"{API}/jadwal/{city}/{year}/{number}")
    days = {}
    try:
        for row in answer["data"]["jadwal"]:
            times = {name: row[name] for name in ORDER}
            values = list(times.values())
            if not all(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t) for t in values) or sorted(set(values)) != values:
                raise ValueError
            days[date.fromisoformat(row["date"]).isoformat()] = times
        wanted = {date(year, number, d).isoformat() for d in range(1, calendar.monthrange(year, number)[1] + 1)}
        if days.keys() != wanted:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise Problem("Jadwal yang diterima tidak masuk akal, jadi tidak dipakai.") from None
    return days


def city_names() -> dict:
    """{nama: kode}. Daftarnya disimpan, supaya pencarian terjadi di laptop."""
    try:
        names = json.loads(CITIES.read_text(encoding="utf-8"))
        if isinstance(names, dict) and names:
            return names
    except (OSError, ValueError):
        pass
    try:
        names = {row["lokasi"]: row["id"] for row in online(f"{API}/kota/semua")["data"]}
    except (KeyError, TypeError):
        raise Problem("Daftar kota tidak bisa dibaca.") from None
    write(CITIES, names)
    return names


def search(text: str) -> list[dict]:
    words = text.upper().split()
    return [{"id": code, "name": name} for name, code in sorted(city_names().items())
            if all(word in name for word in words)][:20] if words else []


def match(address: dict, names: dict) -> str | None:
    for key in ("city", "county", "municipality", "town", "state"):
        name = str(address.get(key, "")).upper().replace("KABUPATEN ", "KAB. ")
        if re.match(r"(KOTA )?(ADMINISTRASI )?JAKARTA\b", name) or name.startswith("KOTA ADMINISTRASI JAKARTA"):
            name = "KOTA JAKARTA"  # Kemenag memakai satu jadwal untuk seluruh Jakarta
        for candidate in (name, f"KOTA {name}", f"KAB. {name}"):
            if name and candidate in names:
                return candidate
    return None


def read_location() -> tuple[float, float, float]:
    """(lintang, bujur, ketelitian dalam meter) dari GeoClue. Bacaan pertama sering kasar, jadi ditunggu sebentar."""
    if not WHERE.exists():
        raise Problem("Lokasi perangkat butuh paket geoclue. Sementara itu, pilih kota sendiri.")
    process = subprocess.Popen([WHERE, "-t", str(LOCATE_SECONDS)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    best, text, end = None, "", time.monotonic() + LOCATE_SECONDS
    try:
        with selectors.DefaultSelector() as ready:
            ready.register(process.stdout, selectors.EVENT_READ)
            while (left := end - time.monotonic()) > 0 and ready.select(left):
                new = os.read(process.stdout.fileno(), 4096)
                if not new:
                    break
                text += new.decode(errors="replace")
                for found in re.findall(r"Latitude:\s*(-?[\d.,]+).*?Longitude:\s*(-?[\d.,]+).*?Accuracy:\s*([\d.,]+) meters", text, re.S):
                    reading = tuple(float(value.replace(",", ".")) for value in found)
                    best = reading if best is None or reading[2] < best[2] else best
                if best and best[2] <= GOOD:
                    break
    finally:
        process.kill()
        process.wait()
        process.stdout.close()
    if not best:
        raise Problem("Lokasi perangkat tidak terbaca. Pastikan izin lokasi menyala.")
    return best


def locate() -> tuple[str, str, bool]:
    """(kode, nama kota, perkiraan)"""
    latitude, longitude, accuracy = read_location()
    answer = online(f"{PLACE}&lat={latitude:.2f}&lon={longitude:.2f}")
    names = city_names()
    name = match(answer.get("address") or {}, names) if isinstance(answer, dict) else None
    if not name:
        raise Problem("Kota di lokasi ini tidak dikenali. Pilih kota sendiri.")
    return names[name], name, accuracy >= ROUGH


def fill(data: dict, today: date, force: bool = False) -> str:
    """Melengkapi jadwal untuk hari ini dan beberapa hari ke depan.

    Yang dikembalikan hanya masalah bulan ini: bulan depan yang belum tersedia dicoba lagi diam-diam.
    """
    problem = ""
    needed = [d for d in (today, today + timedelta(AHEAD)) if force or d.isoformat() not in data["days"]]
    for year, number in sorted({(d.year, d.month) for d in needed}):
        try:
            data["days"].update(month(data["id"], year, number))
        except Problem as e:
            if (year, number) == (today.year, today.month):
                problem = str(e)
    data["days"] = {day: times for day, times in sorted(data["days"].items()) if day >= today.isoformat()}
    return problem


def finish(data: dict, problem: str = "") -> dict:
    write(DATA, data)
    return {**data, "error": problem}


def complete(data: dict, today: date) -> bool:
    return {today.isoformat(), (today + timedelta(AHEAD)).isoformat()} <= data["days"].keys()


def move(data: dict, place: tuple, source: str, today: date, force: bool = False) -> dict:
    """Pindah kota. Tetap di kota lama jika jadwal kota baru tidak bisa diambil."""
    code, name, approx = place
    new = {"id": code, "city": name, "source": source, "approx": approx,
           "days": data["days"] if code == data["id"] else {}}
    problem = fill(new, today, force)
    return finish(new, problem) if new["days"] else finish(data, problem)


def refresh(today: date, force: bool = False) -> dict:
    data = load()
    data["days"] = {day: times for day, times in data["days"].items() if day >= today.isoformat()}
    if complete(data, today) and not force:
        return finish(data)
    if today.isoformat() in data["days"] and not force:
        fill(data, today)
        if not complete(data, today):
            return finish(data)
    if data["source"] != "manual":
        try:
            return move(data, locate(), "device", today, force)
        except Problem as e:
            if not data["id"]:
                return finish(data, str(e))
    return finish(data, fill(data, today, force))


def use_location(today: date) -> dict:
    data = load()
    try:
        return move(data, locate(), "device", today)
    except Problem as e:
        return finish(data, str(e))


def pick(code: str, today: date) -> dict:
    data = load()
    try:
        name = next((name for name, known in city_names().items() if known == code), None)
        if not name:
            raise Problem("Kota tidak dikenali.")
    except Problem as e:
        return finish(data, str(e))
    return move(data, (code, name, False), "manual", today)


def main() -> None:
    action, text, today = sys.argv[1], " ".join(sys.argv[2:]), date.today()
    if action == "cari":
        try:
            out = {"cities": search(text)}
        except Problem as e:
            out = {"cities": [], "error": str(e)}
        print(json.dumps(out, ensure_ascii=False))
        return
    DATA.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA.with_name(".sholat.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        out = {"status": lambda: refresh(today), "perbarui": lambda: refresh(today, force=True),
               "lokasi": lambda: use_location(today), "pilih": lambda: pick(text, today)}[action]()
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
