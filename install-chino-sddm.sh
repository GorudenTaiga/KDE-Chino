#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$DIR/sddm/chino-rabbit-house"
DST="/usr/share/sddm/themes/chino-rabbit-house"

if [ ! -f "$SRC/Main.qml" ]; then
    echo "ERROR: Theme source tidak ditemukan di $SRC" >&2
    exit 1
fi

echo "==> Menyalin tema SDDM chino-rabbit-house ke $DST ..."
sudo rm -rf "$DST"
sudo mkdir -p "$DST"
sudo cp -r "$SRC"/. "$DST"/
sudo find "$DST" -type d -exec chmod 755 {} +
sudo find "$DST" -type f -exec chmod 644 {} +

echo "==> Mengatur SDDM untuk memakai tema chino-rabbit-house ..."
sudo mkdir -p /etc/sddm.conf.d
cat <<'EOF' | sudo tee /etc/sddm.conf.d/10-theme.conf >/dev/null
[Theme]
Current=chino-rabbit-house
Font=Nunito
EOF

echo "==> Verifikasi file konfigurasi:"
cat /etc/sddm.conf.d/10-theme.conf
echo ""
echo "Selesai! Tema login screen Kafuu Chino Rabbit House sudah aktif."
echo "Preview tanpa logout: sddm-greeter-qt6 --test-mode --theme $DST"
echo "Aktif penuh saat logout/reboot berikutnya."
