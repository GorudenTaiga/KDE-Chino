#!/usr/bin/env bash
# Single entrypoint to apply all v2 workstation upgrades (user config + optional sudo packages)
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> [1/2] Menerapkan upgrade user (~/.local/bin, ~/.config, KWin, Plasma widgets)..."
python3 "$DIR/apply-v2-desktop.py" "$@"

echo ""
read -r -p "Lanjutkan install paket sistem/AUR (kdeconnect, earlyoom, zellij, kdotool, forceblur, karousel)? [Y/n]: " ANS
if [[ ! "${ANS:-Y}" =~ ^[Nn]$ ]]; then
    bash "$DIR/install-enhancements.sh"
fi
