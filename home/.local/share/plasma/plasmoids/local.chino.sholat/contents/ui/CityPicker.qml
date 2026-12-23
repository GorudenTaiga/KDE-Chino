import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "waktu.js" as Waktu

// Mencari kota di daftar Kemenag. Pencariannya terjadi di laptop.
ColumnLayout {
    id: picker

    required property color inputBgColor
    required property color accentColor
    required property color textColor
    required property color subtextColor
    property var cities: []
    property bool searched: false

    signal search(string text)
    signal chosen(string id)

    spacing: 8

    onVisibleChanged: if (visible) field.forceActiveFocus()

    TextField {
        id: field
        objectName: "field"
        Layout.fillWidth: true
        placeholderText: "Cari kota atau kabupaten"
        placeholderTextColor: picker.subtextColor
        color: picker.textColor
        font.family: "Nunito"
        font.pixelSize: 14
        leftPadding: 12
        implicitHeight: 38
        background: Rectangle {
            radius: 8
            color: picker.inputBgColor
            border.width: 1
            border.color: field.activeFocus ? picker.accentColor : "transparent"
        }
        onTextEdited: { picker.searched = false; delay.restart() }
        onAccepted: if (picker.cities.length === 1) picker.chosen(picker.cities[0].id)
        Timer {
            id: delay
            interval: 250
            onTriggered: picker.search(field.text)
        }
    }

    ListView {
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}
        model: picker.cities
        delegate: Rectangle {
            id: item
            required property var modelData
            width: ListView.view.width
            height: 36
            radius: 8
            color: hover.hovered ? Qt.alpha(picker.accentColor, 0.2) : "transparent"
            Text {
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                text: (item.modelData.name.startsWith("KOTA ") ? "Kota " : "") + Waktu.cityText(item.modelData.name)
                color: picker.textColor
                font.family: "Nunito"
                font.pixelSize: 14
                font.bold: true
            }
            HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: picker.chosen(item.modelData.id) }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            y: 24
            visible: picker.searched && picker.cities.length === 0 && field.text.trim() !== ""
            text: "Tidak ditemukan"
            color: picker.subtextColor
            font.family: "Nunito"
            font.pixelSize: 13
        }
    }
}
