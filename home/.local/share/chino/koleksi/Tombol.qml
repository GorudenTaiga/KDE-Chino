import QtQuick

Rectangle {
    id: tombol
    property string teks
    property bool utama: false
    property bool dipilih: false
    signal ditekan()

    implicitWidth: label.implicitWidth + 30
    implicitHeight: 38
    radius: 12
    readonly property bool terang: utama || dipilih
    color: terang ? (sentuh.hovered ? "#8fd3f2" : "#74c7ec") : (sentuh.hovered ? "#3d3d5a" : "#30304a")
    opacity: enabled ? 1 : .5
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: teks
    Accessible.onPressAction: ditekan()
    Keys.onReturnPressed: ditekan()
    Keys.onEnterPressed: ditekan()
    Keys.onSpacePressed: ditekan()

    Rectangle {  // tanda fokus keyboard
        anchors { fill: parent; margins: -3 }
        radius: 15; color: "transparent"
        border { width: 2; color: "#b4befe" }
        visible: tombol.activeFocus
    }
    Text {
        id: label
        anchors.centerIn: parent
        width: Math.min(implicitWidth, tombol.width - 12)
        text: tombol.teks; textFormat: Text.PlainText; elide: Text.ElideRight
        color: tombol.terang ? "#11111b" : "#cdd6f4"
        font { family: "Nunito"; pixelSize: 14; weight: Font.DemiBold }
    }
    HoverHandler { id: sentuh; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: tombol.ditekan() }
}
