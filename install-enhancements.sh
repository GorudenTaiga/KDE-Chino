#!/usr/bin/env bash
# ==============================================================================
# Arch Linux KDE Plasma 6 Workstation Enhancements Installer
# - Official: kdeconnect, earlyoom, zellij, tesseract (+ eng/ind), vulkan-headers
# - AUR: kdotool, kwin-effects-better-blur-dx, vicinae-bin, plasma6-applets-wallpaper-effects, catppuccin-gtk-theme-mocha
# - Services: earlyoom (auto-light-theme dinonaktifkan secara default)
# ==============================================================================
set -euo pipefail

blue()  { printf "\n\033[1;38;2;116;199;236m==> %s\033[0m\n" "$1"; }
green() { printf "\033[1;38;2;166;227;161m[OK] %s\033[0m\n" "$1"; }
warn()  { printf "\033[1;38;2;249;226;175m[WARN] %s\033[0m\n" "$1"; }

if [ "${EUID}" -eq 0 ]; then
    echo "Jangan jalankan sebagai root! Jalankan sebagai user biasa."
    exit 1
fi

blue "1/4 Install paket resmi Arch (kdeconnect, earlyoom, zellij, tesseract, vulkan-headers)"
sudo pacman -S --needed --noconfirm \
    kdeconnect earlyoom zellij tesseract tesseract-data-eng vulkan-headers || warn "Sebagian paket resmi gagal."
sudo pacman -S --needed --noconfirm tesseract-data-ind 2>/dev/null || true

if command -v yay >/dev/null 2>&1; then
    blue "2/4 Install paket AUR (kdotool, kwin-effects-better-blur-dx, vicinae-bin, plasma6-applets-wallpaper-effects, catppuccin-gtk-theme-mocha)"
    for pkg in kdotool kwin-effects-better-blur-dx vicinae-bin plasma6-applets-wallpaper-effects catppuccin-gtk-theme-mocha; do
        if yay -Q "$pkg" >/dev/null 2>&1; then
            green "$pkg sudah terinstall"
        else
            yay -S --needed --noconfirm "$pkg" || warn "Opsional AUR '$pkg' gagal/dilewati — cek manual: yay -S $pkg"
        fi
    done
else
    warn "yay tidak ditemukan, lewati instalasi AUR."
fi

blue "3/4 Aktifkan proteksi OOM (earlyoom)"
sudo systemctl enable --now earlyoom
green "earlyoom aktif"

blue "4/4 Nonaktifkan auto-light-theme timer"
systemctl --user daemon-reload || true
systemctl --user disable --now chino-theme-auto.timer 2>/dev/null || true
green "Pengaturan timer user selesai"

echo ""
green "Enhancement paket & service selesai!"
