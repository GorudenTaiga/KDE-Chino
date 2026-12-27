#!/usr/bin/env bash
# Pemasang final Fase 6 KDE-Chino (paket pacman/AUR, `chino system`, Caddy TLS, & sinkronisasi Google Drive).
# Hanya langkah yang butuh sudo atau persetujuan OAuth browser Google.
set -euo pipefail

if [ "$(id -u)" -eq 0 ]; then
    echo "Jangan jalankan dengan sudo! Jalankan sebagai user biasa:" >&2
    echo "  $0" >&2
    echo "(Skrip akan otomatis meminta sudo hanya di langkah pacman & chino system.)" >&2
    exit 1
fi

REPO="$(cd "$(dirname "$0")/.." && pwd)"

echo "=== 1/6 Bersihkan paket *-debug dan tiling tak terpakai ==="
REMOVE=(
    bruno-bin-debug kdotool-debug klassy-debug
    plasma6-applets-panel-colorizer-debug
    plasma6-wallpapers-smart-video-wallpaper-reborn-debug
    yay-bin-debug kwin-scripts-karousel-git kwin-scripts-krohnkite
)
PRESENT=()
for pkg in "${REMOVE[@]}"; do
    pacman -Qq "$pkg" >/dev/null 2>&1 && PRESENT+=("$pkg")
done
if [ "${#PRESENT[@]}" -gt 0 ]; then
    sudo pacman -Rns --noconfirm "${PRESENT[@]}"
else
    echo "Semua paket debug/tiling sudah bersih."
fi

echo "=== 2/6 Pasang konfigurasi sistem (makepkg !debug, Docker log, Ollama VRAM, Caddy, NVIDIA, gamemode) ==="
"$REPO/chino" system --yes

echo "=== 3/6 Pasang paket Fase 6 (official extra + AUR) ==="
sudo pacman -Syu --needed --noconfirm \
    television atac mise rclone rainfrog ouch age sops scrcpy \
    easyeffects lsp-plugins-lv2 noise-suppression-for-voice ananicy-cpp gamemode
if command -v yay >/dev/null 2>&1; then
    yay -S --needed --noconfirm scooter-bin espanso-wayland cachyos-ananicy-rules-git
fi
sudo systemctl enable --now ananicy-cpp caddy || true
sudo caddy trust || true

echo "=== 4/6 Terapkan dotfiles, layout KDE (Klassy + Kvantum + Better Blur DX + Vicinae + 4 Desktop) & service ==="
"$REPO/chino" apply --yes
systemctl --user daemon-reload
for svc in chino-ai-agent.service chino-krunner.service chino-discord-rpc.service dynamic-island-collector.service \
           chino-heat-guard.service chino-ram-guard.service chino-versi.service chino-watch.service vicinae.service; do
    systemctl --user enable --now "$svc" 2>/dev/null || true
    systemctl --user restart "$svc" 2>/dev/null || true
done
systemctl --user enable --now chino-backup.timer chino-backup-cloud.timer chino-ruang.timer 2>/dev/null || true
command -v espanso >/dev/null 2>&1 && { espanso service register 2>/dev/null || true; espanso start 2>/dev/null || true; }

echo "=== 5/6 Terapkan Tema Mocha Sapphire, Latar Kafuu Chino (`chino-bg`), & Plugin Neovim 0.13 ==="
"$HOME/.local/bin/chino-theme" mocha || true
"$HOME/.local/bin/chino-bg" apply || true
nvim --headless "+Lazy! sync" +qa 2>/dev/null || true

echo "=== 6/6 Sinkronisasi Backup Terenkripsi Google Drive (OAuth 1x di browser) ==="
if command -v rclone >/dev/null 2>&1; then
    "$HOME/.local/bin/chino-backup" cloud-setup
    "$HOME/.local/bin/chino-backup" cloud || echo "Catatan: kamu bisa jalankan ulang 'chino-backup cloud' kapan saja."
fi

echo ""
echo "=== Verifikasi Akhir: chino doctor ==="
"$REPO/chino" doctor || true
echo ""
echo "Selesai! Login ulang / reboot sekali agar Klassy, Kvantum, NVIDIA S0ix, dan shortcut baru berlaku penuh."
