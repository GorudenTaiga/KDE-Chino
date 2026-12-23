import QtQuick
import QtQuick.Layouts
import "modes.js" as Modes

// Mode kerja: satu klik mengatur notifikasi, tenaga, layar, dan container sekaligus.
Rectangle {
    id: card

    required property color surfaceColor
    required property color inputBgColor
    required property color accentColor
    required property color textColor
    required property color subtextColor
    property string mode: "biasa"
    property bool busy: false

    signal chosen(string id)

    implicitHeight: column.implicitHeight + 16
    radius: 12
    color: surfaceColor
    border.width: 1
    border.color: "#33b4befe"

    ColumnLayout {
        id: column
        anchors.fill: parent
        anchors.margins: 8
        spacing: 6

        Text {
            text: "Mode Kerja"
            color: card.textColor
            font.family: "Nunito"
            font.pixelSize: 13
            font.bold: true
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 5
            opacity: card.busy ? 0.5 : 1
            Repeater {
                model: Modes.LIST
                delegate: ChoiceButton {
                    required property var modelData
                    objectName: "work-" + modelData.id
                    text: modelData.label
                    tint: modelData.tint
                    idleColor: card.inputBgColor
                    idleTextColor: card.subtextColor
                    active: Modes.find(card.mode).id === modelData.id
                    onClicked: if (!card.busy) card.chosen(modelData.id)
                }
            }
        }

        Text {
            objectName: "penjelasan"
            Layout.fillWidth: true
            text: Modes.find(card.mode).text
            color: card.subtextColor
            font.family: "Nunito"
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }
    }
}
