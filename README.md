<p align="center">
  <img src="docs/previews/hero-banner.png" alt="KDE-Chino Banner" width="100%" />
</p>

<h1 align="center">☕ KDE-Chino</h1>

<p align="center">
  <strong>Arch Linux · KDE Plasma 6 (Wayland) · Catppuccin Mocha / Latte Sapphire · Kafuu Chino Workstation</strong><br/>
  Konfigurasi terotomasi untuk lingkungan kerja full-stack developer, desktop ricing bergaya Rabbit House Café, terminal IntelliSense dengan deskripsi perintah, tema Chromium kustom, dan ekosistem AI lokal.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/OS-Arch_Linux-1793D1?style=for-the-badge&logo=arch-linux&logoColor=white" alt="Arch Linux"/>
  <img src="https://img.shields.io/badge/DE-KDE_Plasma_6_Wayland-1D99F3?style=for-the-badge&logo=kde&logoColor=white" alt="KDE Plasma 6"/>
  <img src="https://img.shields.io/badge/Theme-Catppuccin_Mocha_Sapphire-74C7EC?style=for-the-badge" alt="Catppuccin Mocha"/>
  <img src="https://img.shields.io/badge/Terminal-Kitty_%2B_Zsh_%2B_Zellij-B4BEFE?style=for-the-badge" alt="Kitty Zsh Zellij"/>
  <img src="https://img.shields.io/badge/AI-Ollama_CUDA_%2B_Chino_Bridge-A6E3A1?style=for-the-badge" alt="Ollama CUDA"/>
</p>

---

## ✨ Previews

### 1. Terminal (`Kitty` · `Fastfetch` Text-Mosaic · `Zsh` Command Clues)
Dilengkapi generator logo Kafuu Chino transparan ([`build-chino-logos.py`](tools/build-chino-logos.py)) dengan mode **Text-Mosaic**, **Pure ASCII PNG**, **Transparent Cutout**, dan **ANSI Text**, serta indeks clue **3.900+ command** ([`build-zsh-cmd-clues.py`](home/.local/bin/build-zsh-cmd-clues.py)) yang tampil real-time di `zsh-autocomplete`.

<p align="center">
  <img src="docs/previews/terminal-showcase.png" alt="Terminal Fastfetch and Zsh Clues Preview" width="100%" />
</p>

### 2. Chromium Custom UI & Rabbit House Home (`Mocha` / `Latte` + VA-API Wayland)
Mengubah **Tab Strip**, **Navbar**, **Tab Aktif/Non-Aktif**, **Omnibox**, **Toolbar Icons** ([`build-chromium-theme.py`](tools/build-chromium-theme.py)), serta halaman **New Tab / Home** dengan searchbar multi-engine, grid shortcut dev lokal, catatan cepat, dan 5 pilihan kostum Kafuu Chino.

<p align="center">
  <img src="docs/previews/chromium-newtab-preview.png" alt="Chromium Rabbit House Home Preview" width="100%" />
</p>

### 3. Desktop Themes, SDDM Greeter & Kafuu Chino Cutout Sprites
Mode default **Catppuccin Mocha (Dark)** dengan opsi toggle instan **Latte ↔ Mocha** (`Meta + Shift + T`), layar login SDDM kustom Rabbit House Café, serta koleksi sprite transparan untuk plasmoid maskot & New Tab.

<p align="center">
  <img src="docs/previews/themes-and-sddm-preview.png" alt="Themes, SDDM, and Sprites Showcase" width="100%" />
</p>

---

## 🧩 Arsitektur Ekosistem

```mermaid
flowchart LR
    T["chino-theme<br/>(Mocha / Latte)"] --> KDE["KDE Plasma 6<br/>Panel Colorizer · Breeze"]
    T --> TERM["Kitty · Yazi · btop<br/>Fastfetch · Delta · Neovim"]
    T --> APPS["Code - OSS · Vesktop<br/>Chromium New Tab"]
    T --> WIDGETS["7 Custom Plasmoids<br/>(DevDock, Pomodoro, AI, Mascot...)"]

    AI["chino-ai-agent.py<br/>(127.0.0.1:18789)"] --> OLLAMA["Ollama CUDA / BYOK"]
    AI --> PLUGINS["~/.local/share/chino-ai/plugins/<br/>(Extensible Plugins)"]
    KRUNNER["chino-krunner-service.py"] --> AI

    DEVENV["devenv CLI<br/>(Docker Compose)"] --> DB["Postgres 18 · MySQL 8.4 · SQL Server<br/>Redis 7 · Mongo 8 · Adminer · Mailpit"]
```

---

## 🚀 Fitur Utama

| Kategori | Komponen & Kemampuan |
| :--- | :--- |
| **Desktop & Ricing** | KDE Plasma 6 Wayland dengan gaya jendela **Breeze** (Klassy dan Kvantum ikut terpasang, tetapi tidak aktif), **Better Blur DX**, **Panel Colorizer**, **Smart Video Wallpaper Reborn**, **Tela Circle Blue**, font `Nunito` + `JetBrainsMono Nerd Font`, serta tema SDDM kustom [`chino-rabbit-house`](system/usr/share/sddm/themes/chino-rabbit-house/). |
| **Theme Switcher** | [`chino-theme`](home/.local/bin/chino-theme) menyinkronkan warna **Mocha ↔ Latte** secara live ke KDE, Kvantum, GTK3/4, Kitty (`SIGUSR1`), Code-OSS, Vesktop (`quickCss.css`), Yazi, `btop`, `git-delta`, Neovim, Fastfetch, Chromium New Tab, Dynamic Island, dan semua plasmoid kustom. |
| **Terminal & Zsh Clues** | `Kitty` + terminal turun (`Ctrl + Alt + T`, [`quick-access-terminal.conf`](home/.config/kitty/quick-access-terminal.conf)), `Zellij` ([`dev.kdl`](home/.config/zellij/layouts/dev.kdl)), `Yazi`, `zsh-autocomplete`, `carapace`, `atuin`, `direnv`, `fzf`, `zoxide`, `starship`, `eza`, `bat`, `rg`, `fd`, `delta`, `xh`, `yq`, `just`, plus `clue <cmd>` untuk penjelasan perintah. |
| **Editor & IDE** | **Neovim 0.13** modular (`lazy.nvim`, Catppuccin, Treesitter, Telescope, Oil, Conform, Gitsigns, Lualine, Which-Key) di [`home/.config/nvim`](home/.config/nvim/init.lua) + **Code - OSS** ([`settings.json`](<home/.config/Code - OSS/User/settings.json>)). |
| **Chromium Tuning** | Native Wayland + NVDEC/VA-API flags ([`chromium-flags.conf`](home/.config/chromium-flags.conf)), managed privacy/Memory Saver policy ([`chino-chromium.json`](system/etc/chromium/policies/managed/chino-chromium.json)), unpacked Catppuccin themes, dan ekstensi **Chino Rabbit House Home**. |
| **DevEnv & AI Lokal** | Stack container *on-demand* (`restart: "no"`, terikat ke `127.0.0.1`) via [`devenv`](home/.local/bin/devenv) (PostgreSQL 18, MySQL 8.4, SQL Server 2022, Redis 7, MongoDB 8, Adminer, **Mailpit**), `ollama-cuda`, `open-webui`, bridge AI [`chino-ai-agent.py`](home/.local/bin/chino-ai-agent.py) (mendukung plugin eksternal di `~/.local/share/chino-ai/plugins/`), dan KRunner service. |
| **Security & Daily** | `firewalld` + `plasma-firewall`, `earlyoom`, `timeshift` + `restic`, `gitleaks`, `dive`, `caddy`, `mkcert`, `tailscale`, `cloudflared`, `gpu-screen-recorder` (NVENC), `satty`, `obsidian`, `libreoffice-fresh`, `amberol`, `vesktop`, dan `LocalSend`. |

---

## 🪄 Widget Kustom KDE Plasma 6 (`home/.local/share/plasma/plasmoids/`)

<p align="center">
  <img src="docs/previews/desktop.webp" alt="Desktop dengan panel, jam, statistik, kartu foto, dan maskot" width="100%" />
  <img src="docs/previews/widgets.webp" alt="Popup DevDock dan Pomodoro" width="80%" />
</p>

Aturan tampilannya: Nunito untuk kata dan JetBrains Mono untuk angka, teks minimal 12 px, border 1 px, sudut 12/8/6 px, dan jarak 48 px dari tepi layar. `tests/test_widgets.py` dan `tests/test_layout.py` menjaganya.

- **`local.chino.devdock`** — Mode kerja (Biasa, Fokus, Ngoding, Gaming, Hemat) yang mengatur notifikasi, tenaga, layar, dan container sekaligus lalu mengembalikannya, ringkasan `chino doctor`, kontrol 1-klik container `devenv`, unload VRAM Ollama, switcher `power-profiles-daemon`, slider brightness monitor eksternal (`ddcutil`), serta toggle tema.
- **Kontrol Acer** (pengganti NitroSense, khusus Nitro V 16 ANV16-71) — Mode Hemat sampai Turbo dan kipas Otomatis, 50%, 75%, atau Maksimal dari **DevDock**, tanpa password. Memakai driver bawaan kernel ([`acer-control`](system/usr/local/lib/chino/acer-control)). Kipas kembali ke Otomatis saat laptop tidur, reboot, atau penjaganya berhenti. Pada 100 °C muncul peringatan ([`chino-heat-guard.py`](home/.local/bin/chino-heat-guard.py)): tutup aplikasi terberat, tunda 3 menit, atau matikan laptop. Di laptop lain, bagian ini tidak dipasang; daftar modelnya ada di `[[only]]` di `manifest.toml`.
- **`local.chino.pomodoro`** — *Rabbit House Timer* dengan Auto DND, Auto Musik (`playerctl`), dan pencatat durasi sesi fokus.
- **`local.chino.sholat`** — Jadwal sholat Kemenag di panel, diambil sebulan sekali untuk kota dari lokasi perangkat (paket `geoclue`) atau yang dipilih sendiri. Tanpa notifikasi dan tanpa suara.
- **`local.chino.suhu`** — Suhu CPU di panel, diperbarui tiap 2 detik; GPU, RAM, SSD, WiFi, dan putaran kipas di popup. Suhu GPU dibaca dari sensor Acer supaya kartu NVIDIA tetap bisa tidur.
- **`local.chino.catatan`** — Catatan di panel atas, tersimpan sendiri ke `~/.local/share/chino/catatan.ini` sambil diketik, jadi tetap ada setelah laptop mati. Ikut `chino-backup`.
- **`local.chino.ai`** — Asisten AI desktop dengan tema dinamis, screenshot area (`spectacle`), dan memori persisten.
- **`local.chino.mascot`** — Maskot interaktif Kafuu Chino & Tippy transparan di desktop (8 kostum cutout yang berganti tiap hari atau mengikuti mode kerja, animasi mengambang, Tippy berkedip, dan balon dialog). Memberi kabar saat RAM hampir penuh, backup tertunda, atau sudah 90 menit tanpa istirahat ([`chino-watch.py`](home/.local/bin/chino-watch.py)).
- **`local.chino.photocard`** — Kartu Polaroid Chino dengan mode *Follow Now Playing* (`♪`) dan toggle Fit/Crop (`⤢/⊞`).
- **`local.chino.glasscalendar`** & **`local.chino.glassnote`** — Kalender dan catatan kaca transparan di desktop.
- **`local.chino.discord-rpc`** ([`chino-discord-rpc.py`](home/.local/bin/chino-discord-rpc.py) / [`chino-rpc`](home/.local/bin/chino-rpc)) — Rich Presence kustom untuk Vesktop (Pomodoro, MPRIS `playerctl`, dan konteks IDE/DevEnv) dengan ikon tematik ([`assets/rpc-icons`](assets/rpc-icons)), kontrol toggle langsung di **DevDock**, preset privasi (`full`, `balanced`, `privacy`, `minimal`), serta dukungan *custom* Discord Application ID.

---

## ⌨️ Shortcut Utama

| Shortcut | Aksi |
| :--- | :--- |
| `Meta + Shift + T` | Toggle tema Catppuccin Mocha ↔ Latte (`chino-theme toggle`) |
| `Meta + Shift + M` | Mode kerja berikutnya; boleh ditekan beberapa kali, yang dijalankan hanya yang terakhir ([`chino-mode`](home/.local/bin/chino-mode)) |
| `Meta + Shift + C` | Pilih area layar, teksnya masuk clipboard ([`chino-salin-teks`](home/.local/bin/chino-salin-teks), diproses di laptop) |
| `Meta + Shift + R` | Mulai atau hentikan rekaman layar ke `~/Videos/Rekaman` ([`chino-rekam`](home/.local/bin/chino-rekam)); island menampilkan durasinya, klik untuk berhenti |
| `Ctrl + Alt + T` | Terminal yang turun dari atas layar |
| `Alt + Space` / `Meta + P` | KRunner (`ai: <tanya>`, `balas: <arahan>`, `ringkas`, `mocha`, `latte`, `devenv`, `vesktop`, nama mode kerja, `proyek <nama>`, `rekam`, `koleksi <kata>`) |

`proyek <nama>` membuka folder di `~/Projects` di editor dan terminal ([`chino-proyek`](home/.local/bin/chino-proyek)). Container dan editornya bisa diatur di `~/.config/chino/projects.json`: `{"toko": {"services": ["postgres"], "editor": "code"}}`.

---

## 🌙 Kursor, Splash, Layar Kunci, dan Popup

- **Kursor `chino-kelinci-malam`** digambar oleh [`tools/gambar_kursor.py`](tools/gambar_kursor.py), tanpa file gambar luar.
- **Splash** bergerak dan berganti setiap login. Gambarnya diambil dari `~/.local/share/chino/splash`; folder itu tidak ada di repo. Jika kosong, yang tampil Tippy.
- **Layar kunci** memakai latar [`local.chino.lockscreen`](home/.local/share/plasma/wallpapers/local.chino.lockscreen); jam dan kolom password tetap milik KDE.
- **Notifikasi, popup, tooltip, dan dock** transparan dengan blur, dibuat oleh [`tools/gambar_tema.py`](tools/gambar_tema.py).

---

## 🖼️ Koleksi Gambar dari Google Drive

`koleksi <kata>` di KRunner membuka galeri untuk satu folder Google Drive yang privat. Daftarnya dimuat hanya saat diminta, dan hanya gambar yang dipilih yang diunduh ke `~/Pictures/Koleksi-Chino`. Gambar itu bisa dijadikan wallpaper, dipasang di kartu foto, atau dipotong untuk splash. Cara mengatur izinnya ada di [`docs/koleksi-drive.md`](docs/koleksi-drive.md).

---

## 📦 Struktur Direktori

```text
chino, chinolib/     perintah utama
manifest.toml        pengecualian: file yang ditautkan, dan nilai yang tetap milik laptop
home/                meniru ~ ; letak file di sini sama dengan letaknya di laptop
system/              meniru / ; hanya dipasang oleh `chino system`
layout/              pengaturan KDE (kde.json), panel dan widget (plasma.json)
theme/palette.json   warna Mocha dan Latte yang dipakai chino-theme
packages/            inti, aplikasi, nvidia, dan ekstensi Code - OSS
assets/              wallpaper, sprite, ikon
stacks/              docker-compose untuk dev-env dan open-webui (tanpa .env)
tools/               pembuat tema Vesktop dan Chromium, logo, ikon, kursor, dan tema popup
docs/ tests/         dokumentasi dan tes
```

Widget buatan orang lain dan lisensinya ada di [`docs/pihak-ketiga.md`](docs/pihak-ketiga.md).

---

## 🛠️ Memasang dan Merawat

### 1. Laptop baru (Arch Linux)
```bash
sudo pacman -Syu --needed git python
git clone https://github.com/GorudenTaiga/KDE-Chino.git ~/Projects/KDE-Chino
cd ~/Projects/KDE-Chino
./chino install                    # atau: ./chino install --tanpa nvidia,aplikasi
./chino system                     # file /etc, layanan, firewall, dan layar login; memakai sudo
```
> **Belum diuji sampai selesai di Arch kosong.** Yang sudah terbukti di mesin virtual (Desember 2026): semua paket resmi dan `yay` terpasang. Paket AUR berikutnya, pengaturan KDE, panel, dan `chino system` baru diuji dengan program tiruan. Jika ada langkah yang gagal, `chino install` menyebutkannya di akhir dan aman dijalankan ulang. Untuk mengulang ujinya: `tests/vm.sh` (butuh `qemu-base` dan sekitar 15 GB kosong).

Jika Plasma belum pernah dibuka, login sekali, lalu jalankan `chino layout apply --reset`. `chino install` mencetak langkah lain yang tersisa di akhir.

### 2. Perintah sehari-hari

| Perintah | Kegunaan |
| :--- | :--- |
| `chino sync` | Simpan perubahan di laptop ke repo. File baru: `chino sync ~/.config/contoh` |
| `chino apply` | Pasang isi repo ke laptop. Perbedaan ditampilkan dan ditanyakan dulu; versi lama masuk `~/.local/state/chino/backup/` |
| `chino apply --dry-run --detail` | Lihat perbedaannya saja |
| `chino layout apply` | Pasang susunan panel dan widget. Widget tambahan Anda dibiarkan, kecuali dengan `--reset` |
| `chino doctor` | Periksa swap, disk, backup, service, dan perubahan yang belum disimpan |
| `tools/ukur_widget.py desktop` | Ukur CPU `plasmashell` dan KWin selama 20 detik (setelah fase 3: 1,4% dan 2,9% saat jendela maximize) |

`chino sync` menolak file yang memuat kunci rahasia, dan tidak pernah menghapus file dari repo.

### 3. Mengaktifkan Tema & Home di Chromium
1. Buka `chrome://extensions` di Chromium dan aktifkan **Developer mode**.
2. Klik **Load unpacked** lalu muat:
   - Tema browser: `~/.local/share/chino-chromium-themes/chino-mocha` *(atau `chino-latte`)*
   - Tampilan Home & Searchbar: `~/.local/share/chino-chromium-newtab`
3. Restart Chromium agar `--ozone-platform-hint=auto`, akselerasi GPU/NVDEC, dan managed policy aktif penuh.

### 4. DevEnv dan Backup
```bash
# Menyalakan service database tertentu saja (hemat RAM)
devenv up postgres redis mailpit

# Backup data harian berjalan otomatis (chino-backup.timer) dengan restic
chino-backup status
chino-backup restore-test
```

---

## 💡 Catatan Terminal & Fastfetch
- Jalankan `ff` di Kitty untuk **Text-Mosaic PNG** default, atau coba `ff-pure`, `ff-cutout`, `ff-text`, dan ubah default permanen lewat `ff-style [mosaic|pure|cutout]`.
- Ketik `clue <nama_perintah>` (contoh: `clue devenv`, `clue rg`, `clue xh`) untuk melihat penjelasan cepat suatu perintah, dan `clues-refresh` setelah menginstall paket baru.
