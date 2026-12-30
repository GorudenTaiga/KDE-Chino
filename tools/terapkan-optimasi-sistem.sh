#!/usr/bin/env bash
# Terapkan langkah optimasi level-sistem (sudo) Fase 1, 4, dan 5 KDE-Chino secara aman & idempoten.
# Catatan: TIDAK meng-uninstall aplikasi berat (menunggu konfirmasi user terpisah).
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

say "Meminta akses sudo (sekali untuk seluruh langkah)..."
sudo -v

say "[Fase 1] Pasang aturan polkit on-demand (Kiri & Caddy) & konfigurasi paccache (-k2)"
sudo install -Dm644 "$REPO/system/usr/local/share/polkit-1/rules.d/49-chino-ondemand.rules" \
    /usr/local/share/polkit-1/rules.d/49-chino-ondemand.rules
sudo systemctl try-restart polkit
sudo install -Dm644 "$REPO/system/etc/conf.d/pacman-contrib" /etc/conf.d/pacman-contrib

say "[Fase 1] Nonaktifkan service boot eager (Kiri & Caddy kini on-demand; Docker, NM-wait-online, CUPS mati saat boot)"
for u in NetworkManager-wait-online.service docker.service docker.socket containerd.service \
         kiri.service caddy.service cups.service cups.socket cups.path; do
    if systemctl list-unit-files "$u" --no-legend 2>/dev/null | grep -q .; then
        sudo systemctl disable --now "$u" 2>/dev/null || true
    fi
done

say "[Fase 1] Mask 3 unit TPM2 NvPCR yang selalu gagal pada initramfs busybox (/dev/tpmrm0 tetap utuh)"
sudo systemctl mask systemd-tpm2-setup-early.service systemd-pcrproduct.service systemd-pcrlogin@.service
sudo systemctl reset-failed

say "[Fase 1] Tandai rust sebagai explicit & hapus 6 paket orphan sisa build"
if pacman -Qq rust >/dev/null 2>&1; then
    sudo pacman -D --asexplicit rust
fi
ORPHANS=()
for pkg in cjson extra-cmake-modules frameworkintegration5 kcmutils5 typescript xdotool; do
    if pacman -Qdtq 2>/dev/null | grep -qx "$pkg"; then
        ORPHANS+=("$pkg")
    fi
done
if [ "${#ORPHANS[@]}" -gt 0 ]; then
    sudo pacman -Rns --noconfirm "${ORPHANS[@]}"
else
    echo "Tidak ada orphan target tersisa."
fi

say "[Fase 1] Pangkas cache pacman ke 2 versi terakhir + bersihkan paket yang sudah dihapus"
sudo paccache -rk2 || true
sudo paccache -ruk0 || true

say "[Fase 4] Terapkan tuning sysctl NVMe DRAM-less & makepkg MAKEFLAGS=-j12"
sudo install -Dm644 "$REPO/system/etc/sysctl.d/99-zram-tuning.conf" /etc/sysctl.d/99-zram-tuning.conf
sudo sysctl --system >/dev/null
sudo install -Dm644 "$REPO/system/etc/makepkg.conf.d/chino.conf" /etc/makepkg.conf.d/chino.conf

say "[Fase 4] Optimasi mount ext4 / di /etc/fstab (rw,noatime,commit=60) + remount live"
if [ ! -f /etc/fstab.bak-chino ]; then
    sudo cp -a /etc/fstab /etc/fstab.bak-chino
fi
sudo python3 - <<'PY'
from pathlib import Path
p = Path("/etc/fstab")
lines = p.read_text().splitlines(keepends=True)
changed = False
out = []
for line in lines:
    stripped = line.strip()
    if stripped and not stripped.startswith("#"):
        parts = stripped.split()
        if len(parts) >= 4 and parts[1] == "/" and parts[2] == "ext4" and "noatime" not in parts[3]:
            opts = parts[3].replace("relatime", "noatime")
            if "noatime" not in opts:
                opts += ",noatime"
            if "commit=" not in opts:
                opts += ",commit=60"
            line = line.replace(parts[3], opts, 1)
            changed = True
    out.append(line)
if changed:
    p.write_text("".join(out))
    print("Updated /etc/fstab root ext4 -> noatime,commit=60 (backup: /etc/fstab.bak-chino)")
else:
    print("/etc/fstab root ext4 sudah memakai noatime.")
PY
sudo mount -o remount,noatime,commit=60 /

say "[Fase 5] Migrasi LocalSend dari Flatpak ke native AUR (localsend-bin)"
if command -v yay >/dev/null 2>&1; then
    yay -S --needed --noconfirm localsend-bin
    if flatpak info org.localsend.localsend_app >/dev/null 2>&1; then
        flatpak uninstall -y org.localsend.localsend_app
        flatpak uninstall --unused -y
    fi
fi

say "Ringkasan Verifikasi Pasca-Optimasi Sistem"
echo "--- Failed units ---"
systemctl --failed --no-pager || true
echo "--- Service on-demand (seharusnya inactive) ---"
for u in kiri caddy docker containerd; do
    printf "  %-14s: active=%-10s enabled=%s\n" "$u" \
        "$(systemctl is-active "$u" 2>/dev/null || true)" \
        "$(systemctl is-enabled "$u" 2>/dev/null || true)"
done
echo "--- Sysctl dirty bytes & mount / ---"
sysctl vm.dirty_background_bytes vm.dirty_bytes
findmnt -no TARGET,FSTYPE,OPTIONS /
echo "--- Disk / & Pacman cache ---"
df -h /
du -sh /var/cache/pacman/pkg
echo "SELESAI! (Untuk merasakan efek penuh boot & SDDM/portal, lakukan reboot setelah selesai.)"
