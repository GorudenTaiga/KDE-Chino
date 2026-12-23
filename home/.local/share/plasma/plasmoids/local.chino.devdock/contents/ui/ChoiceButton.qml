import QtQuick
import QtQuick.Layouts

// Satu pilihan dalam baris, dipakai kartu mode kerja dan kartu Acer.
Rectangle {
    id: button

    property string text
    property color tint: "#74c7ec"
    property color idleColor
    property color idleTextColor
    property bool active: false
    signal clicked()

    Layout.fillWidth: true
    Layout.preferredWidth: label.implicitWidth + 12
    implicitHeight: 26
    radius: 6
    color: active ? Qt.alpha(tint, 0.25) : idleColor
    border.width: 1
    border.color: active ? tint : "#33585b70"

    Text {
        id: label
        anchors.centerIn: parent
        text: button.text
        color: button.active ? button.tint : button.idleTextColor
        font.family: "Nunito"
        font.pixelSize: 12
        font.bold: button.active
    }
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: button.clicked()
    }
}
