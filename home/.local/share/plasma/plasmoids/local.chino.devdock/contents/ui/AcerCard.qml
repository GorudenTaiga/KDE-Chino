import QtQuick
import QtQuick.Layouts

// Mode dan kipas laptop Acer. Tidak tampil di laptop lain.
Rectangle {
    id: card

    required property color surfaceColor
    required property color inputBgColor
    required property color accentColor
    required property color textColor
    required property color subtextColor
    required property var acer

    signal modeChosen(string id)
    signal fanChosen(string id)

    visible: acer.available
    implicitHeight: column.implicitHeight + 16
    radius: 12
    color: surfaceColor
    border.width: 1
    border.color: "#33b4befe"

    component Choice: Rectangle {
        property string text
        property color tint: card.accentColor
        property bool active: false
        signal clicked()

        Layout.fillWidth: true
        Layout.preferredWidth: label.implicitWidth + 12
        implicitHeight: 26
        radius: 7
        color: active ? Qt.alpha(tint, 0.25) : card.inputBgColor
        border.width: 1
        border.color: active ? tint : "#33585b70"

        Text {
            id: label
            anchors.centerIn: parent
            text: parent.text
            color: parent.active ? parent.tint : card.subtextColor
            font.family: "Nunito"
            font.pixelSize: 11
            font.bold: parent.active
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: parent.clicked()
        }
    }

    ColumnLayout {
        id: column
        anchors.fill: parent
        anchors.margins: 8
        spacing: 6

        RowLayout {
            Layout.fillWidth: true
            Text {
                Layout.fillWidth: true
                text: "Mode & Kipas"
                color: card.textColor
                font.family: "Nunito"
                font.pixelSize: 12
                font.bold: true
            }
            Text {
                objectName: "rpm"
                text: card.acer.rpm.length === 2 ? "CPU " + card.acer.rpm[0] + " · GPU " + card.acer.rpm[1] + " RPM" : ""
                color: card.subtextColor
                font.family: "JetBrainsMono Nerd Font"
                font.pixelSize: 11
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 5
            Repeater {
                model: [
                    { id: "low-power", label: "Hemat", tint: "#a6e3a1" },
                    { id: "quiet", label: "Senyap", tint: "#94e2d5" },
                    { id: "balanced", label: "Seimbang", tint: "#74c7ec" },
                    { id: "balanced-performance", label: "Performa", tint: "#fab387" },
                    { id: "performance", label: "Turbo", tint: "#f38ba8" }
                ]
                delegate: Choice {
                    required property var modelData
                    objectName: "mode-" + modelData.id
                    text: modelData.label
                    tint: modelData.tint
                    active: card.acer.mode === modelData.id
                    onClicked: card.modeChosen(modelData.id)
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 5
            Text {
                text: "Kipas:"
                color: card.subtextColor
                font.family: "Nunito"
                font.pixelSize: 11
                font.bold: true
            }
            Repeater {
                model: [
                    { id: "auto", label: "Otomatis" },
                    { id: "50", label: "50%" },
                    { id: "75", label: "75%" },
                    { id: "100", label: "Maksimal" }
                ]
                delegate: Choice {
                    required property var modelData
                    objectName: "fan-" + modelData.id
                    text: modelData.label
                    active: card.acer.fan === modelData.id
                    onClicked: card.fanChosen(modelData.id)
                }
            }
        }
    }
}
