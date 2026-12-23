# Arch Linux KDE Plasma 6 — Kafuu Chino Workstation Setup

Konfigurasi dan skrip otomasi workstation **Arch Linux + KDE Plasma 6 (Wayland)** bertema **Catppuccin Mocha / Latte Sapphire + Kafuu Chino (Rabbit House Café)**.

## Isi Direktori

- `install-system.sh` / `install-extras.sh` / `install-enhancements.sh` / `install-devtools-and-daily.sh` — instalasi paket resmi, AUR (`kdotool`, `kwin-effects-better-blur-dx`, `vicinae-bin`, `plasma6-applets-wallpaper-effects`, `catppuccin-gtk-theme-mocha`), layanan sistem (`docker`, `ollama`, `earlyoom`, `power-profiles-daemon`, `firewalld`), Vesktop, Chromium tuning, dev CLI (`delta`, `atuin`, `direnv`, `just`, `xh`, `yq`, `caddy`, `mkcert`, `dive`, `gitleaks`, `tailscale`, `cloudflared`, `hyperfine`), backup (`timeshift`, `restic`), dan aplikasi harian (`obsidian`, `libreoffice-fresh`, `satty`, `gpu-screen-recorder`, `amberol`, `LocalSend`).
- `apply-kde-rice.sh` — tema dasar KDE (Catppuccin Mocha Sapphire, Klassy, Kvantum, Tela icons, font Nunito & JetBrainsMono, Smart Video Wallpaper).
- `apply-monitor2-and-dock.py` / `apply-chino-suite.py` / `apply-bento-dashboard.py` — tata letak dual-monitor (`DP-2` & `eDP-1`) dan widget desktop.
- `apply-v2-desktop.py` & `apply-all-upgrades.sh` — deployment upgrade v2 (script `~/.local/bin`, Zellij, systemd user timers, 4 Virtual Desktops, KWin Window Rules, KSplash, shortcuts, dan widget baru di top bar).
- `bin/` — versi terbaru dari:
  - `chino-theme`: sinkronisasi penuh **Latte ↔ Mocha** ke KDE, Kvantum, Kitty, Code-OSS, GTK3/4, `btop`, Panel Colorizer, seluruh plasmoid `local.chino.*`, dan Dynamic Island (termasuk mode `auto`).
  - `chino-ai-agent.py`: bridge AI lokal (`127.0.0.1:18789`) dengan OS tools, Vision (`fullscreen`/`active`/`region`), memory, dan dukungan plugin eksternal (`~/.local/share/chino-ai/plugins/`).
  - `chino-krunner-service.py`: KRunner runner dengan query langsung (`ai: ...` / `chino: ...`), quick command (`latte`, `mocha`, `tiling`, `devenv`), dan fallback pencarian.
  - `toggle-scratchpad.sh`: drop-down floating terminal Kitty (`Meta+\``).
- `configs/` — preset Zellij (`dev.kdl` layout), Zsh completions (`_path_commands`, `_command_names`), Chromium flags/policy/theme/NewTab, Neovim, Delta, Atuin, Direnv, Satty, Fastfetch, Kitty, Starship, Code-OSS, Kvantum, Panel Colorizer, dan `systemd --user` timers.
- `plasmoids/` — backup penuh widget kustom `local.chino.*`.
- `stacks/` — `docker-compose.yml` untuk `dev-env` (tanpa `.env`) dan `open-webui`.
- `packages/` — daftar paket resmi (`pacman-official.txt`), AUR (`pacman-aur.txt`), Flatpak, dan ekstensi Code-OSS.
- `assets/` — wallpapers, Chino sprites, dan Chino shimeji.
- `sync-workstation-backup.sh` — skrip sinkronisasi konfigurasi live ke repository ini sebelum `git push`.
- `sddm/chino-rabbit-house/` — tema SDDM kustom Rabbit House Café.

## Widget Kustom (`~/.local/share/plasma/plasmoids/`)

- **`local.chino.devdock`** — kontrol 1-klik container [`devenv`](bin/devenv), unload model Ollama dari VRAM, switcher `power-profiles-daemon`, slider brightness monitor eksternal (`ddcutil`), serta toggle theme & Krohnkite.
- **`local.chino.pomodoro`** — *Rabbit House Timer* dengan integrasi Auto DND, Auto Musik (`playerctl`), dan pencatatan durasi sesi fokus.
- **`local.chino.ai`** — asisten AI desktop dengan dukungan tema dinamis & screenshot area.
- **`local.chino.photocard`** — kartu Polaroid Chino dengan tombol opsional `♪` (*Follow Now Playing*) dan toggle `⤢/⊞` (Fit/Crop untuk sprite cutout transparan).
- **`local.chino.mascot`** — maskot interaktif Kafuu Chino & Tippy transparan di desktop (8 kostum cutout, animasi mengambang & Tippy berkedip 2-frame, balon dialog Rabbit House, dan sinkronisasi tema).
- **`com.arvin.dynamicisland`** — ditambah tema `chino` (Mocha) & `chino-latte` (Latte), serta deteksi `yay`, `uv`, `pnpm`, `bun`, `docker compose` di collector.

## Shortcut Utama

| Shortcut | Aksi |
| --- | --- |
| `Meta + Shift + T` | Toggle tema Catppuccin Latte ↔ Mocha (`chino-theme toggle`) |
| `Meta + \`` | Toggle Kitty drop-down scratchpad |
| `Alt + Space` / `Meta + P` | KRunner (ketik `ai: <tanya>`, `latte`, `mocha`, `tiling`, `devenv`) |

## Cara Apply Upgrade v2

```bash
bash ~/Projects/arch-setup/apply-all-upgrades.sh
```
