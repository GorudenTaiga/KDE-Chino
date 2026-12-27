import QtQuick
import QtQuick.Controls.Basic as Kontrol
import QtCore
import "../koleksi"

// Mesin waktu file: versi sebuah file, atau file yang berubah dan terhapus di sebuah folder.
Window {
    id: root
    visible: true
    width: 1040; height: 680
    minimumWidth: 760; minimumHeight: 460
    title: isi.nama ? "Versi sebelumnya: " + isi.nama : "Mesin waktu file"
    color: "#1a1a27"

    property string alamat
    property string awal     // yang dibuka pertama kali
    property var isi: ({ versi: [], berkas: [] })
    property var banding: ({ baris: [], catatan: "", gambar: false })
    property int terpilih: -1
    property string kabar
    property bool gagal: false
    property bool sibuk: false

    readonly property var baris: isi.folder ? isi.berkas : isi.versi
    readonly property var versi: !isi.folder && terpilih >= 0 && terpilih < isi.versi.length ? isi.versi[terpilih] : null

    function minta(jalur, kirim, selesai) {
        const xhr = new XMLHttpRequest()
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== XMLHttpRequest.DONE) return
            let j
            try { j = JSON.parse(xhr.responseText) } catch (e) { j = { galat: "Jendela ini kehilangan servernya. Tutup lalu buka lagi." } }
            if (j.galat) { kabar = j.galat; gagal = true }
            selesai(j)
        }
        xhr.open(kirim ? "POST" : "GET", alamat + "/" + jalur)
        xhr.send(kirim ? JSON.stringify(kirim) : undefined)
    }
    function buka(path) {
        minta("daftar" + (path ? "?path=" + encodeURIComponent(path) : ""), null, j => {
            if (j.galat) return
            isi = j
            awal = awal || j.path
            terpilih = -1
            if (j.folder) banding = { baris: [], catatan: "", gambar: false }
            else if (j.versi.length) pilih(j.versi[0].sekarang && j.versi.length > 1 ? 1 : 0)
        })
    }
    function pilih(i) {
        if (isi.folder) { buka(isi.berkas[i].path); return }
        terpilih = i
        const id = isi.versi[i].id
        minta("banding?id=" + id, null, j => {
            if (j.galat || !versi || versi.id !== id) return
            banding = j
        })
    }
    function lakukan(aksi) {
        if (!versi || sibuk) return
        sibuk = true
        minta("aksi", { aksi: aksi, id: versi.id }, j => {
            sibuk = false
            if (j.galat) return
            kabar = j.pesan; gagal = false
            buka(isi.path)
        })
    }
    function kapan(detik) {
        const d = new Date(detik * 1000), kini = new Date(), jam = Qt.formatTime(d, "HH:mm")
        const hari = Math.round((new Date(kini.getFullYear(), kini.getMonth(), kini.getDate()) - new Date(d.getFullYear(), d.getMonth(), d.getDate())) / 864e5)
        return (hari === 0 ? "Hari ini" : hari === 1 ? "Kemarin" : Qt.formatDate(d, "dd-MM-yyyy")) + ", " + jam
    }
    function ukuran(n) { return n < 1024 ? n + " B" : n < 1048576 ? (n / 1024).toFixed(1).replace(".", ",") + " KB" : (n / 1048576).toFixed(1).replace(".", ",") + " MB" }

    Component.onCompleted: {  // alamat server lokal; hanya bisa dibaca pengguna ini
        const xhr = new XMLHttpRequest()
        xhr.open("GET", StandardPaths.writableLocation(StandardPaths.RuntimeLocation) + "/chino/versi.json", false)
        xhr.send()
        alamat = JSON.parse(xhr.responseText).alamat
        buka("")
    }
    Shortcut { sequence: "Escape"; onActivated: root.isi.path !== root.awal ? root.buka(root.awal) : root.close() }

    Item {
        id: kepala
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 20 }
        height: 44
        Tombol {
            id: kembali
            visible: root.isi.path !== root.awal && root.awal !== ""
            anchors { left: parent.left; verticalCenter: parent.verticalCenter }
            teks: "Kembali"
            onDitekan: root.buka(root.awal)
        }
        Column {
            anchors { left: kembali.visible ? kembali.right : parent.left; leftMargin: kembali.visible ? 14 : 0; right: parent.right; verticalCenter: parent.verticalCenter }
            Text {
                width: parent.width; elide: Text.ElideMiddle; textFormat: Text.PlainText
                text: root.isi.nama || ""; color: "#cdd6f4"
                font { family: "Nunito"; pixelSize: 19; weight: Font.Bold }
            }
            Text {
                width: parent.width; elide: Text.ElideMiddle; textFormat: Text.PlainText
                text: root.isi.path || ""; color: "#a6adc8"
                font { family: "Nunito"; pixelSize: 12 }
            }
        }
    }

    Rectangle {
        id: kiri
        anchors { left: parent.left; top: kepala.bottom; bottom: parent.bottom; margins: 20; topMargin: 14 }
        width: root.isi.folder ? parent.width - 40 : 290
        radius: 12; color: "#232334"
        ListView {
            id: daftar
            anchors { fill: parent; margins: 8 }
            clip: true; spacing: 4
            model: root.baris
            activeFocusOnTab: true
            keyNavigationEnabled: true
            Keys.onReturnPressed: if (currentIndex >= 0) root.pilih(currentIndex)
            Kontrol.ScrollBar.vertical: Kontrol.ScrollBar {}
            delegate: Rectangle {
                id: satu
                required property var modelData
                required property int index
                readonly property bool aktif: !root.isi.folder && root.terpilih === index
                width: ListView.view.width; height: 50; radius: 8
                color: aktif ? "#3d3d5a" : sentuh.hovered ? "#2e2e45" : "transparent"
                border { width: daftar.activeFocus && ListView.isCurrentItem ? 1 : 0; color: "#b4befe" }
                Accessible.role: Accessible.Button
                Accessible.name: utama.text + ", " + kedua.text
                Accessible.onPressAction: root.pilih(index)
                Column {
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 12 }
                    Text {
                        id: utama
                        width: parent.width; elide: Text.ElideMiddle; textFormat: Text.PlainText
                        text: root.isi.folder ? satu.modelData.nama : root.kapan(satu.modelData.waktu)
                        color: "#cdd6f4"; font { family: "Nunito"; pixelSize: 14; weight: Font.DemiBold }
                    }
                    Text {
                        id: kedua
                        width: parent.width; elide: Text.ElideRight; textFormat: Text.PlainText
                        text: root.isi.folder ? (satu.modelData.hapus ? "Dihapus " : "Berubah ") + root.kapan(satu.modelData.waktu).toLowerCase() + " · " + satu.modelData.jumlah + " versi"
                              : (satu.modelData.sekarang ? "Isi sekarang · " : "") + root.ukuran(satu.modelData.ukuran)
                        color: root.isi.folder && satu.modelData.hapus ? "#f38ba8" : satu.modelData.sekarang ? "#a6e3a1" : "#a6adc8"
                        font { family: "Nunito"; pixelSize: 12 }
                    }
                }
                HoverHandler { id: sentuh; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: { daftar.currentIndex = satu.index; root.pilih(satu.index) } }
            }
        }
        Text {
            anchors.centerIn: parent
            width: parent.width - 48
            visible: root.alamat !== "" && root.isi.path !== undefined && daftar.count === 0
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; textFormat: Text.PlainText
            text: !root.isi.dipantau ? "Tempat ini tidak dipantau. Yang dipantau:\n" + (root.isi.akar || []).join("\n") : "Belum ada versi yang tersimpan di sini."
            color: "#a6adc8"; font { family: "Nunito"; pixelSize: 14 }
        }
    }

    Item {
        visible: !root.isi.folder
        anchors { left: kiri.right; right: parent.right; top: kepala.bottom; bottom: parent.bottom; margins: 20; leftMargin: 14; topMargin: 14 }
        Text {
            id: catatan
            width: parent.width; height: 24; elide: Text.ElideRight; textFormat: Text.PlainText
            text: root.kabar || root.banding.catatan || ""
            color: root.kabar ? (root.gagal ? "#f38ba8" : "#a6e3a1") : "#a6adc8"; font { family: "Nunito"; pixelSize: 13 }
        }
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: catatan.bottom; bottom: tombol.top; bottomMargin: 14; topMargin: 4 }
            radius: 12; color: "#232334"; clip: true
            Image {
                anchors { fill: parent; margins: 12 }
                visible: root.banding.gambar && root.versi !== null
                source: visible ? root.alamat + "/gambar?id=" + root.versi.id : ""
                fillMode: Image.PreserveAspectFit; asynchronous: true
            }
            ListView {
                id: teks
                anchors { fill: parent; margins: 8 }
                visible: !root.banding.gambar
                clip: true; model: root.banding.baris
                boundsBehavior: Flickable.StopAtBounds
                Kontrol.ScrollBar.vertical: Kontrol.ScrollBar {}
                delegate: Rectangle {
                    id: garis
                    required property var modelData
                    width: ListView.view.width
                    height: modelData.jenis === "@" ? 14 : tulisan.implicitHeight + 2
                    color: modelData.jenis === "+" ? "#24382f" : modelData.jenis === "-" ? "#40263a" : "transparent"
                    Rectangle { visible: garis.modelData.jenis === "@"; anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 1; color: "#45475a" }
                    Text {
                        id: tulisan
                        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 6 }
                        visible: garis.modelData.jenis !== "@"
                        text: garis.modelData.jenis + " " + garis.modelData.teks
                        textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere
                        color: garis.modelData.jenis === "+" ? "#a6e3a1" : garis.modelData.jenis === "-" ? "#f38ba8" : "#bac2de"
                        font { family: "JetBrainsMono Nerd Font"; pixelSize: 12 }
                    }
                }
            }
        }
        Row {
            id: tombol
            anchors { right: parent.right; bottom: parent.bottom }
            spacing: 10
            Tombol { teks: "Simpan sebagai salinan"; enabled: root.versi !== null && !root.sibuk; onDitekan: root.lakukan("salin") }
            Tombol { teks: "Kembalikan versi ini"; utama: true; enabled: root.versi !== null && !root.versi.sekarang && !root.sibuk; onDitekan: root.lakukan("pulihkan") }
        }
    }
}
