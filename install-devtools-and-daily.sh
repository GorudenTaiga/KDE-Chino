#!/usr/bin/env bash
# ==============================================================================
# Arch Linux KDE Plasma 6 — Dev Tools, Security/Backup, Chromium & Daily Setup
# - Hapus discord (tetap pakai vesktop-bin)
# - Install dev CLI (delta, atuin, direnv, just, xh, yq, caddy, mkcert, dive, gitleaks, tailscale, cloudflared, hyperfine)
# - Install keamanan, backup & daily apps (firewalld, plasma-firewall, timeshift, restic, dust, filelight,
#   obsidian, libreoffice-fresh, satty, kcolorchooser, gpu-screen-recorder, amberol, LocalSend)
# - Pasang Chromium managed optimization/privacy policy & deploy user configs
# ==============================================================================
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

blue()  { printf "\n\033[1;38;2;116;199;236m==> %s\033[0m\n" "$1"; }
green() { printf "\033[1;38;2;166;227;161m[OK] %s\033[0m\n" "$1"; }
warn()  { printf "\033[1;38;2;249;226;175m[WARN] %s\033[0m\n" "$1"; }

if [ "${EUID}" -eq 0 ]; then
    echo "Jangan jalankan skrip ini sebagai root! Jalankan sebagai user biasa (sudo akan diminta saat perlu)."
    exit 1
fi

blue "1/6 Hapus paket discord resmi (tetap gunakan vesktop-bin)"
if pacman -Q discord >/dev/null 2>&1; then
    sudo pacman -Rns --noconfirm discord && green "Paket discord dihapus"
else
    green "Paket discord sudah tidak terpasang"
fi
rm -f "$HOME/.local/share/applications/discord.desktop"

blue "2/6 Sinkronisasi & install paket Developer & Daily Tools (Arch official repos)"
sudo pacman -Syu --needed --noconfirm \
    git-delta atuin direnv just xh yq \
    caddy mkcert nss dive gitleaks hyperfine \
    tailscale cloudflared \
    firewalld plasma-firewall timeshift restic dust filelight \
    obsidian libreoffice-fresh satty kcolorchooser \
    gpu-screen-recorder gpu-screen-recorder-ui amberol

blue "3/6 Install LocalSend via Flathub (kirim file lintas perangkat di LAN)"
if command -v flatpak >/dev/null 2>&1; then
    flatpak install -y --noninteractive flathub org.localsend.localsend_app || warn "Gagal install LocalSend dari Flathub — cek koneksi lalu coba ulang."
else
    warn "flatpak tidak ditemukan, lewati LocalSend."
fi

blue "4/6 Aktifkan Firewall (firewalld) & pasang Chromium optimization policy"
sudo systemctl enable --now firewalld
if firewall-cmd --state >/dev/null 2>&1; then
    # Izinkan KDE Connect & LocalSend di zone aktif jika memakai firewalld
    sudo firewall-cmd --permanent --add-service=kdeconnect >/dev/null 2>&1 || true
    sudo firewall-cmd --permanent --add-port=53317/tcp --add-port=53317/udp >/dev/null 2>&1 || true
    sudo firewall-cmd --reload >/dev/null 2>&1 || true
    green "firewalld aktif (port KDE Connect & LocalSend diizinkan)"
fi

POLICY_SRC="$DIR/configs/chromium/chino-chromium-policy.json"
POLICY_DST="/etc/chromium/policies/managed/chino-chromium.json"
if [ -f "$POLICY_SRC" ]; then
    sudo mkdir -p /etc/chromium/policies/managed
    sudo cp "$POLICY_SRC" "$POLICY_DST"
    sudo chmod 644 "$POLICY_DST"
    green "Chromium managed policy terpasang di $POLICY_DST"
fi

blue "5/6 Deploy konfigurasi user (~/.config, Chromium flags/themes, Delta, Atuin, Direnv, Satty, Neovim)"
python3 "$DIR/apply-v2-desktop.py" --preserve-kwin

blue "6/6 Sinkronisasi plugin Neovim (lazy.nvim) & Atuin history import"
if command -v nvim >/dev/null 2>&1; then
    nvim --headless "+Lazy! sync" +qa || warn "Sinkronisasi plugin Neovim bisa dijalankan ulang saat membuka nvim."
fi
if command -v atuin >/dev/null 2>&1 && [ ! -f "$HOME/.local/share/atuin/history.db" ]; then
    atuin import auto >/dev/null 2>&1 || true
fi
if [ -x "$HOME/.local/bin/build-zsh-cmd-clues.py" ]; then
    python3 "$HOME/.local/bin/build-zsh-cmd-clues.py" || true
fi

echo ""
green "Semua tools, optimasi Chromium, dan konfigurasi telah terpasang!"
echo "Tips:"
echo "  - Untuk mengaktifkan tema + tampilan Home Kafuu Chino di Chromium:"
echo "    Buka chrome://extensions -> aktifkan Developer mode -> klik Reload pada tema"
echo "    lalu Load unpacked -> ~/.local/share/chino-chromium-newtab"
echo "    (untuk tema browser: ~/.local/share/chino-chromium-themes/chino-mocha atau chino-latte)"
echo "  - Untuk memanggil Mailpit di DevEnv: devenv up mailpit (Web UI: http://127.0.0.1:8025)"
echo "  - Untuk membuat sertifikat HTTPS lokal: mkcert -install"
