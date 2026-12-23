import QtQuick
import QtCore

Window {
    id: jendela
    visible: true
    width: 1240; height: 780
    minimumWidth: 860; minimumHeight: 560
    title: "Koleksi Chino"
    color: "#1a1a27"

    Loader {
        id: isi
        anchors.fill: parent
        focus: true
        active: false
        sourceComponent: Galeri {
            alamat: jendela.awal.alamat
            kataAwal: jendela.awal.kata || ""
            focus: true
            onTutup: jendela.close()
        }
    }
    property var awal: ({})
    Component.onCompleted: {  // alamat server lokal; hanya bisa dibaca pengguna ini
        const xhr = new XMLHttpRequest()
        xhr.open("GET", StandardPaths.writableLocation(StandardPaths.RuntimeLocation) + "/chino/koleksi.json", false)
        xhr.send()
        awal = JSON.parse(xhr.responseText)
        isi.active = true
    }
}
