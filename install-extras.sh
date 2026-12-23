#!/usr/bin/env bash
# ==============================================================================
# Extras Setup Script (membutuhkan sudo interaktif):
#   #12 paccache.timer (auto-clean cache pacman)
#   #10 yazi + imagemagick + chafa (file manager terminal + preview gambar)
#   #4  vesktop-bin (Discord + Vencord + Catppuccin CSS + share screen Wayland)
#   #1  SDDM Catppuccin Mocha theme + wallpaper Kafuu Chino
#   Opsional: ollama pull gemma3:4b (model vision lokal untuk "Tanya Layar Ini")
# ==============================================================================
set -euo pipefail

blue()  { printf "\n\033[1;38;2;116;199;236m==> %s\033[0m\n" "$1"; }
green() { printf "\033[1;38;2;166;227;161m[OK] %s\033[0m\n" "$1"; }
warn()  { printf "\033[1;38;2;249;226;175m[WARN] %s\033[0m\n" "$1"; }

if [ "${EUID}" -eq 0 ]; then
    echo "Jangan jalankan sebagai root! Jalankan sebagai user biasa."
    exit 1
fi

blue "1/4 Install pacman-contrib, yazi, imagemagick, chafa"
sudo pacman -S --needed --noconfirm pacman-contrib yazi imagemagick chafa

blue "2/4 Aktifkan auto-cleanup cache pacman (paccache.timer mingguan)"
sudo systemctl enable --now paccache.timer
green "paccache.timer aktif"

blue "3/4 Install Vesktop & Catppuccin SDDM Theme (AUR)"
yay -S --needed --noconfirm vesktop-bin catppuccin-sddm-theme-mocha || warn "Cek ulang paket AUR jika gagal."

blue "4/4 Konfigurasi SDDM Login Screen dengan tema Catppuccin Mocha + Kafuu Chino"
SDDM_DIR=""
for d in /usr/share/sddm/themes/catppuccin-mocha /usr/share/sddm/themes/catppuccin-sddm-theme-mocha; do
    if [ -d "$d" ]; then SDDM_DIR="$d"; break; fi
done
if [ -n "$SDDM_DIR" ]; then
    if [ -f "$HOME/Pictures/Wallpapers/chino-kafuu-mocha-16x10.png" ]; then
        sudo cp "$HOME/Pictures/Wallpapers/chino-kafuu-mocha-16x10.png" "$SDDM_DIR/backgrounds/chino-kafuu.png"
        if [ -f "$SDDM_DIR/theme.conf" ]; then
            sudo cp "$SDDM_DIR/theme.conf" "$SDDM_DIR/theme.conf.bak"
            sudo sed -i 's|^Background=.*|Background="backgrounds/chino-kafuu.png"|' "$SDDM_DIR/theme.conf"
        fi
    fi
    sudo mkdir -p /etc/sddm.conf.d
    THEME_NAME="$(basename "$SDDM_DIR")"
    printf "[Theme]\nCurrent=%s\n" "$THEME_NAME" | sudo tee /etc/sddm.conf.d/10-theme.conf >/dev/null
    green "SDDM diset ke $THEME_NAME dengan wallpaper Kafuu Chino!"
else
    warn "Folder tema SDDM Catppuccin tidak ditemukan di /usr/share/sddm/themes/."
fi

echo ""
read -r -p "Pull model vision lokal gemma3:4b (~3,3 GB) untuk fitur screenshot 'Tanya Layar Ini' offline? [y/N]: " ANS
if [[ "${ANS:-}" =~ ^[Yy]$ ]]; then
    ollama pull gemma3:4b && green "gemma3:4b siap digunakan di Chino AI Vision!"
fi

green "Selesai! Tema CSS Catppuccin Mocha Sapphire untuk Vesktop sudah tersedia di ~/.config/vesktop/themes/ — aktifkan di Vesktop Settings -> Vencord -> Themes."
