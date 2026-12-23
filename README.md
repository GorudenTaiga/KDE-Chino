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
Dilengkapi generator logo Kafuu Chino transparan ([`build-chino-logos.py`](configs/fastfetch/build-chino-logos.py)) dengan mode **Text-Mosaic**, **Pure ASCII PNG**, **Transparent Cutout**, dan **ANSI Text**, serta indeks clue **3.900+ command** ([`build-zsh-cmd-clues.py`](bin/build-zsh-cmd-clues.py)) yang tampil real-time di `zsh-autocomplete`.

<p align="center">
  <img src="docs/previews/terminal-showcase.png" alt="Terminal Fastfetch and Zsh Clues Preview" width="100%" />
</p>

### 2. Chromium Custom UI & Rabbit House Home (`Mocha` / `Latte` + VA-API Wayland)
Mengubah **Tab Strip**, **Navbar**, **Tab Aktif/Non-Aktif**, **Omnibox**, **Toolbar Icons** ([`build-chromium-theme.py`](configs/chromium/build-chromium-theme.py)), serta halaman **New Tab / Home** dengan searchbar multi-engine, grid shortcut dev lokal, catatan cepat, dan 5 pilihan kostum Kafuu Chino.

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
    T["chino-theme<br/>(Mocha / Latte)"] --> KDE["KDE Plasma 6<br/>Kvantum · Klassy · Panel Colorizer"]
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
| **Desktop & Ricing** | KDE Plasma 6 Wayland, **Klassy**, **Kvantum** (frosted glass), **Better Blur DX**, **Panel Colorizer**, **Smart Video Wallpaper Reborn**, **Tela Circle Blue**, font `Nunito` + `JetBrainsMono Nerd Font`, serta tema SDDM kustom [`chino-rabbit-house`](sddm/chino-rabbit-house/). |
| **Theme Switcher** | [`chino-theme`](bin/chino-theme) menyinkronkan warna **Mocha ↔ Latte** secara live ke KDE, Kvantum, GTK3/4, Kitty (`SIGUSR1`), Code-OSS, Vesktop (`quickCss.css`), Yazi, `btop`, `git-delta`, Neovim, Fastfetch, Chromium New Tab, Dynamic Island, dan semua plasmoid kustom. |
| **Terminal & Zsh Clues** | `Kitty` + drop-down scratchpad (`Meta + \``), `Zellij` ([`dev.kdl`](configs/zellij/layouts/dev.kdl)), `Yazi`, `zsh-autocomplete`, `carapace`, `atuin`, `direnv`, `fzf`, `zoxide`, `starship`, `eza`, `bat`, `rg`, `fd`, `delta`, `xh`, `yq`, `just`, plus `clue <cmd>` untuk penjelasan perintah. |
| **Editor & IDE** | **Neovim 0.13** modular (`lazy.nvim`, Catppuccin, Treesitter, Telescope, Oil, Conform, Gitsigns, Lualine, Which-Key) di [`configs/nvim`](configs/nvim/init.lua) + **Code - OSS** ([`settings.json`](configs/code-oss/settings.json)). |
| **Chromium Tuning** | Native Wayland + NVDEC/VA-API flags ([`chromium-flags.conf`](configs/chromium/chromium-flags.conf)), managed privacy/Memory Saver policy ([`chino-chromium-policy.json`](configs/chromium/chino-chromium-policy.json)), unpacked Catppuccin themes, dan ekstensi **Chino Rabbit House Home**. |
| **DevEnv & AI Lokal** | Stack container *on-demand* (`restart: "no"`, terikat ke `127.0.0.1`) via [`devenv`](bin/devenv) (PostgreSQL 18, MySQL 8.4, SQL Server 2022, Redis 7, MongoDB 8, Adminer, **Mailpit**), `ollama-cuda`, `open-webui`, bridge AI [`chino-ai-agent.py`](bin/chino-ai-agent.py) (mendukung plugin eksternal di `~/.local/share/chino-ai/plugins/`), dan KRunner service. |
| **Security & Daily** | `firewalld` + `plasma-firewall`, `earlyoom`, `timeshift` + `restic`, `gitleaks`, `dive`, `caddy`, `mkcert`, `tailscale`, `cloudflared`, `gpu-screen-recorder` (NVENC), `satty`, `obsidian`, `libreoffice-fresh`, `amberol`, `vesktop`, dan `LocalSend`. |

---

## 🪄 Widget Kustom KDE Plasma 6 (`plasmoids/`)

- **`local.chino.devdock`** — Kontrol 1-klik container `devenv`, unload VRAM Ollama, switcher `power-profiles-daemon`, slider brightness monitor eksternal (`ddcutil`), serta toggle tema & tiling (`Karousel` / `Krohnkite`).
- **`local.chino.pomodoro`** — *Rabbit House Timer* dengan Auto DND, Auto Musik (`playerctl`), dan pencatat durasi sesi fokus.
- **`local.chino.ai`** — Asisten AI desktop dengan tema dinamis, screenshot area (`spectacle`), dan memori persisten.
- **`local.chino.mascot`** — Maskot interaktif Kafuu Chino & Tippy transparan di desktop (8 kostum cutout, animasi mengambang, Tippy berkedip, dan balon dialog).
- **`local.chino.photocard`** — Kartu Polaroid Chino dengan mode *Follow Now Playing* (`♪`) dan toggle Fit/Crop (`⤢/⊞`).
- **`local.chino.glasscalendar`** & **`local.chino.glassnote`** — Kalender dan catatan kaca transparan di desktop.
- **`local.chino.discord-rpc`** ([`chino-discord-rpc.py`](bin/chino-discord-rpc.py) / [`chino-rpc`](bin/chino-rpc)) — Rich Presence kustom untuk Vesktop (Pomodoro, MPRIS `playerctl`, dan konteks IDE/DevEnv) dengan ikon tematik ([`assets/rpc-icons`](assets/rpc-icons)), kontrol toggle langsung di **DevDock**, preset privasi (`full`, `balanced`, `privacy`, `minimal`), serta dukungan *custom* Discord Application ID.

---

## ⌨️ Shortcut Utama

| Shortcut | Aksi |
| :--- | :--- |
| `Meta + Shift + T` | Toggle tema Catppuccin Mocha ↔ Latte (`chino-theme toggle`) |
| `Meta + \`` | Toggle Kitty drop-down scratchpad (`toggle-scratchpad.sh`) |
| `Alt + Space` / `Meta + P` | KRunner (`ai: <tanya>`, `balas: <arahan>`, `ringkas`, `mocha`, `latte`, `tiling`, `devenv`, `vesktop`) |

---

## 📦 Struktur Direktori

<details>
<summary>Klik untuk melihat isi lengkap repository</summary>

```text
KDE-Chino/
├── install-system.sh              # Paket dasar Arch, AUR (yay), Docker, Ollama CUDA, Aider
├── install-extras.sh              # paccache.timer, yazi, vesktop-bin, tema SDDM
├── install-enhancements.sh        # kdeconnect, earlyoom, zellij, kdotool, Better Blur DX, vicinae
├── install-devtools-and-daily.sh  # delta, atuin, direnv, just, xh, caddy, firewalld, timeshift, obsidian, dll.
├── install-chino-sddm.sh          # Installer tema SDDM kustom chino-rabbit-house
├── apply-kde-rice.sh              # Tema KDE, Klassy, Kvantum, Tela icons, font, video wallpaper
├── apply-v2-desktop.py            # Deploy ~/.local/bin, ~/.config, Chromium theme/newtab, Zsh clues, panel
├── apply-all-upgrades.sh          # Entrypoint cepat untuk upgrade v2
├── sync-workstation-backup.sh     # Sinkronkan ulang konfigurasi live ke repo (aman tanpa secret)
├── bin/                           # Script CLI, AI bridge, KRunner, devenv, chino-theme, Zsh clues
├── configs/                       # Kitty, Zsh, Starship, Neovim, Chromium, Delta, Atuin, Kvantum, Panel Colorizer
├── plasmoids/                     # 7 custom KDE Plasma 6 plasmoids (local.chino.*)
├── stacks/                        # docker-compose.yml untuk dev-env & open-webui (tanpa .env)
├── packages/                      # Daftar paket resmi, AUR, Flatpak, dan ekstensi Code-OSS
├── sddm/chino-rabbit-house/       # Tema login screen SDDM QML kustom
├── assets/                        # Wallpapers, Kafuu Chino sprites, dan Shimeji
└── docs/previews/                 # Gambar preview untuk README
```

</details>

---

## 🛠️ Panduan Instalasi / Restore

### 1. Clone Repository
```bash
git clone git@github.com:GorudenTaiga/KDE-Chino.git ~/Projects/KDE-Chino
cd ~/Projects/KDE-Chino
```

### 2. Instalasi Bertahap (Fresh Arch Linux + KDE Plasma 6)
```bash
# 1. Paket sistem dasar, AUR, layanan sistem, Ollama, & ricing awal
bash install-system.sh

# 2. Paket tambahan (yazi, vesktop, paccache.timer) & tema login SDDM Rabbit House
bash install-extras.sh
bash install-chino-sddm.sh

# 3. Enhancements (zellij, kdeconnect, earlyoom, Better Blur DX, vicinae)
bash apply-all-upgrades.sh --preserve-kwin

# 4. Developer CLI, keamanan (firewalld, timeshift, restic), Chromium policy, & aplikasi harian
bash install-devtools-and-daily.sh
```

### 3. Mengaktifkan Tema & Home di Chromium
1. Buka `chrome://extensions` di Chromium dan aktifkan **Developer mode**.
2. Klik **Load unpacked** lalu muat:
   - Tema browser: `~/.local/share/chino-chromium-themes/chino-mocha` *(atau `chino-latte`)*
   - Tampilan Home & Searchbar: `~/.local/share/chino-chromium-newtab`
3. Restart Chromium agar `--ozone-platform-hint=auto`, akselerasi GPU/NVDEC, dan managed policy aktif penuh.

### 4. Menjalankan DevEnv & Backup Konfigurasi
```bash
# Menyalakan service database tertentu saja (hemat RAM)
devenv up postgres redis mailpit

# Sinkronkan ulang perubahan konfigurasi lokal ke repo sebelum push
bash ~/Projects/KDE-Chino/sync-workstation-backup.sh
```

---

## 💡 Catatan Terminal & Fastfetch
- Jalankan `ff` di Kitty untuk **Text-Mosaic PNG** default, atau coba `ff-pure`, `ff-cutout`, `ff-text`, dan ubah default permanen lewat `ff-style [mosaic|pure|cutout]`.
- Ketik `clue <nama_perintah>` (contoh: `clue devenv`, `clue rg`, `clue xh`) untuk melihat penjelasan cepat suatu perintah, dan `clues-refresh` setelah menginstall paket baru.
