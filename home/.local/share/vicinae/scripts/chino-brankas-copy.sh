#!/usr/bin/env bash
# @raycast.schemaVersion 1
# @raycast.title Brankas Secret -> Salin ke Clipboard
# @raycast.mode silent
# @raycast.packageName KDE-Chino
set -euo pipefail

BRANKAS="$HOME/.local/bin/chino-brankas"
mapfile -t ITEMS < <(
    "$BRANKAS" list --all --json | python3 -c '
import json, sys
data = json.load(sys.stdin)
for prof, keys in data.items():
    for k in keys:
        print(f"{prof}:{k}")
'
)

if (( ${#ITEMS[@]} == 0 )); then
    notify-send -a "Chino Brankas" "Brankas masih kosong" "Tambahkan secret lewat: chino-brankas set NAMA"
    exit 0
fi

PICKED=""
if command -v vicinae >/dev/null 2>&1; then
    PICKED="$(printf '%s\n' "${ITEMS[@]}" | vicinae dmenu -p "Brankas Secret..." -n "Chino Brankas" 2>/dev/null || true)"
elif command -v kdialog >/dev/null 2>&1; then
    KARGS=()
    for item in "${ITEMS[@]}"; do KARGS+=("$item" "$item"); done
    PICKED="$(kdialog --title "Chino Brankas" --menu "Pilih secret yang ingin disalin:" "${KARGS[@]}" 2>/dev/null || true)"
fi

[[ -n "$PICKED" ]] || exit 0
PROF="${PICKED%%:*}"
KEY="${PICKED#*:}"
exec "$BRANKAS" copy "$KEY" --profil "$PROF"
