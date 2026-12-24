# Animasi boot

Boot beranimasi ada di partisi `ARCH_202612` (disk Arch), terpisah dari partisi EFI Windows. Boot lama tidak diubah sampai Anda menjalankan `utama`.

| Berkas | Isi |
|---|---|
| `arch-chino.efi` | animasi Rabbit House, driver yang tidak dipakai tidak ikut |
| `arch-aman.efi` | sama rampingnya, tanpa animasi; cadangan |
| `menu.efi` | menu pilihan saat laptop dinyalakan |

```bash
sudo pacman -S plymouth dosfstools grub
sudo python3 tools/boot_chino.py pasang
sudo python3 tools/boot_chino.py uji aman     # lalu reboot
sudo python3 tools/boot_chino.py uji chino    # lalu reboot
sudo python3 tools/boot_chino.py uji menu     # lalu reboot
sudo python3 tools/boot_chino.py utama
```

`uji` hanya berlaku untuk satu kali boot. Reboot sesudahnya kembali ke boot lama.

Berkasnya ada di folder `boot/`, bukan `system/`, jadi `chino system` tidak memasangnya.

**NVIDIA** ikut dimuat di boot beranimasi sebelum animasinya mulai (berkasnya jadi sekitar 110 MB). Boot cadangan tetap tanpa NVIDIA.

**Mencari masalah animasi:** `pasang catat` membuat Plymouth mencatat kerjanya di `/var/log/plymouth-chino.log`. Selama itu beberapa baris teks muncul sebelum animasi, karena permintaan catatannya sendiri tercetak di layar. Matikan lagi dengan `pasang`.

**Perpindahan ke layar login:** sebelum animasi ditutup, `serah-terima` menulis latar animasi ke `/dev/fb0`, supaya itu yang terlihat, bukan hitam, ketika tidak ada program yang memegang layar. Jika layar login tidak muncul dalam 15 detik atau langsung tertutup, `boot-selesai` menjalankan ulang SDDM sekali tanpa pengaturan mode layar.

Gambar terakhir animasi pernah ditahan sampai layar login tampil. Dibatalkan 24 Desember 2026: driver NVIDIA macet saat X mulai di dua boot berturut-turut, sehingga login muncul 2 detik lebih lambat.

**Satu mode layar dari awal sampai desktop:** mode bawaan panel 60 Hz, sedangkan desktop 165 Hz. Saat laptop dimatikan, perpindahan dari 165 ke 60 Hz membuat layar hitam sekitar 2 detik. Karena itu `pasang` membaca mode desktop dari pengaturan KWin, lalu memberikannya ke kernel dan animasi (`video=` di `/etc/kernel/cmdline-chino`) dan ke layar login (`/var/lib/chino/boot/xorg.conf`). Setelah mengganti kecepatan layar di desktop, jalankan `pasang` lagi. Boot lama tidak berubah.

Hasil ukur 24 Desember 2026: jeda saat dimatikan turun dari 2,1 detik menjadi 0. Jeda lain tidak berubah: sekitar 5,3 detik dari animasi selesai sampai layar login tampil (server X di NVIDIA lama siap), dan 3,2 detik dari login sampai desktop siap.

Layar login pernah dicoba tanpa server X (KWin, 24 Desember 2026). Dibatalkan: login ke desktop melambat dari 3,3 menjadi 8,3 detik karena driver NVIDIA macet saat layar berpindah.

**Menu pilihan:** Arch Linux, Windows, Arch tanpa animasi, dan Boot lama (menu systemd-boot yang asli). Tanpa memilih, Arch Linux dibuka setelah 15 detik; tombol apa pun menghentikan hitungannya. Menu lama ada di disk Windows dan tidak bisa membuka berkas di disk Arch, jadi menu ini dibuat dengan GRUB dalam satu berkas (`boot/menu/`, tanpa `grub-install`). Waktunya diubah di `boot/menu/grub.cfg`, lalu jalankan `pasang` lagi.

**Sesudah `utama`:** menu ini muncul setiap kali laptop dinyalakan. Coba dulu dengan `uji menu`, termasuk membuka Windows dari sana. F12 tetap bisa dipakai.

BIOS Acer menyimpan daftar urutannya sendiri dan bisa mengembalikan urutan lama saat laptop dinyalakan. Jika itu terjadi, dahulukan "Menu Rabbit House" di BIOS: F2, tab Boot. Namanya di sana tampil sebagai `<null string>`; nomornya sama dengan urutan `BootOrder` di `efibootmgr`. Naikkan ke nomor 1, lalu F10.

**Sesudah pembaruan kernel:** jika boot Chino gagal dibuat, menu ini dan boot yang tertinggal otomatis turun ke belakang boot lama, jadi menu lama yang muncul. Jika BIOS mengabaikan urutan itu, menu baru sendiri yang membuka "Boot lama" secara otomatis. `chino doctor` memberi tahu. Perbaiki dengan:

```bash
sudo mkinitcpio -P && sudo /usr/local/lib/chino/boot-periksa
```

**Jangan** memformat drive `ARCH_202612` dari Windows, dan matikan Fast Startup di Windows supaya isinya tidak rusak.

**Pemeriksaan partisi:** dengan `dosfstools`, kedua partisi boot diperiksa setiap kali Arch dinyalakan. Tanpa itu, tanda "tidak dilepas dengan benar" sesudah laptop dimatikan paksa tidak pernah hilang.

**Jika layar berhenti di tengah:** tekan Esc untuk melihat pesan sistem. Kalau tetap berhenti, matikan laptop dengan menahan tombol daya, lalu nyalakan lagi.

**Kalau `utama` sudah dijalankan lalu boot bermasalah:** tekan F12 saat logo Acer muncul, pilih "Arch Aman" atau "Linux Boot Manager". Tombol F12 harus diaktifkan di BIOS (F2 → Main → F12 Boot Menu).

**Kembali seperti semula:** `sudo python3 tools/boot_chino.py batal`

Gambar diambil dari `~/.local/share/chino/splash` saat `pasang` dijalankan. Setelah menambah gambar splash, jalankan `pasang` lagi.
