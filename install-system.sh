#!/usr/bin/env bash
# ==============================================================================
# Arch Linux KDE Plasma 6 Setup Script
# Dev Stack + Hardware/Drivers + Kawaii Rice (Kafuu Chino) + BYOK AI Agents
# ==============================================================================
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

blue()  { printf "\n\033[1;38;2;116;199;236m==> %s\033[0m\n" "$1"; }
warn()  { printf "\033[1;38;2;249;226;175m[WARN] %s\033[0m\n" "$1"; }
green() { printf "\033[1;38;2;166;227;161m[OK] %s\033[0m\n" "$1"; }

if [ "${EUID}" -eq 0 ]; then
    echo "Jangan jalankan skrip ini sebagai root! Jalankan sebagai user biasa (sudo akan diminta saat perlu)."
    exit 1
fi

blue "1/9 Sinkronisasi & upgrade penuh sistem (sudo pacman -Syu)"
sudo pacman -Syu --needed --noconfirm

blue "2/9 Menginstall paket resmi Arch (driver, utilitas, dev stack, shell, font, ricing, Ollama CUDA)"
sudo pacman -S --needed --noconfirm \
    power-profiles-daemon thermald nvtop usbutils alsa-utils brightnessctl \
    gst-plugins-good gst-plugins-bad gst-libav \
    ark 7zip unrar okular gwenview mpv jq wl-clipboard \
    pnpm bun fnm uv dbeaver neovim lazygit lazydocker \
    zsh zsh-autosuggestions zsh-syntax-highlighting starship kitty \
    eza bat fzf zoxide fd btop fastfetch \
    ttf-jetbrains-mono-nerd ttf-nunito noto-fonts-cjk \
    kvantum kvantum-qt5 tela-circle-icon-theme-blue \
    ollama-cuda

blue "3/9 Membangun & menginstall AUR helper (yay-bin)"
if ! command -v yay >/dev/null 2>&1; then
    TMP_YAY="$(mktemp -d)"
    trap 'rm -rf "$TMP_YAY"' EXIT
    git clone --depth=1 https://aur.archlinux.org/yay-bin.git "$TMP_YAY/yay-bin"
    (cd "$TMP_YAY/yay-bin" && makepkg -si --noconfirm)
    rm -rf "$TMP_YAY"
    trap - EXIT
else
    green "yay sudah terinstall: $(yay --version | head -n 1)"
fi

blue "4/9 Menginstall paket AUR (Klassy, Panel Colorizer, Krohnkite, Smart Video Wallpaper Reborn, Bruno)"
for pkg in klassy plasma6-applets-panel-colorizer kwin-scripts-krohnkite plasma6-wallpapers-smart-video-wallpaper-reborn bruno-bin; do
    if yay -Q "$pkg" >/dev/null 2>&1; then
        green "$pkg sudah terinstall"
    else
        yay -S --needed --noconfirm "$pkg" || warn "Gagal install $pkg — kamu bisa coba ulang nanti: yay -S $pkg"
    fi
done

blue "5/9 Mengaktifkan layanan sistem (power-profiles-daemon, thermald, NVIDIA suspend, Docker, Ollama)"
sudo systemctl enable --now power-profiles-daemon thermald docker ollama
sudo systemctl enable nvidia-suspend nvidia-hibernate nvidia-resume
sudo usermod -aG docker "$USER"

blue "6/9 Menunggu Ollama siap & mengunduh model lokal qwen2.5-coder:7b (~4.7 GB)"
for i in $(seq 1 30); do
    if curl -sf http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
        break
    fi
    sleep 1
done
ollama pull qwen2.5-coder:7b || warn "Gagal pull model qwen2.5-coder:7b — jalankan manual nanti: ollama pull qwen2.5-coder:7b"

blue "7/9 Menjalankan Open WebUI (Docker Compose di http://localhost:3000)"
if [ -f "$HOME/Projects/open-webui/docker-compose.yml" ]; then
    sudo docker compose -f "$HOME/Projects/open-webui/docker-compose.yml" up -d || warn "Gagal start Open WebUI."
else
    warn "File ~/Projects/open-webui/docker-compose.yml tidak ditemukan!"
fi

blue "8/9 Menginstall Aider (via uv dengan Python 3.12 terisolasi) & ubah default shell ke Zsh"
if command -v uv >/dev/null 2>&1; then
    uv tool install --python 3.12 aider-chat || warn "Gagal install aider-chat via uv."
fi
if [ "${SHELL:-}" != "/usr/bin/zsh" ] && [ -x /usr/bin/zsh ]; then
    chsh -s /usr/bin/zsh || warn "Gagal menjalankan chsh — jalankan manual: chsh -s /usr/bin/zsh"
fi

blue "9/9 Menerapkan Ricing KDE Plasma 6 (Catppuccin Mocha Sapphire + Wallpaper Animasi Kafuu Chino + Layout)"
chmod +x "$DIR/apply-kde-rice.sh"
bash "$DIR/apply-kde-rice.sh" --layout

blue "Ringkasan Verifikasi Cepat"
for cmd in yay pnpm bun fnm uv nvim lazygit lazydocker zsh starship kitty eza bat fzf zoxide fd btop fastfetch ollama aider goose opencode; do
    if command -v "$cmd" >/dev/null 2>&1; then
        green "$cmd -> $(command -v "$cmd")"
    elif [ -x "$HOME/.local/bin/$cmd" ]; then
        green "$cmd -> $HOME/.local/bin/$cmd"
    else
        warn "$cmd tidak ditemukan di PATH"
    fi
done
echo "--- GPU & Ollama ---"
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv,noheader || true
curl -sf http://127.0.0.1:11434/api/tags | jq -r '.models[].name' 2>/dev/null || true
echo "--- Docker Containers ---"
sudo docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}" || true
echo "--- Disk ---"
df -h /
echo ""
green "Setup selesai! Silakan LOG OUT dan LOG IN kembali agar Zsh, grup docker, Klassy, Kvantum, Krohnkite, dan panel aktif penuh."
echo "Panduan lengkap: ~/.config/KDE-Rice-Guide.md"
