#!/usr/bin/env bash
# Uji pemasangan di Arch kosong memakai QEMU. Butuh: qemu-base, dan izin mengunduh image 570 MB.
# Pemakaian: tests/vm.sh unduh | baru | nyala | kirim | ssh [perintah] | foto FILE.png | mati
# Token, password backup, dan ~/.config/ai-agents tidak pernah dikirim ke VM.
set -euo pipefail

# Partisi Umum dipakai bersama Windows, jadi tidak dipakai untuk uji ini. ~/.cache tidak ikut backup.
DIR="${CHINO_VM:-$HOME/.cache/chino-vm}"
DISK_GB=12  # ukuran terbesar disk uji
REPO="$(cd "$(dirname "$0")/.." && pwd)"
URL="https://geo.mirror.pkgbuild.com/images/latest"
IMAGE="Arch-Linux-x86_64-cloudimg.qcow2"
PORT=2299
RUN="${XDG_RUNTIME_DIR:?}/chino-vm"
SSH=(-i "$RUN/kunci" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=3)

mkdir -p "$DIR" "$RUN"
chmod 700 "$RUN"

vm_ssh() { ssh "${SSH[@]}" -p "$PORT" uji@127.0.0.1 "$@"; }

qmp() { # qmp PERINTAH [ARGUMEN-JSON]
    python3 - "$RUN/qmp" "$1" "${2:-{\}}" <<'PY'
import json, socket, sys
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); f = s.makefile("rw")
f.readline()
for cmd, args in (("qmp_capabilities", {}), (sys.argv[2], json.loads(sys.argv[3]))):
    f.write(json.dumps({"execute": cmd, "arguments": args}) + "\n"); f.flush()
    while True:
        r = json.loads(f.readline())
        if "error" in r: sys.exit(str(r["error"]))
        if "return" in r: break
PY
}

running() { [ -f "$RUN/pid" ] && kill -0 "$(cat "$RUN/pid")" 2>/dev/null; }

case "${1:-}" in
unduh)
    curl -fL --continue-at - -o "$DIR/$IMAGE" "$URL/$IMAGE"
    curl -fsSL -o "$DIR/$IMAGE.SHA256" "$URL/$IMAGE.SHA256"
    (cd "$DIR" && sha256sum -c "$IMAGE.SHA256")
    ;;
baru)
    ! running || { echo "VM masih menyala. Jalankan: tests/vm.sh mati" >&2; exit 1; }
    (cd "$DIR" && sha256sum -c --quiet "$IMAGE.SHA256")
    rm -f "$DIR/uji.qcow2" "$RUN"/kunci*
    free=$(df --output=avail -BG "$DIR" | tail -1 | tr -dc 0-9)
    [ "$free" -ge $((DISK_GB + 3)) ] || { echo "Sisa disk $free GB; butuh $((DISK_GB + 3)) GB." >&2; exit 1; }
    size=$(qemu-img info --output=json "$DIR/$IMAGE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["virtual-size"])')
    [ "$size" -le $((DISK_GB * 1024 ** 3)) ] || { echo "Image lebih besar dari $DISK_GB GB." >&2; exit 1; }
    qemu-img create -q -f qcow2 -b "$DIR/$IMAGE" -F qcow2 "$DIR/uji.qcow2" "${DISK_GB}G"
    ssh-keygen -q -t ed25519 -N "" -C uji -f "$RUN/kunci"
    mkdir -p "$RUN/seed"
    printf 'instance-id: chino-%s\nlocal-hostname: uji\n' "$(date +%s)" > "$RUN/seed/meta-data"
    cat > "$RUN/seed/user-data" <<YAML
#cloud-config
users:
  - name: uji
    groups: wheel
    shell: /bin/bash
    sudo: "ALL=(ALL) NOPASSWD:ALL"
    ssh_authorized_keys: ["$(cat "$RUN/kunci.pub")"]
YAML
    bsdtar -cf "$RUN/seed.iso" --format iso9660 --options volume-id=cidata -C "$RUN/seed" meta-data user-data
    ;;
nyala)
    ! running || { echo "VM sudah menyala."; exit 0; }
    qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 4G -daemonize -pidfile "$RUN/pid" \
        -drive "file=$DIR/uji.qcow2,if=virtio,discard=unmap" -drive "file=$RUN/seed.iso,media=cdrom,readonly=on" \
        -nic "user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:$PORT-:22" \
        -display none -vga none -device VGA,edid=on,xres=1920,yres=1200,vgamem_mb=32 \
        -device virtio-tablet-pci -qmp "unix:$RUN/qmp,server=on,wait=off" -serial "file:$RUN/serial.log"
    for _ in $(seq 60); do
        if vm_ssh true 2>/dev/null; then echo "VM siap."; exit 0; fi
        sleep 1
    done
    echo "VM tidak menjawab lewat SSH; lihat $RUN/serial.log" >&2
    exit 1
    ;;
kirim)
    git -C "$REPO" bundle create -q "$RUN/repo.bundle" HEAD
    scp -q "${SSH[@]}" -P "$PORT" "$RUN/repo.bundle" uji@127.0.0.1:
    vm_ssh 'command -v git >/dev/null || sudo pacman -Syu --noconfirm --needed git python >/dev/null
        if [ -d Projects/arch-setup ]; then git -C Projects/arch-setup fetch -q ~/repo.bundle HEAD && git -C Projects/arch-setup reset -q --hard FETCH_HEAD
        else git clone -q repo.bundle Projects/arch-setup; fi; git -C Projects/arch-setup log --oneline -1'
    ;;
ssh) shift; vm_ssh "$@" ;;
foto) qmp screendump "{\"filename\": \"$(realpath -m "$2")\", \"format\": \"png\"}" ;;
mati)
    running || { echo "VM tidak menyala."; exit 0; }
    qmp system_powerdown
    for _ in $(seq 30); do running || exit 0; sleep 1; done
    kill "$(cat "$RUN/pid")"
    ;;
*) sed -n '2,4p' "$0"; exit 2 ;;
esac
