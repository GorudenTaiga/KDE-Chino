import QtQuick
import QtQuick.Controls.Basic as Kontrol

FocusScope {
    id: root
    required property string alamat
    property string kataAwal
    signal tutup()

    property string halaman: "tersimpan"
    property bool diatur: false
    property bool masuk: false
    property bool lama: false  // ada wallpaper lama yang bisa dikembalikan
    property bool memuat: false
    property bool menungguIzin: false
    property bool sudahMuat: false
    property string galat
    property string pesan
    property string lanjut
    property string kata
    property var pilih: null
    property string ilustrator
    property string sumber
    property string kabarAksi
    property bool sibuk: false
    property string mode  // "", "kartu", atau "splash" di panel rincian
    property int potonganKe: 0
    property int tajam: 8
    property var kartu: []
    property var simpanan: []
    property int urutan: 0

    readonly property bool diDrive: halaman === "drive"
    readonly property string keadaan: !diDrive ? (daftar.count ? "" : "belumAda")
        : !diatur || galat === "belum-diatur" ? "atur" : menungguIzin ? "izin" : !masuk || galat === "belum-masuk" || galat === "masuk-lagi" ? "masuk"
        : daftar.count ? "" : memuat ? "memuat" : galat ? "galat" : sudahMuat ? "kosong" : "siap"

    function minta(jalur, isi, selesai) {
        const xhr = new XMLHttpRequest()
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== XMLHttpRequest.DONE) return
            let j
            try { j = JSON.parse(xhr.responseText) } catch (e) { j = { galat: "putus", pesan: "Galeri kehilangan servernya. Tutup lalu buka lagi." } }
            selesai(j)
        }
        xhr.open(isi ? "POST" : "GET", alamat + "/" + jalur)
        xhr.send(isi ? JSON.stringify(isi) : undefined)
    }
    function muatSimpanan() {
        minta("tersimpan", null, j => {
            if (j.galat) { pesan = j.pesan; return }
            diatur = j.diatur; masuk = j.masuk; lama = j.lama; simpanan = j.items
            if (!diDrive) saring()
        })
    }
    function saring() {
        const cari = kolom.text.toLowerCase().split(" ").filter(k => k)
        daftar.clear()
        for (const g of simpanan) if (cari.every(k => g.nama.toLowerCase().includes(k))) daftar.append(g)
    }
    function pindah(ke) {
        if (halaman === ke) return
        halaman = ke; pilih = null; galat = pesan = ""; kolom.text = ""; kata = ""; sudahMuat = false; lanjut = ""; memuat = false; urutan++
        daftar.clear()
        muatSimpanan()
    }
    function muat(baru) {
        if (memuat && !baru) return
        if (baru) { daftar.clear(); lanjut = ""; pilih = null; kata = kolom.text }
        const ini = ++urutan
        memuat = true; galat = pesan = ""
        minta("daftar?kata=" + encodeURIComponent(kata) + (lanjut ? "&lanjut=" + encodeURIComponent(lanjut) : ""), null, j => {
            if (ini !== urutan) return  // pencarian yang lebih baru sudah berjalan
            memuat = false
            if (j.galat) { galat = j.galat; pesan = j.pesan; return }
            sudahMuat = true; lanjut = j.next || ""
            for (const g of j.items) daftar.append(Object.assign({ berkas: "" }, g))
            if (baru) kisi.currentIndex = 0
            Qt.callLater(kisi.cukupi)
        })
    }
    function mintaIzin() {
        menungguIzin = true; galat = pesan = ""
        minta("aksi", { aksi: "masuk" }, j => {
            menungguIzin = false
            if (j.galat) { galat = j.galat === "belum-diatur" ? j.galat : "belum-masuk"; pesan = j.pesan; return }
            masuk = true
            if (diDrive) muat(true)
        })
    }
    function perluMasuk(j) {  // izin dicabut saat gambar sedang dibuka: tampilkan tombolnya
        if (["belum-masuk", "masuk-lagi", "belum-diatur"].indexOf(j.galat) < 0) return false
        galat = j.galat; pesan = j.pesan; pilih = null
        return true
    }
    function buka(nomor) {
        const g = daftar.get(nomor)
        if (!g) return
        pilih = { id: g.id, nama: g.nama, judul: g.judul, berkas: g.berkas, lebar: g.lebar || 0, tinggi: g.tinggi || 0 }
        ilustrator = g.judul; sumber = ""; kabarAksi = ""; mode = ""
        const ini = pilih
        minta("rincian?nama=" + encodeURIComponent(g.nama) + (g.id ? "&id=" + g.id : "&lokal=1"), null, j => {
            if (pilih !== ini || perluMasuk(j) || j.galat) return
            ilustrator = j.ilustrator || g.judul; sumber = j.sumber
        })
    }
    function aksi(isi, berhasil) {
        sibuk = true; kabarAksi = ""
        const g = pilih
        minta("aksi", Object.assign(g.id ? { id: g.id } : { nama: g.nama }, isi), j => {
            sibuk = false
            muatSimpananDiam()
            if (pilih !== g || perluMasuk(j)) return
            if (j.galat) kabarAksi = j.pesan
            else berhasil(j)
        })
    }
    function muatSimpananDiam() { minta("tersimpan", null, j => { if (!j.galat) { lama = j.lama; simpanan = j.items } }) }
    function potong(nilai) {
        tajam = nilai; mode = "splash"
        aksi({ aksi: "potong", tajam: nilai }, j => {
            potonganKe++
            kabarAksi = j.polos ? "" : "Latarnya tidak polos, jadi potongannya mungkin kurang rapi."
        })
    }

    Component.onCompleted: {
        if (kataAwal) { halaman = "drive"; kolom.text = kataAwal }
        minta("tersimpan", null, j => {
            if (j.galat) { pesan = j.pesan; return }
            diatur = j.diatur; masuk = j.masuk; lama = j.lama; simpanan = j.items
            if (!diDrive) saring()
            else if (diatur && masuk) muat(true)
        })
        kisi.forceActiveFocus()
    }
    Keys.onEscapePressed: { if (mode) mode = ""; else if (pilih) { pilih = null; kisi.forceActiveFocus() } else tutup() }
    Shortcut { sequences: ["Ctrl+F", "/"]; enabled: !kolom.activeFocus; onActivated: kolom.forceActiveFocus() }

    component Teks: Text {
        textFormat: Text.PlainText; color: "#cdd6f4"
        font { family: "Nunito"; pixelSize: 14 }
    }
    ListModel { id: daftar; dynamicRoles: true }

    Rectangle { anchors.fill: parent; color: "#1a1a27" }

    Teks {
        id: judul
        x: 24; y: 22; text: "Koleksi Chino"
        font { pixelSize: 26; weight: Font.ExtraBold }
    }
    Teks {
        anchors { left: judul.left; top: judul.bottom; topMargin: 2 }
        color: "#a6adc8"; font.pixelSize: 13
        text: root.diDrive ? (daftar.count ? daftar.count + (root.lanjut ? " gambar dimuat, gulir untuk lainnya" : " gambar") : "Google Drive, dimuat hanya saat Anda memintanya")
            : root.simpanan.length + " gambar tersimpan di laptop"
    }
    Isian {
        id: kolom
        objectName: "kolomCari"
        anchors { right: kiri.right; top: parent.top; topMargin: 26 }
        width: Math.min(320, kiri.width * .42)
        petunjuk: root.diDrive ? "Cari ilustrator, lalu Enter" : "Cari yang tersimpan"
        onTextChanged: if (!root.diDrive) root.saring()
        onDiterima: { if (root.diDrive && root.diatur && root.masuk) root.muat(true); kisi.forceActiveFocus() }
        onKeBawah: kisi.forceActiveFocus()
    }

    Item {
        id: kiri
        anchors { left: parent.left; leftMargin: 24; top: parent.top; topMargin: 96; bottom: parent.bottom; right: rinci.visible ? rinci.left : parent.right; rightMargin: 24 }

        Row {
            id: tab
            spacing: 8
            Tombol { objectName: "tabTersimpan"; teks: "Tersimpan"; dipilih: !root.diDrive; onDitekan: root.pindah("tersimpan") }
            Tombol { objectName: "tabDrive"; teks: "Google Drive"; dipilih: root.diDrive; onDitekan: root.pindah("drive") }
        }
        Row {
            anchors { right: parent.right; top: parent.top }
            spacing: 8
            Tombol {
                teks: "Kembalikan wallpaper lama"; visible: root.lama
                onDitekan: root.minta("aksi", { aksi: "kembalikan" }, j => { root.pesan = j.galat ? j.pesan : ""; root.muatSimpananDiam() })
            }
            Tombol {
                objectName: "tombolKeluar"; teks: "Keluar dari Google"; visible: root.diDrive && root.masuk
                onDitekan: root.minta("aksi", { aksi: "keluar" }, j => { root.urutan++; daftar.clear(); root.pilih = null; root.memuat = root.sudahMuat = false; root.masuk = false; root.galat = ""; root.pesan = j.pesan || "" })
            }
        }

        GridView {
            id: kisi
            objectName: "kisi"
            anchors { left: parent.left; right: parent.right; rightMargin: -8; top: tab.bottom; topMargin: 14; bottom: parent.bottom }
            readonly property int kolomnya: Math.max(2, Math.floor(width / 150))
            cellWidth: Math.floor(width / kolomnya); cellHeight: Math.round((cellWidth - 12) * 1.34) + 36
            clip: true; model: daftar; activeFocusOnTab: true
            cacheBuffer: cellHeight; reuseItems: true
            keyNavigationEnabled: true; highlightFollowsCurrentItem: true
            Kontrol.ScrollBar.vertical: Kontrol.ScrollBar { }
            visible: root.keadaan === ""
            // originY bergeser saat jumlah kolom berubah, misalnya ketika panel rincian dibuka
            function cukupi() { if (root.diDrive && root.lanjut && !root.memuat && !root.galat && contentY - originY + height > contentHeight - 2 * cellHeight) root.muat(false) }
            onContentYChanged: Qt.callLater(cukupi)  // tidak langsung: muat() mengubah tinggi footer yang sedang dihitung
            onHeightChanged: Qt.callLater(cukupi)
            Keys.onReturnPressed: { root.buka(currentIndex); tombolUtama.forceActiveFocus() }
            Keys.onEnterPressed: { root.buka(currentIndex); tombolUtama.forceActiveFocus() }
            delegate: Item {
                id: kotak
                required property int index
                required property string id
                required property string nama
                required property string judul
                required property string berkas
                readonly property bool terpilih: root.pilih !== null && root.pilih.nama === nama && root.pilih.id === id
                width: kisi.cellWidth; height: kisi.cellHeight
                Accessible.role: Accessible.Button
                Accessible.name: judul
                Rectangle {
                    id: bingkai
                    width: parent.width - 12; height: parent.height - 36; color: "#24243a"; clip: true
                    Image {
                        id: gambar
                        anchors.fill: parent
                        source: kotak.berkas || root.alamat + "/kecil/" + kotak.id
                        sourceSize.width: 320; asynchronous: true; cache: false; retainWhileLoading: false
                        fillMode: Image.PreserveAspectCrop; verticalAlignment: Image.AlignTop
                    }
                    Teks { anchors.centerIn: parent; visible: gambar.status === Image.Error; text: "Gagal dimuat"; color: "#a6adc8"; font.pixelSize: 12 }
                    Rectangle {  // sudut membulat tanpa lapisan tambahan
                        anchors { fill: parent; margins: -12 }
                        radius: 24; color: "transparent"; border { width: 12; color: "#1a1a27" }
                    }
                    Rectangle {
                        anchors.fill: parent; radius: 12; color: "transparent"
                        visible: kotak.terpilih || (kisi.activeFocus && kotak.GridView.isCurrentItem)
                        border { width: 3; color: kotak.terpilih ? "#74c7ec" : "#b4befe" }
                    }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: { kisi.currentIndex = kotak.index; kisi.forceActiveFocus(); root.buka(kotak.index) } }
                }
                Teks {
                    anchors { top: bingkai.bottom; topMargin: 6; left: bingkai.left; right: bingkai.right }
                    text: kotak.judul; elide: Text.ElideRight; font.pixelSize: 13
                    color: kotak.terpilih ? "#74c7ec" : "#a6adc8"
                }
            }
            footer: Item {
                width: kisi.width; height: root.diDrive && daftar.count && (root.memuat || root.galat) ? 56 : 0; visible: height > 0
                Teks { anchors.centerIn: parent; visible: root.memuat; text: "Memuat…"; color: "#a6adc8" }
                Row {
                    anchors.centerIn: parent; spacing: 12; visible: !root.memuat && root.galat !== ""
                    Teks { text: root.pesan; anchors.verticalCenter: parent.verticalCenter }
                    Tombol { teks: "Coba lagi"; onDitekan: root.muat(false) }
                }
            }
        }

        Column {  // semua keadaan tanpa gambar
            anchors.centerIn: kisi
            width: Math.min(560, parent.width - 40)
            spacing: 14
            visible: root.keadaan !== ""
            Teks {
                objectName: "kabar"
                width: parent.width; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter
                font.pixelSize: 16; lineHeight: 1.25
                text: ({
                    belumAda: root.simpanan.length ? "Tidak ada gambar tersimpan yang cocok." : "Belum ada gambar tersimpan.\nPilih dari Google Drive, lalu pasang atau unduh.",
                    atur: "Sekali saja: buat client ID di Google Cloud\n(proyek baru, aktifkan Google Drive API, jenis \"Desktop app\", lalu Publish app).",
                    izin: "Lanjutkan di browser yang terbuka.",
                    masuk: root.pesan || "Masuk dengan akun Google pemilik folder. Izinnya hanya baca.",
                    memuat: "Memuat…",
                    galat: root.pesan,
                    kosong: "Tidak ada yang cocok. Drive hanya mengenali kata utuh, misalnya \"nakkar\".",
                    siap: "Daftar dimuat saat Anda menekan tombol ini.\nYang diunduh hanya gambar yang Anda pilih."
                })[root.keadaan] || ""
            }
            Column {
                visible: root.keadaan === "atur"; width: parent.width; spacing: 10
                Tombol { anchors.horizontalCenter: parent.horizontalCenter; teks: "Buka Google Cloud"; onDitekan: root.minta("aksi", { aksi: "sumber", alamat: "https://console.cloud.google.com/projectcreate" }, () => { }) }
                Isian { id: berkas; objectName: "isianBerkas"; width: parent.width; petunjuk: "Letak berkas JSON dari Google Cloud, misalnya ~/Downloads/client_secret.json" }
                Isian { id: folder; objectName: "isianFolder"; width: parent.width; petunjuk: "Tautan folder Google Drive" }
                Teks { width: parent.width; visible: root.pesan !== ""; text: root.pesan; color: "#f5c2e7"; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter; spacing: 10
                Tombol {
                    objectName: "tombolSimpanAtur"; utama: true; teks: "Simpan"; visible: root.keadaan === "atur"
                    onDitekan: root.minta("aksi", { aksi: "atur", berkas: berkas.text, folder: folder.text }, j => { root.pesan = j.pesan || ""; if (!j.galat) { root.galat = ""; root.diatur = true } })
                }
                Tombol { objectName: "tombolMasuk"; utama: true; teks: "Masuk ke Google"; visible: root.keadaan === "masuk"; onDitekan: root.mintaIzin() }
                Tombol { objectName: "tombolBatalMasuk"; teks: "Batal"; visible: root.keadaan === "izin"; onDitekan: root.minta("aksi", { aksi: "batal" }, () => { }) }
                Tombol { objectName: "tombolUbahAtur"; teks: "Ubah pengaturan"; visible: root.keadaan === "masuk" || root.keadaan === "galat"; onDitekan: { root.pesan = root.galat = ""; root.diatur = false } }
                Tombol { objectName: "tombolMuat"; utama: true; teks: "Muat dari Drive"; visible: root.keadaan === "siap"; onDitekan: root.muat(true) }
                Tombol { objectName: "tombolUlang"; utama: true; teks: "Coba lagi"; visible: root.keadaan === "galat"; onDitekan: root.muat(true) }
                Tombol { objectName: "tombolSemua"; teks: "Tampilkan semua"; visible: root.keadaan === "kosong"; onDitekan: { kolom.text = ""; root.muat(true) } }
            }
        }
    }

    Rectangle {
        id: rinci
        objectName: "rinci"
        anchors { right: parent.right; rightMargin: 24; top: parent.top; topMargin: 24; bottom: parent.bottom; bottomMargin: 24 }
        width: 318; radius: 20; color: "#24243a"
        visible: root.pilih !== null

        Rectangle {
            id: pratinjau
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
            height: Math.max(140, parent.height - bawah.height - 54); color: "#1f1f33"; radius: 12
            gradient: root.mode === "splash" ? malam : null
            Gradient { id: malam; GradientStop { position: 0; color: "#1f2145" } GradientStop { position: 1; color: "#3a2f5c" } }
            Image {
                anchors.fill: parent; visible: root.mode !== "splash"
                source: root.pilih ? root.pilih.berkas || root.alamat + "/kecil/" + root.pilih.id + "?besar=1" : ""
                sourceSize.width: 900; asynchronous: true; cache: false; fillMode: Image.PreserveAspectFit
            }
            Rectangle {  // lencana splash
                visible: root.mode === "splash"
                anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 16 }
                width: Math.min(parent.width - 60, parent.height * .7); height: width; radius: width / 2
                gradient: Gradient { GradientStop { position: 0; color: "#c9ecff" } GradientStop { position: .55; color: "#8fb7f7" } GradientStop { position: 1; color: "#8e7fe0" } }
            }
            Image {
                objectName: "potongan"
                anchors { fill: parent; margins: 16 }
                visible: root.mode === "splash"
                source: visible && root.potonganKe ? root.alamat + "/potongan?ke=" + root.potonganKe : ""
                asynchronous: true; cache: false; fillMode: Image.PreserveAspectFit; verticalAlignment: Image.AlignBottom
            }
        }

        Column {
            id: bawah
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 18 }
            spacing: 10
            Teks { width: parent.width; text: root.ilustrator; elide: Text.ElideRight; font { pixelSize: 18; weight: Font.Bold } }
            Teks {
                width: parent.width; elide: Text.ElideRight; color: "#a6adc8"; font.pixelSize: 13
                text: root.pilih ? (root.pilih.lebar ? root.pilih.lebar + " × " + root.pilih.tinggi + "  ·  " : "") + root.pilih.nama : ""
            }
            Teks {
                width: parent.width; wrapMode: Text.Wrap; font.pixelSize: 13; color: "#f5c2e7"
                visible: text !== ""
                text: root.sibuk ? "Sebentar…" : root.kabarAksi
            }
            Column {
                visible: root.mode === "kartu"; width: parent.width; spacing: 8
                Teks { text: root.kartu.length ? "Pasang di kartu:" : "Tidak ada kartu foto di desktop."; font.pixelSize: 13 }
                Repeater {
                    model: root.kartu
                    Tombol {
                        required property var modelData
                        width: parent.width; enabled: !root.sibuk; teks: modelData.nama + (modelData.layar > 0 ? "  (layar " + (modelData.layar + 1) + ")" : "")
                        onDitekan: root.aksi({ aksi: "foto", kartu: modelData.kartu }, () => { root.mode = ""; root.kabarAksi = "Terpasang di " + modelData.nama + "." })
                    }
                }
            }
            Column {
                visible: root.mode === "splash"; width: parent.width; spacing: 8
                Teks { text: "Kekuatan potongan latar"; font.pixelSize: 13 }
                Row {
                    spacing: 6
                    Repeater {
                        model: [[4, "Tipis"], [8, "Sedang"], [16, "Kuat"], [26, "Penuh"]]
                        Tombol {
                            required property var modelData
                            width: (rinci.width - 54) / 4; teks: modelData[1]; dipilih: root.tajam === modelData[0]; enabled: !root.sibuk
                            onDitekan: root.potong(modelData[0])
                        }
                    }
                }
                Tombol {
                    objectName: "tombolPakaiSplash"; width: parent.width; utama: true; teks: "Pakai di splash"; enabled: !root.sibuk && root.potonganKe > 0
                    onDitekan: root.aksi({ aksi: "splash" }, () => { root.mode = ""; root.kabarAksi = "Ditambahkan. Akan mendapat giliran saat login." })
                }
            }
            Tombol { visible: root.mode !== ""; width: parent.width; teks: "Batal"; onDitekan: { root.mode = ""; root.kabarAksi = "" } }
            Tombol {
                id: tombolUtama
                visible: root.mode === ""; width: parent.width; height: 44; utama: true; teks: "Jadikan wallpaper"; enabled: !root.sibuk
                onDitekan: root.aksi({ aksi: "wallpaper" }, () => root.kabarAksi = "Wallpaper terpasang.")
            }
            Grid {
                visible: root.mode === ""; columns: 2; spacing: 8
                readonly property real lebar: (rinci.width - 44) / 2
                Tombol {
                    width: parent.lebar; teks: "Pasang di foto"; enabled: !root.sibuk
                    onDitekan: root.minta("kartu", null, j => { if (j.galat) root.kabarAksi = j.pesan; else { root.kartu = j.items; root.mode = "kartu" } })
                }
                Tombol { objectName: "tombolSplash"; width: parent.lebar; teks: "Tambah ke splash"; enabled: !root.sibuk; onDitekan: { root.potonganKe = 0; root.potong(8) } }
                Tombol {
                    objectName: "tombolUnduh"; width: parent.lebar; teks: "Unduh saja"; visible: root.pilih !== null && root.pilih.id !== ""; enabled: !root.sibuk
                    onDitekan: root.aksi({ aksi: "unduh" }, () => root.kabarAksi = "Tersimpan di Pictures/Koleksi-Chino.")
                }
                Tombol { objectName: "tombolSumber"; width: parent.lebar; teks: "Buka sumber"; visible: root.sumber !== ""; onDitekan: root.minta("aksi", { aksi: "sumber", alamat: root.sumber }, () => { }) }
            }
        }
    }
}
