import QtQuick
import org.kde.plasma.plasmoid

// PENTING: jika berkas ini gagal dimuat, layar kunci KDE tidak muncul sama sekali.
// Karena itu isinya sesedikit mungkin, dan gambarnya dimuat terpisah: Latar.qml yang rusak hanya meninggalkan warna polos.
WallpaperItem {
    id: root

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: "#141427" }
            GradientStop { position: .6; color: "#1f2145" }
            GradientStop { position: 1; color: "#3a2f5c" }
        }
    }
    Loader {
        anchors.fill: parent
        Component.onCompleted: setSource("Latar.qml", { picture: Qt.binding(() => String(root.configuration.Image)) })
    }
}
