# Animasi boot

Boot beranimasi ada di partisi `ARCH_202612` (disk Arch), terpisah dari partisi EFI Windows. Boot lama tidak diubah sampai Anda menjalankan `utama`.

| Berkas | Isi |
|---|---|
| `arch-chino.efi` | animasi Rabbit House, driver yang tidak dipakai tidak ikut |
| `arch-aman.efi` | sama rampingnya, tanpa animasi; cadangan |

```bash
sudo pacman -S plymouth
sudo python3 tools/boot_chino.py pasang
sudo python3 tools/boot_chino.py uji aman     # lalu reboot
sudo python3 tools/boot_chino.py uji chino    # lalu reboot
sudo python3 tools/boot_chino.py utama
```

`uji` hanya berlaku untuk satu kali boot. Reboot sesudahnya kembali ke boot lama.

**Jika layar berhenti di tengah:** tekan Esc untuk melihat pesan sistem. Kalau tetap berhenti, matikan laptop dengan menahan tombol daya, lalu nyalakan lagi.

**Kalau `utama` sudah dijalankan lalu boot bermasalah:** tekan F12 saat logo Acer muncul, pilih "Arch Aman" atau "Linux Boot Manager". Tombol F12 harus diaktifkan di BIOS (F2 → Main → F12 Boot Menu).

**Kembali seperti semula:** `sudo python3 tools/boot_chino.py batal`

Gambar diambil dari `~/.local/share/chino/splash` saat `pasang` dijalankan. Setelah menambah gambar splash, jalankan `pasang` lagi.
