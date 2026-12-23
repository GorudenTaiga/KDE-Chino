#!/usr/bin/env bash
# ==============================================================================
# Sync seluruh konfigurasi workstation Arch Linux (dotfiles, configs, plasmoid,
# Docker stacks, daftar paket, & aset visual) ke repo ~/Projects/arch-setup.
# Secrets (.env, providers.env, token, cache, history) dikecualikan secara ketat.
# ==============================================================================
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> 1/6 Menyalin shell, git, terminal, prompt, & editor configs..."
mkdir -p "$REPO_DIR/configs/shell" \
         "$REPO_DIR/configs/git" \
         "$REPO_DIR/configs/kitty" \
         "$REPO_DIR/configs/starship" \
         "$REPO_DIR/configs/code-oss" \
         "$REPO_DIR/configs/fastfetch" \
         "$REPO_DIR/configs/btop" \
         "$REPO_DIR/configs/Kvantum" \
         "$REPO_DIR/configs/panel-colorizer/presets"

cp "$HOME/.zshrc" "$REPO_DIR/configs/shell/.zshrc"
cp "$HOME/.gitconfig" "$REPO_DIR/configs/git/.gitconfig"
[ -f "$HOME/.config/kitty/kitty.conf" ] && cp "$HOME/.config/kitty/kitty.conf" "$REPO_DIR/configs/kitty/kitty.conf"
[ -f "$HOME/.config/starship.toml" ] && cp "$HOME/.config/starship.toml" "$REPO_DIR/configs/starship/starship.toml"
[ -f "$HOME/.config/Code - OSS/User/settings.json" ] && cp "$HOME/.config/Code - OSS/User/settings.json" "$REPO_DIR/configs/code-oss/settings.json"
[ -f "$HOME/.config/fastfetch/config.jsonc" ] && cp "$HOME/.config/fastfetch/config.jsonc" "$REPO_DIR/configs/fastfetch/config.jsonc"
[ -f "$HOME/.config/btop/btop.conf" ] && cp "$HOME/.config/btop/btop.conf" "$REPO_DIR/configs/btop/btop.conf"

if [ -d "$HOME/.config/Kvantum" ]; then
    cp -a "$HOME/.config/Kvantum/." "$REPO_DIR/configs/Kvantum/"
fi
if [ -d "$HOME/.config/panel-colorizer/presets" ]; then
    cp -a "$HOME/.config/panel-colorizer/presets/." "$REPO_DIR/configs/panel-colorizer/presets/"
fi

echo "==> 2/6 Menyalin custom KDE Plasma 6 plasmoids (local.chino.*, kecuali plugin dailyscrum terpisah)..."
mkdir -p "$REPO_DIR/plasmoids"
for p in "$HOME/.local/share/plasma/plasmoids"/local.chino.*; do
    [ -d "$p" ] || continue
    name="$(basename "$p")"
    if [ "$name" = "local.chino.dailyscrum" ]; then
        continue
    fi
    if [ "$name" = "local.chino.pomodoro" ] && grep -q "scrum-sync.py" "$p/contents/ui/main.qml" 2>/dev/null; then
        continue
    fi
    if [ "$name" = "local.chino.ai" ] && grep -q "Daily Scrum" "$p/contents/ui/main.qml" 2>/dev/null; then
        continue
    fi
    rm -rf "$REPO_DIR/plasmoids/$name"
    cp -a "$p" "$REPO_DIR/plasmoids/$name"
done
find "$REPO_DIR/plasmoids" -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true
find "$REPO_DIR/plasmoids" -type f -name '*.pyc' -delete 2>/dev/null || true

echo "==> 3/6 Menyalin Docker Compose stacks (tanpa file .env)..."
mkdir -p "$REPO_DIR/stacks/dev-env" "$REPO_DIR/stacks/open-webui"
if [ -d "$HOME/Projects/dev-env" ]; then
    for f in docker-compose.yml .env.example README.md; do
        [ -f "$HOME/Projects/dev-env/$f" ] && cp "$HOME/Projects/dev-env/$f" "$REPO_DIR/stacks/dev-env/$f"
    done
fi
if [ -f "$HOME/Projects/open-webui/docker-compose.yml" ]; then
    cp "$HOME/Projects/open-webui/docker-compose.yml" "$REPO_DIR/stacks/open-webui/docker-compose.yml"
fi

echo "==> 4/6 Menyalin aset visual (Wallpapers, Chino-Sprites, Chino-Shimeji)..."
mkdir -p "$REPO_DIR/assets/wallpapers" "$REPO_DIR/assets/chino-sprites" "$REPO_DIR/assets/chino-shimeji"
[ -d "$HOME/Pictures/Wallpapers" ] && cp -a "$HOME/Pictures/Wallpapers/." "$REPO_DIR/assets/wallpapers/"
[ -d "$HOME/Pictures/Chino-Sprites" ] && cp -a "$HOME/Pictures/Chino-Sprites/." "$REPO_DIR/assets/chino-sprites/"
[ -d "$HOME/Pictures/Chino-Shimeji" ] && cp -a "$HOME/Pictures/Chino-Shimeji/." "$REPO_DIR/assets/chino-shimeji/"

echo "==> 5/6 Mengekspor daftar paket resmi, AUR, Flatpak, & Code-OSS extensions..."
mkdir -p "$REPO_DIR/packages"
pacman -Qen | awk '{print $1}' | sort > "$REPO_DIR/packages/pacman-official.txt"
pacman -Qem | awk '{print $1}' | sort > "$REPO_DIR/packages/pacman-aur.txt"
flatpak list --app --columns=application 2>/dev/null | sort > "$REPO_DIR/packages/flatpak-apps.txt" || true
ls -1 "$HOME/.vscode-oss/extensions" 2>/dev/null | grep -v 'extensions.json' | sort > "$REPO_DIR/packages/code-oss-extensions.txt" || true

echo "==> 6/6 Selesai! Ringkasan ukuran repo (di luar repos/ & .git/):"
du -sh --exclude=repos --exclude=.git "$REPO_DIR"
