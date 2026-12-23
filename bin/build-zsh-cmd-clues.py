#!/usr/bin/env python3
"""Generate ~/.cache/zsh/cmd-descriptions.zsh for rich command tooltips in zsh-autocomplete.

Priority order for each command description:
  1. Curated Indonesian developer & workstation descriptions (aliases, custom scripts, modern CLI)
  2. Carapace --list descriptions (600+ CLI tools)
  3. Arch pacman package descriptions mapped to binaries in /usr/bin and /usr/sbin
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

OUT_FILE = Path.home() / ".cache/zsh/cmd-descriptions.zsh"

# Curated, concise Indonesian descriptions for workspace aliases, scripts, and daily dev CLIs
CURATED: dict[str, str] = {
    # Custom Chino Workstation & Aliases
    "ff": "Info sistem + maskot Kafuu Chino (fastfetch)",
    "ff-mosaic": "Fastfetch dengan pola teks ASCII Kafuu Chino",
    "ff-pure": "Fastfetch 100% pola teks karakter Kafuu Chino",
    "ff-cutout": "Fastfetch dengan gambar cutout Kafuu Chino transparan",
    "ff-text": "Fastfetch teks ANSI terminal murni (tanpa gambar)",
    "ff-style": "Ganti gaya default gambar ff (mosaic/pure/cutout)",
    "fastfetch": "Tampilkan informasi sistem, CPU, GPU, & OS di terminal",
    "lg": "Buka Lazygit — UI interaktif untuk mengelola Git",
    "lazygit": "UI terminal interaktif untuk Git (commit, diff, branch, rebase)",
    "lzd": "Buka Lazydocker — UI interaktif untuk container Docker",
    "lazydocker": "UI terminal interaktif untuk memantau & kelola Docker",
    "nv": "Buka editor teks Neovim",
    "nvim": "Neovim — editor teks terminal modern + plugin LSP",
    "vim": "Editor teks terminal Vi Improved",
    "nano": "Editor teks terminal sederhana & mudah dipakai",
    "ls": "Tampilkan isi folder modern dengan ikon & warna (eza)",
    "ll": "Tampilkan isi folder lengkap (izin, ukuran, waktu) via eza",
    "la": "Tampilkan semua file termasuk file tersembunyi (dotfile)",
    "lt": "Tampilkan struktur folder berbentuk pohon (tree)",
    "eza": "Pengganti modern 'ls' dengan warna, ikon, & status Git",
    "cat": "Tampilkan isi file dengan syntax highlighting (bat)",
    "bat": "Pengganti 'cat' dengan nomor baris, Git diff, & warna",
    "md": "Baca file Markdown dengan format cantik di terminal (glow)",
    "glow": "Render & baca file Markdown langsung di terminal",
    "icat": "Tampilkan gambar PNG/JPG langsung di dalam terminal Kitty",
    "img": "Tampilkan gambar rata kiri di terminal Kitty",
    "c": "Bersihkan layar terminal (clear)",
    "clear": "Bersihkan tampilan layar terminal",
    "..": "Pindah satu tingkat ke folder induk (cd ..)",
    "...": "Pindah dua tingkat ke folder induk (cd ../..)",
    "grep": "Cari pola teks di dalam file atau output perintah",
    "rg": "Ripgrep — cari teks super cepat di seluruh codebase",
    "fd": "Cari file dan folder super cepat (pengganti find)",
    "fzf": "Pencarian fuzzy interaktif untuk file, history, & daftar",
    "z": "Lompat cepat ke folder yang sering dikunjungi (zoxide)",
    "zi": "Pilih folder yang sering dikunjungi secara interaktif (zoxide)",
    "zoxide": "Pengganti 'cd' pintar yang mengingat riwayat folder",
    "yazi": "File manager terminal cepat dengan preview gambar & kode",
    "zellij": "Terminal multiplexer — bagi layar jadi beberapa pane & tab",
    "kitty": "Emulator terminal GPU-accelerated dengan dukungan gambar",
    "devenv": "Kelola container DB lokal (Postgres, MySQL, Redis, Mongo, Mailpit)",
    "chino-theme": "Ganti tema desktop & terminal (mocha / latte / vesktop-blur)",
    "chino-rpc": "Konfigurasi & monitor Vesktop Rich Presence (toggle/preset/setup)",
    "chino-discord-rpc.py": "Daemon Vesktop Rich Presence (Pomodoro, MPRIS, Coding)",
    "chino-ai-agent.py": "Bridge HTTP lokal AI Agent dengan OS tools & plugin loader",
    "chino-krunner-service.py": "Layanan KRunner untuk query Chino AI & aksi cepat",
    "toggle-scratchpad.sh": "Tampilkan/sembunyikan terminal drop-down Kitty",
    "clue": "Lihat penjelasan ringkas & contoh penggunaan suatu perintah",
    # Git, HTTP, Data & Modern Dev CLIs
    "git": "Sistem kontrol versi kode sumber (commit, branch, merge)",
    "gh": "GitHub CLI — kelola repo, PR, issue, & release dari terminal",
    "gk": "GitKraken CLI — utilitas Git & workspace GitKraken",
    "delta": "Penampil diff Git berwarna & side-by-side",
    "atuin": "Riwayat perintah terminal searchable & tersinkron SQLite (Ctrl+R)",
    "direnv": "Otomatis muat/lepas file .env saat masuk folder proyek",
    "just": "Command runner proyek modern (alternatif Makefile yang simpel)",
    "j": "Alias cepat untuk 'just' (jalankan resep dari justfile)",
    "xh": "Kirim HTTP/REST API request ramah manusia (pengganti curl)",
    "http": "Kirim HTTP request via xh (contoh: http :3000/api)",
    "https": "Kirim HTTPS request via xh",
    "curl": "Transfer data & uji endpoint HTTP/HTTPS dari terminal",
    "wget": "Unduh file dari URL web/FTP via terminal",
    "jq": "Filter, format, & olah data JSON di terminal",
    "yq": "Filter, format, & olah file YAML, XML, dan TOML",
    "gitleaks": "Scan repo Git dari kebocoran API key, token, atau password",
    "dive": "Analisis isi layer & ukuran image Docker agar lebih ramping",
    "caddy": "Web server & reverse proxy lokal dengan HTTPS otomatis",
    "mkcert": "Buat sertifikat SSL/TLS lokal terpercaya untuk localhost",
    "hyperfine": "Benchmark kecepatan eksekusi perintah dengan statistik akurat",
    "tailscale": "VPN mesh privat antar laptop, HP, dan server",
    "cloudflared": "Buat tunnel HTTPS publik aman ke localhost (Cloudflare)",
    "dust": "Visualisasi pemakaian ruang disk per folder di terminal",
    "du": "Lihat ukuran pemakaian disk per folder (dust)",
    "df": "Lihat sisa kapasitas ruang disk setiap partisi",
    "free": "Tampilkan pemakaian RAM dan swap sistem",
    "btop": "Monitor CPU, RAM, disk, jaringan, & proses interaktif",
    "htop": "Monitor proses sistem & CPU/RAM di terminal",
    "nvtop": "Monitor pemakaian GPU NVIDIA, VRAM, & suhu real-time",
    "nvidia-smi": "Status driver, VRAM, & proses GPU NVIDIA",
    # Languages, Package Managers & Runtimes
    "node": "Runtime JavaScript/TypeScript Node.js",
    "npm": "Package manager standar Node.js",
    "npx": "Jalankan paket CLI npm tanpa menginstall global",
    "pnpm": "Package manager JS/TS cepat & hemat disk (hardlink store)",
    "yarn": "Package manager JavaScript Yarn",
    "bun": "Runtime, bundler, & package manager JS/TS super cepat",
    "fnm": "Manajer versi Node.js cepat (otomatis ikut .nvmrc)",
    "tsc": "Compiler & type-checker TypeScript",
    "php": "Interpreter bahasa pemrograman PHP",
    "composer": "Dependency & package manager untuk proyek PHP/Laravel",
    "python": "Interpreter bahasa pemrograman Python",
    "python3": "Interpreter bahasa pemrograman Python 3",
    "pip": "Installer paket Python standar",
    "uv": "Manajer paket, venv, & versi Python super cepat berbasis Rust",
    "rustc": "Compiler bahasa pemrograman Rust",
    "cargo": "Build tool & package manager ekosistem Rust",
    "java": "Runtime Java Virtual Machine (JVM)",
    "gcc": "GNU C Compiler",
    "g++": "GNU C++ Compiler",
    "cmake": "Build system generator untuk proyek C/C++",
    "make": "Build automation tool menggunakan Makefile",
    # Containers, Databases & AI
    "docker": "Kelola container, image, volume, & jaringan Docker",
    "docker-compose": "Jalankan multi-container dari file docker-compose.yml",
    "psql": "Klien CLI interaktif untuk database PostgreSQL",
    "mariadb": "Klien CLI interaktif untuk database MariaDB / MySQL",
    "mysql": "Klien CLI interaktif untuk database MySQL",
    "sqlite3": "Klien CLI untuk database file lokal SQLite",
    "duckdb": "Engine SQL analitik in-process untuk CSV/Parquet/JSON",
    "ollama": "Unduh & jalankan model AI LLM lokal (CUDA/CPU)",
    "agy": "Antigravity CLI — asisten AI coding di terminal",
    "opencode": "OpenCode CLI — AI coding agent di terminal",
    "aider": "Aider — pair programming AI langsung dengan Git commit",
    "goose": "Goose CLI — AI developer agent lokal/BYOK",
    # Arch Linux, System, Security, Backup & Media
    "pacman": "Package manager resmi Arch Linux (install, update, hapus paket)",
    "yay": "AUR helper Arch Linux (install paket resmi + komunitas AUR)",
    "paccache": "Bersihkan cache paket lama pacman agar disk lega",
    "systemctl": "Kelola layanan & timer systemd (--user untuk layanan user)",
    "journalctl": "Lihat log sistem & layanan systemd",
    "firewall-cmd": "Kelola aturan firewall aktif (firewalld) dari terminal",
    "timeshift": "Buat & pulihkan snapshot sistem Arch Linux",
    "restic": "Backup file & proyek terenkripsi, cepat, & terdeduplikasi",
    "kdotool": "Otomasi & kontrol jendela KDE Plasma Wayland via skrip",
    "qdbus6": "Komunikasi D-Bus KDE Plasma 6 (KWin, PlasmaShell, dsb.)",
    "kwriteconfig6": "Ubah file konfigurasi KDE Plasma 6 secara terprogram",
    "playerctl": "Kontrol pemutar media aktif (play, pause, next, metadata)",
    "wl-copy": "Salin teks/data ke clipboard Wayland",
    "wl-paste": "Tempel/baca isi clipboard Wayland",
    "spectacle": "Ambil screenshot layar/area di KDE Plasma",
    "satty": "Anotasi screenshot cepat (panah, teks, blur) di Wayland",
    "gpu-screen-recorder": "Rekam layar mulus memakai NVENC GPU NVIDIA di Wayland",
    "tesseract": "Ekstrak teks dari gambar (OCR, mendukung English & Indo)",
    "ffmpeg": "Konversi, potong, & proses file video/audio",
    "ffprobe": "Periksa metadata, codec, & resolusi file media",
    "ffplay": "Putar file video/audio ringan via FFmpeg",
    "magick": "ImageMagick — ubah ukuran, format, & olah gambar via CLI",
    "rsvg-convert": "Render file vektor SVG menjadi PNG/PDF tajam",
    "chafa": "Tampilkan gambar sebagai seni karakter ASCII/Unicode di terminal",
    "mpv": "Pemutar video & media ringan berkinerja tinggi",
    "code": "Buka editor VS Code / Code - OSS",
    "code-oss": "Buka editor Code - OSS",
    "vesktop": "Klien Discord dengan Vencord & share screen Wayland",
    "chromium": "Browser web Chromium (teroptimasi Wayland & NVDEC)",
    "bruno": "Klien uji REST/GraphQL API open-source (pengganti Postman)",
    "dbeaver": "GUI manajer database universal (Postgres, MySQL, SQL Server, dll.)",
    "obsidian": "Aplikasi catatan & second brain berbasis Markdown lokal",
    "kdeconnect-cli": "Kirim file, ping, atau kontrol HP Android lewat KDE Connect",
    "ddcutil": "Atur kecerahan & setting monitor eksternal via DDC/CI",
    # Classic Unix Essentials
    "cd": "Pindah direktori kerja saat ini",
    "pwd": "Tampilkan jalur direktori kerja saat ini",
    "cp": "Salin file atau direktori",
    "mv": "Pindahkan atau ubah nama file/direktori",
    "rm": "Hapus file atau direktori",
    "mkdir": "Buat direktori baru",
    "touch": "Buat file kosong baru atau perbarui timestamp file",
    "chmod": "Ubah hak akses (permission) file atau direktori",
    "chown": "Ubah pemilik & grup file atau direktori",
    "ln": "Buat tautan (symlink / hardlink) ke file atau direktori",
    "find": "Cari file dan direktori berdasarkan nama, tipe, atau ukuran",
    "tar": "Arsipkan & kompres/ekstrak file (.tar.gz, .tar.zst, dll.)",
    "7z": "Kompres & ekstrak arsip (7z, zip, rar, tar)",
    "unzip": "Ekstrak file arsip .zip",
    "ps": "Tampilkan daftar proses yang sedang berjalan",
    "kill": "Kirim sinyal untuk menghentikan proses berdasarkan PID",
    "pkill": "Hentikan proses berdasarkan nama program",
    "pgrep": "Cari PID proses yang sedang berjalan berdasarkan nama",
    "which": "Tunjukkan lokasi binary suatu perintah di $PATH",
    "type": "Cek apakah perintah berupa alias, function, builtin, atau binary",
    "env": "Tampilkan atau jalankan perintah dengan environment variable tertentu",
    "export": "Tetapkan environment variable untuk sesi shell & sub-proses",
    "source": "Muat & jalankan skrip shell di sesi terminal saat ini",
    "ssh": "Terhubung ke server remote dengan aman via SSH",
    "scp": "Salin file antar komputer lokal dan remote via SSH",
    "rsync": "Sinkronkan & salin file secara cepat dengan delta transfer",
    "ip": "Lihat & atur IP, interface jaringan, dan routing",
    "ss": "Periksa port yang sedang terbuka & koneksi socket aktif",
    "ping": "Uji konektivitas jaringan & latensi ke host/IP",
    "dig": "Periksa catatan DNS domain (A, AAAA, MX, TXT, CNAME)",
    "lsblk": "Tampilkan daftar disk, partisi, & titik mount",
    "lscpu": "Tampilkan detail arsitektur & core CPU",
    "lspci": "Tampilkan daftar perangkat PCI/GPU/jaringan",
    "lsusb": "Tampilkan daftar perangkat USB yang terhubung",
    "uname": "Tampilkan informasi kernel Linux & arsitektur sistem",
    "sudo": "Jalankan perintah dengan hak akses administrator (root)",
    "chsh": "Ubah shell login default pengguna",
    "exit": "Keluar / tutup sesi shell terminal saat ini",
}


def load_carapace_descriptions() -> dict[str, str]:
    descs: dict[str, str] = {}
    try:
        raw = subprocess.check_output(["carapace", "--list"], stderr=subprocess.DEVNULL, text=True, timeout=6)
        data = json.loads(raw)
        if isinstance(data, dict):
            for cmd, entries in data.items():
                if not isinstance(entries, list):
                    continue
                for entry in entries:
                    if isinstance(entry, dict) and entry.get("description"):
                        descs[cmd] = str(entry["description"]).strip()
                        break
    except Exception:
        pass
    return descs


def load_pacman_bin_descriptions() -> dict[str, str]:
    """Map /usr/bin/* binaries to their owning Arch package's 1-line description."""
    pkg_desc: dict[str, str] = {}
    bin_desc: dict[str, str] = {}
    try:
        qi = subprocess.check_output(["pacman", "-Qi"], stderr=subprocess.DEVNULL, text=True, timeout=8)
        cur_name = ""
        for line in qi.splitlines():
            if line.startswith("Name            : "):
                cur_name = line.split(": ", 1)[1].strip()
            elif line.startswith("Description     : ") and cur_name:
                pkg_desc[cur_name] = line.split(": ", 1)[1].strip()
                cur_name = ""
    except Exception:
        return bin_desc

    try:
        ql = subprocess.check_output(["pacman", "-Ql"], stderr=subprocess.DEVNULL, text=True, timeout=8)
        for line in ql.splitlines():
            parts = line.split(None, 1)
            if len(parts) != 2:
                continue
            pkg, path = parts
            if path.startswith(("/usr/bin/", "/usr/sbin/")) and not path.endswith("/"):
                cmd = os.path.basename(path)
                if cmd and cmd not in bin_desc and pkg in pkg_desc:
                    desc = pkg_desc[pkg]
                    if cmd.lower() != pkg.lower():
                        bin_desc[cmd] = f"{desc} ({pkg})"
                    else:
                        bin_desc[cmd] = desc
    except Exception:
        pass
    return bin_desc


def zsh_single_quote(s: str) -> str:
    clean = " ".join(s.replace("\n", " ").replace("\r", " ").split())
    if len(clean) > 78:
        clean = clean[:75].rstrip() + "..."
    return "'" + clean.replace("'", "'\\''") + "'"


def main() -> None:
    merged: dict[str, str] = {}
    merged.update(load_pacman_bin_descriptions())
    merged.update(load_carapace_descriptions())
    merged.update(CURATED)

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Auto-generated by build-zsh-cmd-clues.py — command tooltips for zsh-autocomplete",
        "typeset -gA _command_descriptions",
        "_command_descriptions=(",
    ]
    for cmd in sorted(merged.keys()):
        if not cmd or "\n" in cmd or "'" in cmd or " " in cmd:
            continue
        lines.append(f"  {zsh_single_quote(cmd)} {zsh_single_quote(merged[cmd])}")
    lines.append(")")
    OUT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[zsh-clues] Generated {len(merged)} command descriptions -> {OUT_FILE}")


if __name__ == "__main__":
    main()
