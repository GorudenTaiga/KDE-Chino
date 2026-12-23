# Crash plasmashell saat mouse melewati dock

Status per 23 Desember 2026: **hampir pasti bug KDE [523294](https://bugs.kde.org/show_bug.cgi?id=523294)**, yang sudah diperbaiki di cabang `master` tetapi belum ada di Plasma 6.8.4. Belum terbukti di mesin ini, karena crash tidak berhasil diulang. Tidak ada pengaturan yang diubah.

## Kejadian

| Waktu | PID | Sinyal |
|---|---|---|
| 23-12-2026 10:01 | 1601 | SIGSEGV |
| 23-12-2026 10:55 | 699754 | SIGSEGV |

Versi: plasma-desktop 6.8.4-1, plasma-workspace 6.8.4-1, qt6-base 6.12.1-2, qt6-declarative 6.12.1-1, kwin 6.8.4-3, Wayland.

## Bukti

1. Kedua crash berawal dari hover mouse dan melewati urutan yang sama (dari atas ke bawah = terakhir ke awal):

   ```
   QSortFilterProxyModel::canFetchMore
   QQmlDelegateModel::setRootIndex
   QQmlObjectCreator::finalize
   QQuickLoader::setActive
   QQmlBinding::update
   QV4::QObjectWrapper::setProperty      <- JavaScript mengisi sebuah properti
   QQmlBoundSignalExpression::evaluate   <- handler sinyal
   ```

2. Pada crash kedua, `ToolTipInstance.qml:157` milik task manager mencatat error di detik yang sama.
3. Di sumber plasma-desktop 6.8.4, hanya tooltip untuk jendela berkelompok (`ToolTipDelegate.qml`) yang cocok dengan urutan itu: sebuah `Loader` berisi `DelegateModel` dengan `rootIndex`.

## Penyebab yang paling mungkin

Tooltip menyimpan nomor urut ikon (`rootIndex`) sebagai indeks biasa. Saat ikon di dock berpindah, indeks itu menjadi usang. Hover berikutnya ke ikon berkelompok membuat Qt membaca data yang sudah tidak berlaku.

KDE memperbaikinya pada 6 Desember 2026 di commit [`da1320ba`](https://invent.kde.org/plasma/plasma-desktop/-/commit/da1320baee90418edba44294d874b184ae8af6c6), "keep the tooltip's task index valid across moves": `makeModelIndex` diganti `makePersistentModelIndex` di `Task.qml`. Per 23 Desember 2026, cabang `Plasma/6.8` masih memakai kode lama.

## Percobaan mengulang

Tiga jendela Kitty dibuka dan ditutup satu per satu, sementara mouse keluar-masuk ikon Kitty di dock layar pertama. Dua putaran, total 26 siklus buka-tutup dan sekitar 25 kali hover. Hasil: tidak ada crash.

Selama percobaan muncul error berulang `ToolTipDelegate.qml:64: Cannot read property 'containsMouse' of null`. Artinya tooltip memang masih menunjuk ikon yang sudah hilang, sejalan dengan penyebab di atas. Percobaan ini tidak menggeser ikon, padahal menurut KDE itulah pemicunya.

Simbol debug lengkap tidak didapat: `gdb` tidak bisa menelusuri tumpukan melewati penangan crash KDE. Jejak di atas berasal dari `coredumpctl info`.

## Langkah berikutnya

- Pantau sampai 30 Desember 2026: `coredumpctl list plasmashell`.
- Setiap kali `plasma-desktop` diperbarui, periksa apakah catatan rilisnya menyebut bug 523294.
- Jika crash mengganggu sebelum itu: matikan pratinjau jendela saat hover di pengaturan task manager kedua dock (kunci `showToolTips`). Ini jalan pintas yang belum diuji.

## Laporan ke KDE

Laporan baru tidak diperlukan karena bug sudah diperbaiki. Jika ingin membantu agar perbaikannya masuk ke 6.8.x, komentar ini bisa ditambahkan di bug 523294 (belum dikirim):

> Also seen on Plasma 6.8.4 / Qt 6.12.1 (Arch Linux, Wayland), twice in one day while hovering the icons-only task manager. The backtrace goes from QQuickLoader::setActive to QQmlDelegateModel::setRootIndex to QSortFilterProxyModel::canFetchMore. Could da1320ba be backported to the Plasma/6.8 branch?
