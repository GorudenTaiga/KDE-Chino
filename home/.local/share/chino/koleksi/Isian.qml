import QtQuick

Rectangle {
    id: isian
    property alias text: masukan.text
    property string petunjuk
    signal diterima()
    signal keBawah()

    implicitWidth: 300; implicitHeight: 40
    radius: 12
    color: "#24243a"
    border { width: masukan.activeFocus ? 2 : 0; color: "#74c7ec" }
    onActiveFocusChanged: if (activeFocus) masukan.forceActiveFocus()

    TextInput {
        id: masukan
        anchors { fill: parent; leftMargin: 16; rightMargin: 16 }
        verticalAlignment: TextInput.AlignVCenter
        clip: true; selectByMouse: true; activeFocusOnTab: true
        color: "#cdd6f4"; selectionColor: "#74c7ec"; selectedTextColor: "#11111b"
        font { family: "Nunito"; pixelSize: 14 }
        Accessible.name: isian.petunjuk
        onAccepted: isian.diterima()
        Keys.onDownPressed: isian.keBawah()
    }
    Text {
        anchors { left: parent.left; right: parent.right; leftMargin: 16; rightMargin: 16; verticalCenter: parent.verticalCenter }
        visible: !masukan.text
        text: isian.petunjuk; elide: Text.ElideRight
        color: "#a6adc8"; font { family: "Nunito"; pixelSize: 14 }
    }
}
