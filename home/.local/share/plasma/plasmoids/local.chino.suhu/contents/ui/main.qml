import QtQuick
import QtQuick.Layouts
import org.kde.ksysguard.sensors as Sensors
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import "suhu.js" as Suhu

PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    readonly property color bgColor: plasmoid.configuration.bgColor
    readonly property color accentColor: plasmoid.configuration.accentColor
    readonly property color textColor: plasmoid.configuration.textColor
    readonly property color subtextColor: plasmoid.configuration.subtextColor

    readonly property int level: Suhu.level(cpu.value || 0, 85, 95)
    readonly property string state: ["Suhu normal", "CPU hangat", "CPU panas"][level]

    toolTipMainText: "CPU " + Suhu.text(cpu.value, false)
    toolTipSubText: state

    function tint(level) { return [accentColor, "#f9e2af", "#f38ba8"][level] }

    Sensors.Sensor {
        id: cpu
        sensorId: "cpu/all/maximumTemperature"
        updateRateLimit: 2000
    }

    compactRepresentation: Item {
        Layout.preferredWidth: content.implicitWidth + 16
        Layout.minimumWidth: Layout.preferredWidth
        Layout.preferredHeight: 28

        Rectangle {
            anchors { fill: parent; leftMargin: -5; rightMargin: -5 }
            radius: 8
            color: root.textColor
            opacity: hover.containsMouse && !root.expanded ? 0.12 : 0
            Behavior on opacity { NumberAnimation { duration: 120 } }
        }

        RowLayout {
            id: content
            anchors.centerIn: parent
            spacing: 5
            Text {
                text: "CPU"
                color: root.textColor
                font.family: "Nunito"
                font.pixelSize: 13
                font.bold: true
            }
            Text {
                Layout.preferredWidth: widest.advanceWidth  // panel tidak bergeser saat angkanya berubah
                text: Suhu.text(cpu.value, false)
                color: root.level ? root.tint(root.level) : root.textColor
                font: widest.font
                TextMetrics {
                    id: widest
                    text: "88°C"
                    font.family: "JetBrainsMono Nerd Font"
                    font.pixelSize: 13
                    font.bold: true
                }
            }
        }

        MouseArea {
            id: hover
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.expanded = !root.expanded
        }
    }

    fullRepresentation: Rectangle {
        id: popup
        property var ids: []
        Layout.preferredWidth: 340
        Layout.preferredHeight: list.implicitHeight + 32
        Layout.minimumWidth: 300
        Layout.minimumHeight: Layout.preferredHeight
        radius: 12
        color: Plasmoid.formFactor === PlasmaCore.Types.Planar ? root.bgColor : "transparent"  // di panel, latarnya dari popup Plasma

        Sensors.SensorTreeModel { id: tree }

        function walk(parent, out) {
            for (let r = 0; r < tree.rowCount(parent); r++) {
                const at = tree.index(r, 0, parent)
                const id = tree.data(at, Sensors.SensorTreeModel.SensorId)
                if (id) out.push(String(id))
                walk(at, out)
            }
            return out
        }

        Timer {  // daftar sensor datang sedikit demi sedikit setelah popup pertama kali dibuka
            property int tries: 0
            interval: 500
            repeat: true
            triggeredOnStart: true
            running: root.expanded && tries < 10
            onTriggered: {
                tries++
                const found = Suhu.rows(popup.walk(undefined, []))
                if (JSON.stringify(found) !== JSON.stringify(popup.ids)) popup.ids = found
            }
        }

        ColumnLayout {
            id: list
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 16 }
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                Layout.bottomMargin: 2
                Text {
                    Layout.fillWidth: true
                    text: "Suhu laptop"
                    color: root.textColor
                    font.family: "Nunito"
                    font.pixelSize: 18
                    font.weight: Font.ExtraBold
                }
                Text {
                    text: root.state
                    color: root.level ? root.tint(root.level) : root.subtextColor
                    font.family: "Nunito"
                    font.pixelSize: 13
                    font.bold: root.level > 0
                }
            }

            Repeater {
                model: popup.ids
                delegate: SensorRow {
                    Layout.fillWidth: true
                    live: root.expanded
                    textColor: root.textColor
                    subtextColor: root.subtextColor
                    tint: root.tint
                }
            }
        }
    }
}
