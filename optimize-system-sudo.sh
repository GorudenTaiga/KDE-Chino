#!/usr/bin/env bash
# ==============================================================================
# System-Level Resource Optimization (requires sudo)
#   1. ZRAM resize (ram / 2 ≈ 7.8 GiB) + zstd + udev settle (safe live reset)
#   2. Kernel VM sysctl tuning for ZRAM
#   3. EarlyOOM protection for Wayland/Plasma/Terminal/DB & prefer heavy renderers
#   4. Ollama auto-unload keep-alive (2m) & max loaded models (1)
#   5. Chromium policy (MemorySaverModeSavings=2)
#   6. Pacman package cache cleanup (keep latest 1 version), journald cap & EFI audit
# ==============================================================================
set -euo pipefail

blue()  { printf "\n\033[1;38;2;116;199;236m==> %s\033[0m\n" "$1"; }
green() { printf "\033[1;38;2;166;227;161m[OK] %s\033[0m\n" "$1"; }
warn()  { printf "\033[1;38;2;249;226;175m[WARN] %s\033[0m\n" "$1"; }

if [ "${EUID}" -ne 0 ]; then
    echo "Menjalankan ulang dengan sudo..."
    exec sudo -- "$0" "$@"
fi

DISABLE_UNUSED=0
for arg in "$@"; do
    case "$arg" in
        --disable-unused) DISABLE_UNUSED=1 ;;
    esac
done

blue "1/6 Konfigurasi ZRAM (/etc/systemd/zram-generator.conf -> zram-size = ram / 2)"
cat > /etc/systemd/zram-generator.conf <<'EOF'
[zram0]
zram-size = ram / 2
compression-algorithm = zstd
swap-priority = 100
EOF
modprobe zram || true
systemctl daemon-reload
MEM_AVAIL_KB=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
SWAP_USED_KB=$(awk '/^SwapTotal:/{t=$2} /^SwapFree:/{f=$2} END{print t-f}' /proc/meminfo)
if [ "$MEM_AVAIL_KB" -gt $((SWAP_USED_KB + 1048576)) ]; then
    systemctl stop dev-zram0.swap 2>/dev/null || swapoff /dev/zram0 2>/dev/null || true
    systemctl stop systemd-zram-setup@zram0.service 2>/dev/null || true
    systemctl reset-failed systemd-zram-setup@zram0.service dev-zram0.swap 2>/dev/null || true
    if [ -e /sys/block/zram0/reset ] && [ "$(cat /sys/block/zram0/disksize 2>/dev/null || echo 0)" != "0" ]; then
        echo 1 > /sys/block/zram0/reset 2>/dev/null || zramctl --reset /dev/zram0 2>/dev/null || true
    fi
    udevadm settle 2>/dev/null || true
    for _ in $(seq 1 15); do
        [ -e /sys/block/zram0/comp_algorithm ] && break
        sleep 0.2
    done
    if systemctl start systemd-zram-setup@zram0.service && systemctl start dev-zram0.swap; then
        green "ZRAM zram0 aktif:"
        zramctl
    else
        warn "Gagal start dev-zram0.swap via systemd; coba reboot agar ukuran baru aktif."
    fi
else
    warn "MemAvailable belum cukup lega untuk swapoff live; ukuran ZRAM baru aktif setelah reboot."
fi

blue "2/6 Tuning Sysctl VM untuk ZRAM (/etc/sysctl.d/99-zram-tuning.conf)"
cat > /etc/sysctl.d/99-zram-tuning.conf <<'EOF'
vm.page-cluster = 0
vm.swappiness = 100
vm.vfs_cache_pressure = 50
vm.watermark_boost_factor = 0
vm.watermark_scale_factor = 125
EOF
sysctl --system >/dev/null
green "Sysctl aktif: $(sysctl -n vm.page-cluster vm.swappiness vm.vfs_cache_pressure vm.watermark_boost_factor vm.watermark_scale_factor | tr '\n' ' ')"

blue "3/6 Lindungi Wayland/Plasma/Terminal & atur prioritas EarlyOOM (/etc/default/earlyoom)"
cat > /etc/default/earlyoom <<'EOF'
EARLYOOM_ARGS="-m 5,2 -s 10,5 -r 3600 -n --avoid '(^|/)(init|systemd|Xorg|kwin_wayland|plasmashell|kitty|agy|dockerd|containerd|postgres|sshd)$' --prefer '(^|/)(chromium|vesktop|claude|electron)$'"
EOF
systemctl restart earlyoom.service
green "earlyoom.service di-restart dengan proteksi compositor/terminal/DB"

blue "4/6 Batasi Ollama keep-alive (2m) & concurrent models (1)"
mkdir -p /etc/systemd/system/ollama.service.d
cat > /etc/systemd/system/ollama.service.d/override.conf <<'EOF'
[Service]
Environment="OLLAMA_KEEP_ALIVE=2m"
Environment="OLLAMA_MAX_LOADED_MODELS=1"
EOF
systemctl daemon-reload
if systemctl is-active --quiet ollama.service; then
    systemctl restart ollama.service
    green "ollama.service di-restart (OLLAMA_KEEP_ALIVE=2m, OLLAMA_MAX_LOADED_MODELS=1)"
else
    green "Override Ollama tersimpan (service saat ini non-aktif)"
fi

blue "5/6 Update policy Chromium & bersihkan cache pacman/journald"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -f "$SCRIPT_DIR/configs/chromium/chino-chromium-policy.json" ]; then
    mkdir -p /etc/chromium/policies/managed
    cp -f "$SCRIPT_DIR/configs/chromium/chino-chromium-policy.json" /etc/chromium/policies/managed/chino-chromium.json
    green "Chromium policy diperbarui (MemorySaverModeSavings=2)"
fi
if command -v paccache >/dev/null 2>&1; then
    paccache -rk1
    paccache -ruk0
fi
mkdir -p /etc/systemd/journald.conf.d
cat > /etc/systemd/journald.conf.d/99-size.conf <<'EOF'
[Journal]
SystemMaxUse=100M
EOF
journalctl --vacuum-size=100M >/dev/null 2>&1 || true
systemctl reload-or-restart systemd-journald
green "Cache pacman & journald dibersihkan"

blue "6/6 Audit ruang /boot/efi (hanya inspeksi aman — tidak menghapus file boot)"
df -h / /boot/efi
echo "--- Isi /boot/efi/EFI ---"
du -sh /boot/efi/EFI/* 2>/dev/null || true
ls -lh /boot/efi/EFI/Linux/ 2>/dev/null || true
echo ""
if [ "$DISABLE_UNUSED" -eq 1 ]; then
    blue "7/7 Menonaktifkan layanan opsional yang sedang tidak dipakai (cups, ollama)"
    systemctl disable --now cups.service cups.socket cups.path ollama.service 2>/dev/null || true
    green "cups & ollama dinonaktifkan dari startup dan dihentikan (bisa diaktifkan lagi kapan saja via systemctl)"
fi

green "Selesai!"
