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

Berkasnya ada di folder `boot/`, bukan `system/`, jadi `chino system` tidak memasangnya.

**NVIDIA** ikut dimuat di boot beranimasi sebelum animasinya mulai (berkasnya jadi sekitar 110 MB). Boot cadangan tetap tanpa NVIDIA.

**Mencari masalah animasi:** `pasang catat` membuat Plymouth mencatat kerjanya di `/var/log/plymouth-chino.log`. Selama itu beberapa baris teks muncul sebelum animasi, karena permintaan catatannya sendiri tercetak di layar. Matikan lagi dengan `pasang`.

**Perpindahan ke layar login:** gambar terakhir animasi ditahan sampai layar login siap (`serah-terima` dan `boot-selesai`). Jika layar login tidak muncul dalam 15 detik, Plymouth ditutup dan SDDM dijalankan ulang sekali.

**Sesudah `utama`:** laptop langsung masuk ke Arch Chino tanpa menu. Windows dan boot lama dibuka lewat F12. Coba F12 dulu sebelum menjalankannya.

**Sesudah pembaruan kernel:** jika boot Chino gagal dibuat, urutannya otomatis turun ke belakang boot lama dan `chino doctor` memberi tahu. Perbaiki dengan:

```bash
sudo mkinitcpio -P && sudo /usr/local/lib/chino/boot-periksa
```

**Jangan** memformat drive `ARCH_202612` dari Windows, dan matikan Fast Startup di Windows supaya isinya tidak rusak.

**Jika layar berhenti di tengah:** tekan Esc untuk melihat pesan sistem. Kalau tetap berhenti, matikan laptop dengan menahan tombol daya, lalu nyalakan lagi.

**Kalau `utama` sudah dijalankan lalu boot bermasalah:** tekan F12 saat logo Acer muncul, pilih "Arch Aman" atau "Linux Boot Manager". Tombol F12 harus diaktifkan di BIOS (F2 → Main → F12 Boot Menu).

**Kembali seperti semula:** `sudo python3 tools/boot_chino.py batal`

Gambar diambil dari `~/.local/share/chino/splash` saat `pasang` dijalankan. Setelah menambah gambar splash, jalankan `pasang` lagi.
