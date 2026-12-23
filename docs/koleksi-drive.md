# Koleksi gambar dari Google Drive

Galeri membaca satu folder Drive dengan izin Anda sendiri, jadi foldernya boleh privat. Izinnya hanya baca. Tidak ada sinkronisasi: daftar dimuat saat tombol ditekan, dan hanya gambar yang dipilih yang diunduh.

Yang diatur sekali saja, dengan akun Google pemilik folder:

1. Buka [console.cloud.google.com](https://console.cloud.google.com/projectcreate), buat proyek baru, misalnya "Koleksi Chino".
2. Di **APIs & Services > Library**, cari **Google Drive API**, tekan **Enable**.
3. Di **Google Auth Platform**, tekan **Get started**: isi nama dan email Anda, pilih **External**.
4. Di **Audience**, tekan **Publish app**. Jika tetap "Testing", izinnya habis setiap 7 hari.
5. Di **Clients**, tekan **Create client**, pilih jenis **Desktop app**, lalu unduh JSON-nya.
6. Jalankan `chino-koleksi atur`, beri letak berkas JSON itu dan tautan folder Drive.
7. Jalankan `chino-koleksi masuk`. Google memperingatkan bahwa aplikasinya belum diverifikasi, karena pembuatnya Anda sendiri: pilih **Advanced**, lalu lanjutkan.

Setelah itu berkas JSON-nya boleh dihapus, dan folder Drive boleh dijadikan privat.

`chino-koleksi keluar` mencabut izin di Google dan menghapus token di laptop. Gambar yang sudah diunduh ke `~/Pictures/Koleksi-Chino` tetap ada.

Client ID, folder, dan token disimpan di `~/.config/chino` dengan izin 0600, tidak masuk repo.
