#!/usr/bin/env python3
"""Custom KRunner DBus runner: Chino AI instant query + quick workstation commands + fallback search."""
from __future__ import annotations

import json
import subprocess
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import dbus
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib

import chino_hafal
import chino_rawat
import chino_umum
from chino_bridge_auth import TOKEN_HEADER, load_or_create_token

BUS_NAME = "local.chino.krunner"
OBJ_PATH = "/runner"
IFACE = "org.kde.krunner1"
PROJECTS = Path.home() / "Projects"
AGENT_CHAT_URL = "http://127.0.0.1:18789/chat"

QUICK_ACTIONS = {
    "latte": ("cmd:theme_latte", "Switch Tema -> Catppuccin Latte (Day)", "weather-clear", "Jalankan chino-theme latte"),
    "mocha": ("cmd:theme_mocha", "Switch Tema -> Catppuccin Mocha (Night)", "weather-clear-night", "Jalankan chino-theme mocha"),
    "theme": ("cmd:theme_toggle", "Toggle Tema Chino (Latte <-> Mocha)", "preferences-desktop-theme", "Jalankan chino-theme toggle"),
    "devenv": ("cmd:devenv_status", "Cek Status DevEnv Docker Stack", "utilities-terminal", "Tampilkan notifikasi container aktif"),
    "vesktop": ("cmd:vesktop_focus", "Buka / Fokus Jendela Vesktop", "vesktop", "Fokuskan atau jalankan Vesktop"),
    "vesktop-blur": ("cmd:vesktop_blur", "Toggle Vesktop Better Blur DX Mode", "preferences-desktop-effects", "Aktif/nonaktifkan mode kaca KDE di Vesktop"),
    "rpc": ("cmd:rpc_toggle", "Toggle Vesktop Rich Presence Daemon", "media-playback-start", "Aktif/nonaktifkan chino-discord-rpc.service"),
    "ringkas": ("cmd:clip_summarize", "Ringkas Teks Clipboard via Chino AI", "edit-copy", "Ringkas chat/artikel yang disalin & salin balik ke clipboard"),
    "tangkap": ("cmd:tangkap", "Tangkap & Anotasi Layar (Satty)", "applets-screenshooter", "Pilih area layar lalu edit anotasi dengan Satty"),
    "bg chino": ("cmd:bg_chino", "Latar Aplikasi -> Chino (Glass + Sprite)", "preferences-desktop-wallpaper", "Aktifkan frosted glass + sprite Kafuu Chino"),
    "bg glass": ("cmd:bg_glass", "Latar Aplikasi -> Glass (Blur Polos)", "preferences-desktop-effects", "Aktifkan frosted glass blur tanpa karakter"),
    "bg solid": ("cmd:bg_solid", "Latar Aplikasi -> Solid (Share Screen)", "video-display", "Matikan transparansi & karakter saat share screen"),
    "bg acak": ("cmd:bg_random", "Acak Sprite Kafuu Chino di Semua Aplikasi", "view-refresh", "Ganti sprite/wallpaper Kafuu Chino secara acak"),
    "formaknot": ("cmd:formaknot", "Buka FormaKnot (File Studio & Brankas Vault)", "document-encrypt", "Aplikasi utilitas file & brankas IWNOTS"),
    "brankas": ("cmd:brankas_pick", "Brankas Secret -> Salin ke Clipboard (age+sops)", "dialog-password", "Pilih & salin secret terenkripsi lalu hapus otomatis dalam 30 detik"),
    "webapp ai": ("cmd:webapp_ai", "Buka Open WebUI (Mode WebApp Tanpa Bar Tab)", "chromium", "Buka AI Chat lokal di jendela Chromium khusus aplikasi"),
    "webapp adminer": ("cmd:webapp_adminer", "Buka Adminer DB Manager (Mode WebApp)", "database", "Buka Adminer DevEnv dalam mode app Chromium"),
    "webapp mailpit": ("cmd:webapp_mailpit", "Buka Mailpit Email Dev (Mode WebApp)", "mail-unread", "Buka Mailpit DevEnv dalam mode app Chromium"),
    "tunnel stop": ("cmd:share_stop", "Hentikan Tunnel Publik (chino-share)", "process-stop", "Putuskan cloudflared tunnel sekarang juga"),
    "tailscale": ("cmd:tailscale_status", "Cek Status Tailscale", "network-vpn", "Tampilkan status node Tailscale"),
}

WORK_MODES = {
    "biasa": ("Biasa", "Kembalikan semuanya seperti semula", "computer-laptop"),
    "fokus": ("Fokus", "Tahan notifikasi", "notifications-disabled"),
    "ngoding": ("Ngoding", "Nyalakan container kerja", "applications-development"),
    "gaming": ("Gaming", "Performa penuh, tahan notifikasi, hentikan container", "applications-games"),
    "hemat": ("Hemat", "Hemat baterai, hentikan container", "battery-profile-powersave"),
}

RECORDING = {
    "tombol": ("rekam", "Rekam layar (mulai atau berhenti)", "Suara laptop ikut, mikrofon mati"),
    "mulai --area": ("rekam area", "Rekam area", "Pilih area atau jendela dulu"),
    "mulai --mik": ("rekam mikrofon", "Rekam layar dengan mikrofon", "Suara laptop dan mikrofon"),
}


AI_CONTROL = {
    "berhenti": ("hentikan ai", "Hentikan AI", "Putuskan AI dari browser sekarang juga", "process-stop"),
    "pilih": ("lanjutkan ai", "Lanjutkan atau akhiri AI", "Setelah AI dihentikan", "media-playback-start"),
}


def projects() -> list[str]:
    try:
        return sorted((p.name for p in PROJECTS.iterdir() if p.is_dir() and not p.name.startswith(".")), key=str.casefold)
    except OSError:
        return []


def umum_projects(part: str) -> list:
    """Proyek di partisi Umum. Selama tertutup, namanya dari ingatan terakhir."""
    known, root = chino_umum.names(), chino_umum.mounted()
    names = [n for n in known if part in n.lower()]
    # Menghitung perubahan puluhan repo sekaligus terlalu berat; cukup saat pencariannya sudah sempit.
    counts = chino_umum.changes([root / "Projects" / n for n in names]) if root and len(names) <= 8 else {}
    found = []
    for name in names:
        group = str(Path("Umum", name).parent)
        count = counts.get(str(root / "Projects" / name)) if root else None
        state = "Umum akan dibuka dulu" if not root else "" if count is None else f"{count} perubahan belum di-commit" if count else "bersih"
        found.append((f"proyek:Umum/{name}", f"Buka proyek {Path(name).name}", "folder-development", 100,
                      0.96 if Path(name).name.lower().startswith(part) else 0.9,
                      {"subtext": " · ".join(filter(None, (group, state))), "category": "Proyek"}))
    if not found and not root and chino_umum.DEVICE.exists():
        found.append(("umum:buka", "Buka Umum untuk mencari proyek di sana", "drive-harddisk", 100, 0.95,
                      {"subtext": "Daftar proyeknya diingat setelah itu", "category": "Proyek"}))
    return found


def ask_chino_async(question: str, use_tools: bool = True) -> None:
    def worker() -> None:
        try:
            payload = json.dumps({
                "provider": "ollama",
                "model": "gemma4:e4b",
                "use_tools": use_tools,
                "messages": [{"role": "user", "content": question}],
            }).encode("utf-8")
            req = urllib.request.Request(
                AGENT_CHAT_URL,
                data=payload,
                headers={"Content-Type": "application/json", TOKEN_HEADER: load_or_create_token()},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            reply = (data.get("reply") or "").strip()
            if reply:
                subprocess.run(["wl-copy"], input=reply.encode("utf-8"), check=False, timeout=4)
                short = reply[:260] + ("…" if len(reply) > 260 else "")
                subprocess.Popen(["notify-send", "-a", "Chino AI", "Chino AI (disalin ke clipboard)", short])
                return
        except Exception as e:
            subprocess.Popen(["notify-send", "-a", "Chino AI", "Chino AI Error", str(e)[:180]])

    threading.Thread(target=worker, daemon=True).start()


def play_memo(name: str, values: list[str]) -> None:
    """Hafalannya dijalankan bridge, supaya hanya ada satu yang memegang kursor."""
    def worker() -> None:
        try:
            req = urllib.request.Request(AGENT_CHAT_URL.replace("/chat", "/hafal/jalan"), data=json.dumps({"nama": name, "isi": values}).encode(),
                                         headers={"Content-Type": "application/json", TOKEN_HEADER: load_or_create_token()}, method="POST")
            urllib.request.urlopen(req, timeout=10).close()
            return
        except urllib.error.HTTPError as problem:
            why = json.loads(problem.read() or b"{}").get("error") or str(problem)
        except (OSError, ValueError):
            why = "Layanan Chino AI tidak menjawab."
        subprocess.Popen(["notify-send", "-a", "Chino Hafal", "-i", "dialog-warning", "--", f"{name} tidak dijalankan", why])

    threading.Thread(target=worker, daemon=True).start()


def memos(query: str) -> list:
    """Hafalan yang cocok, atau yang akan dilupakan."""
    if query.lower().startswith("lupakan "):
        part = chino_hafal.key(query[8:])
        return [(f"lupakan:{m['nama']}", f"Lupakan {m['nama']}", "edit-delete", 100, 0.98, {"subtext": "Hapus hafalan ini", "category": "Chino Hafal"})
                for m in chino_hafal.load() if len(part) >= 3 and chino_hafal.key(m["nama"]).startswith(part)]
    found = []
    for memo, values in chino_hafal.match(query):
        labels = " | ".join(s["label"] for s in memo["ubah"])
        about = f"{len(memo['langkah'])} langkah, tanpa AI" + (f" · ganti isinya: {memo['nama']}: {labels}" if labels and not values else "")
        found.append((f"hafal:{json.dumps([memo['nama'], values], ensure_ascii=False)}", f"Jalankan {memo['nama']}" + (f": {', '.join(values)}" if values else ""),
                      "media-playback-start", 100, 0.98, {"subtext": about, "category": "Chino Hafal"}))
    return found


class ChinoFallbackRunner(dbus.service.Object):
    def __init__(self, bus):
        super().__init__(bus, OBJ_PATH)

    @dbus.service.method(IFACE, in_signature="s", out_signature="a(sssida{sv})")
    def Match(self, query: str):
        q = query.strip()
        if len(q) < 2:
            return []
        if q.startswith(("=", "/", "~", "!")):
            return []
        low = q.lower()

        results = []

        # Direct quick actions
        for key, (mid, title, icon, sub) in QUICK_ACTIONS.items():
            if low == key or low.startswith(f"chino {key}"):
                results.append((
                    mid,
                    title,
                    icon,
                    100,  # ExactMatch
                    0.95,
                    {"subtext": sub, "category": "Chino Workstation"},
                ))

        for mode, (label, sub, icon) in WORK_MODES.items():
            if low in ("mode", mode, f"mode {mode}"):
                results.append((f"mode:{mode}", f"Mode {label}", icon, 100, 0.97, {"subtext": sub, "category": "Mode Kerja"}))

        for command, (words, label, sub) in RECORDING.items():
            if low == "rekam" or low == words:
                results.append((f"rekam:{command}", label, "media-record", 100, 0.96, {"subtext": sub, "category": "Rekam Layar"}))

        for command, (words, label, sub, icon) in AI_CONTROL.items():
            if low in (words, words.split()[0]):
                results.append((f"kontrol:{command}", label, icon, 100, 0.99, {"subtext": sub, "category": "Chino Control"}))

        results += memos(q)
        if care := chino_rawat.matches(q):
            return results + care

        if low.split()[0] == "koleksi":
            words = q[len("koleksi"):].strip()
            return results + [(f"koleksi:{words}", f"Cari \"{words}\" di koleksi" if words else "Buka koleksi gambar", "folder-pictures", 100, 0.96,
                               {"subtext": "Gambar tersimpan dan Google Drive", "category": "Koleksi Chino"})]

        if low.split()[0] == "proyek":
            part = low[len("proyek"):].strip()
            found = [(f"proyek:{name}", f"Buka proyek {name}", "folder-development", 100, 0.96,
                      {"subtext": "Editor, terminal, dan container-nya", "category": "Proyek"}) for name in projects() if part in name.lower()]
            found += umum_projects(part)
            if found:
                return results + found

        if low.split()[0] == "webapp":
            part = q[len("webapp"):].strip()
            presets = {"ai": "https://ai.localhost", "openwebui": "http://127.0.0.1:3000", "adminer": "https://adminer.localhost",
                       "mailpit": "https://mailpit.localhost", "s3": "https://s3.localhost", "dozzle": "https://dozzle.localhost",
                       "qdrant": "https://qdrant.localhost/dashboard"}
            routes_file = Path.home() / ".config/chino/proxy-routes.json"
            if routes_file.is_file():
                try:
                    for k in json.loads(routes_file.read_text(encoding="utf-8")):
                        presets[str(k)] = f"https://{k}.localhost"
                except Exception:
                    pass
            found = [(f"webapp:{k}", f"Buka WebApp: {k}", "chromium", 100, 0.97,
                      {"subtext": v, "category": "Chromium WebApp"}) for k, v in presets.items() if not part or part.lower() in k.lower()]
            if part and not any(part.lower() == k.lower() for k in presets):
                found.append((f"webapp:{part}", f"Buka URL/Port sebagai WebApp: {part}", "chromium", 95, 0.92,
                              {"subtext": "Mode jendela aplikasi Chromium (--app=)", "category": "Chromium WebApp"}))
            if found:
                return results + found

        # Direct Chino AI query prefix (`ai: ...` / `chino: ...` / `ask: ...` / `balas: ...`)
        for pfx in ("balas:", "reply:"):
            if low.startswith(pfx):
                instr = q[len(pfx):].strip() or "buatkan balasan yang ramah dan ringkas"
                results.append((
                    f"reply:{instr}",
                    f'Draft Balasan Clipboard (Chino AI): "{instr}"',
                    "mail-reply-sender",
                    100,
                    0.96,
                    {"subtext": "Baca pesan di clipboard -> buat draft balasan & salin ulang", "category": "Chino AI"},
                ))
                return results

        for pfx in ("ai:", "chino:", "ask:"):
            if low.startswith(pfx):
                prompt = q[len(pfx):].strip()
                if prompt:
                    enc = urllib.parse.quote_plus(prompt)
                    results.append((
                        f"direct:{prompt}",
                        f'Tanya Chino AI (33 Tools): "{prompt}"',
                        "dialog-messages",
                        100,
                        0.96,
                        {"subtext": "Jawab via Chino AI Bridge + salin ke clipboard", "category": "Chino AI"},
                    ))
                    results.append((
                        f"ai:{enc}",
                        f'Buka di Open WebUI: "{prompt}"',
                        "internet-web-browser",
                        50,
                        0.50,
                        {"subtext": "http://localhost:3000", "category": "Chino AI"},
                    ))
                return results

        for prefix in ("gg:", "g:", "google:", "yt:", "archwiki:", "arch:"):
            if low.startswith(prefix):
                return results

        enc = urllib.parse.quote_plus(q)
        results.extend([
            (
                f"direct:{q}",
                f'Tanya Langsung Chino AI: "{q}"',
                "dialog-messages",
                30,
                0.15,
                {"subtext": "Kirim ke Chino AI Agent (jawaban di notifikasi + clipboard)", "category": "Web & AI"},
            ),
            (
                f"ai:{enc}",
                f'Buka di Open WebUI: "{q}"',
                "dialog-messages",
                30,
                0.14,
                {"subtext": "Buka di Open WebUI (localhost:3000)", "category": "Web & AI"},
            ),
            (
                f"google:{enc}",
                f'Cari di Google: "{q}"',
                "im-google",
                30,
                0.13,
                {"subtext": "Buka pencarian Google di browser", "category": "Web & AI"},
            ),
            (
                f"wiki:{enc}",
                f'Cari di Arch Wiki: "{q}"',
                "help-browser",
                30,
                0.12,
                {"subtext": "Cari dokumentasi resmi Arch Linux", "category": "Web & AI"},
            ),
        ])
        return results

    @dbus.service.method(IFACE, out_signature="a(sss)")
    def Actions(self):
        return []

    @dbus.service.method(IFACE, in_signature="ss", out_signature="")
    def Run(self, match_id: str, action_id: str):
        if match_id.startswith("direct:"):
            prompt = match_id[7:]
            subprocess.Popen(["notify-send", "-a", "Chino AI", "Memproses…", prompt[:120]])
            ask_chino_async(prompt)
            return
        if match_id.startswith("reply:"):
            instr = match_id[6:]
            try:
                clip = subprocess.check_output(["wl-paste", "--no-newline"], text=True, timeout=2).strip()
            except Exception:
                clip = ""
            if not clip:
                subprocess.Popen(["notify-send", "-a", "Chino AI", "Clipboard Kosong", "Salin pesan Discord terlebih dahulu."])
                return
            prompt = (
                f"Buatkan draf balasan singkat, natural, dan siap kirim untuk pesan berikut sesuai arahan: {instr}\n\n"
                f"Pesan:\n{clip[:3000]}\n\nBerikan HANYA teks balasannya saja."
            )
            subprocess.Popen(["notify-send", "-a", "Chino AI", "Menyusun Balasan…", instr[:100]])
            ask_chino_async(prompt, use_tools=False)  # isi clipboard bukan perintah pengguna
            return
        if match_id == "cmd:clip_summarize":
            try:
                clip = subprocess.check_output(["wl-paste", "--no-newline"], text=True, timeout=2).strip()
            except Exception:
                clip = ""
            if not clip:
                subprocess.Popen(["notify-send", "-a", "Chino AI", "Clipboard Kosong", "Salin percakapan Discord terlebih dahulu."])
                return
            prompt = f"Ringkas poin-poin utama dari teks/percakapan berikut secara padat dalam bahasa Indonesia:\n\n{clip[:4000]}"
            subprocess.Popen(["notify-send", "-a", "Chino AI", "Meringkas Clipboard…", f"{len(clip)} karakter"])
            ask_chino_async(prompt, use_tools=False)  # isi clipboard bukan perintah pengguna
            return
        if match_id.startswith("hafal:"):
            play_memo(*json.loads(match_id[6:]))
            return
        if match_id.startswith("rawat:"):
            chino_rawat.run(match_id)
            return
        if match_id.startswith("lupakan:"):
            chino_hafal.forget(match_id[8:])
            return
        if match_id.startswith("proyek:"):
            subprocess.Popen([str(Path.home() / ".local/bin/chino-proyek"), "open", match_id[7:]])
            return
        if match_id == "umum:buka":
            subprocess.Popen([str(Path.home() / ".local/bin/chino-proyek"), "umum"])
            return
        if match_id.startswith("koleksi:"):
            subprocess.Popen(["systemd-run", "--user", "--quiet", "--collect", "--slice=app.slice", str(Path.home() / ".local/bin/chino-koleksi"),
                              "buka", *([match_id[8:]] if match_id[8:] else [])])
            return
        if match_id.startswith("kontrol:"):
            if match_id[8:] in AI_CONTROL:
                subprocess.Popen([str(Path.home() / ".local/bin/chino-kontrol"), match_id[8:]])
            return
        if match_id.startswith("rekam:"):
            if match_id[6:] in RECORDING:
                subprocess.Popen([str(Path.home() / ".local/bin/chino-rekam"), *match_id[6:].split()])
            return
        if match_id.startswith("mode:"):
            if match_id[5:] in WORK_MODES:
                subprocess.Popen([str(Path.home() / ".local/bin/chino-mode"), match_id[5:]])
            return
        if match_id == "cmd:vesktop_focus":
            subprocess.Popen([
                "bash", "-c",
                "wid=$(kdotool search --class vesktop 2>/dev/null | head -n1); "
                "if [ -n \"$wid\" ]; then kdotool windowactivate \"$wid\"; else nohup vesktop >/dev/null 2>&1 & fi",
            ])
            return
        if match_id == "cmd:vesktop_blur":
            subprocess.Popen(["python3", str(Path.home() / ".local/bin/chino-theme"), "vesktop-blur", "toggle"])
            return
        if match_id == "cmd:rpc_toggle":
            subprocess.Popen([
                "bash", "-c",
                "if systemctl --user is-active --quiet chino-discord-rpc.service; then "
                "systemctl --user stop chino-discord-rpc.service; "
                "notify-send -a 'Chino RPC' 'Vesktop Rich Presence' 'Dimatikan (OFF)'; "
                "else systemctl --user start chino-discord-rpc.service; "
                "notify-send -a 'Chino RPC' 'Vesktop Rich Presence' 'Aktif (ON)'; fi",
            ])
            return
        if match_id == "cmd:tangkap":
            subprocess.Popen([str(Path.home() / ".local/bin/chino-tangkap")])
            return
        if match_id == "cmd:bg_chino":
            subprocess.Popen([str(Path.home() / ".local/bin/chino-bg"), "mode", "chino"])
            return
        if match_id == "cmd:bg_glass":
            subprocess.Popen([str(Path.home() / ".local/bin/chino-bg"), "mode", "glass"])
            return
        if match_id == "cmd:bg_solid":
            subprocess.Popen([str(Path.home() / ".local/bin/chino-bg"), "mode", "solid"])
            return
        if match_id == "cmd:bg_random":
            subprocess.Popen([str(Path.home() / ".local/bin/chino-bg"), "random"])
            return
        if match_id == "cmd:formaknot":
            subprocess.Popen(["systemd-run", "--user", "--quiet", "--collect", "--slice=app.slice", str(Path.home() / ".local/bin/formaknot")])
            return
        if match_id == "cmd:brankas_pick":
            subprocess.Popen([str(Path.home() / ".local/share/vicinae/scripts/chino-brankas-copy.sh")])
            return
        if match_id.startswith("cmd:webapp_"):
            app_name = match_id.split("_", 1)[1]
            subprocess.Popen([str(Path.home() / ".local/bin/chino-webapp"), app_name])
            return
        if match_id.startswith("webapp:"):
            subprocess.Popen([str(Path.home() / ".local/bin/chino-webapp"), match_id[7:]])
            return
        if match_id == "cmd:share_stop":
            subprocess.Popen([str(Path.home() / ".local/bin/chino-share"), "stop"])
            return
        if match_id == "cmd:tailscale_status":
            subprocess.Popen([
                "bash", "-c",
                "out=$(tailscale status 2>&1 | head -n 4); notify-send -a 'Tailscale' 'Status Tailscale' \"${out:-Tidak aktif}\"",
            ])
            return
        if match_id == "cmd:theme_latte":
            subprocess.Popen(["chino-theme", "latte"])
            return
        if match_id == "cmd:theme_mocha":
            subprocess.Popen(["chino-theme", "mocha"])
            return
        if match_id == "cmd:theme_toggle":
            subprocess.Popen(["chino-theme", "toggle"])
            return
        if match_id == "cmd:devenv_status":
            subprocess.Popen([
                "bash", "-c",
                "out=$(docker ps --filter name=dev- --format '{{.Names}}: {{.Status}}' | tr '\\n' '; '); "
                "notify-send -a 'DevEnv' 'Container Aktif' \"${out:-Semua container berhenti}\"",
            ])
            return
        if match_id.startswith("ai:"):
            url = f"http://localhost:3000/?q={match_id[3:]}"
        elif match_id.startswith("google:"):
            url = f"https://www.google.com/search?q={match_id[7:]}"
        elif match_id.startswith("wiki:"):
            url = f"https://wiki.archlinux.org/index.php?search={match_id[5:]}"
        else:
            return
        subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    session_bus = dbus.SessionBus()
    _bus_name = dbus.service.BusName(BUS_NAME, session_bus)
    _runner = ChinoFallbackRunner(session_bus)
    GLib.MainLoop().run()


if __name__ == "__main__":
    main()
