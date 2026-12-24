import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    toolTipMainText: "Catatan"
    toolTipSubText: storage.notes.length ? storage.notes.length + " catatan tersimpan" : "Klik untuk menulis"

    readonly property color bgColor: plasmoid.configuration.bgColor
    readonly property color textColor: plasmoid.configuration.textColor

    Store { id: storage }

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
            spacing: 6
            Kirigami.Icon {
                Layout.preferredWidth: 16
                Layout.preferredHeight: 16
                source: Plasmoid.icon
            }
            Text {
                text: "Catatan"
                color: root.textColor
                font.family: "Nunito"
                font.pixelSize: 13
                font.bold: true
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
        Layout.preferredWidth: 380
        Layout.preferredHeight: 440
        Layout.minimumWidth: 320
        Layout.minimumHeight: 320
        radius: 12
        color: Plasmoid.formFactor === PlasmaCore.Types.Planar ? root.bgColor : "transparent"  // di panel, latarnya dari popup Plasma

        NotesView {
            id: notes
            anchors { fill: parent; margins: 16 }
            store: storage
            surfaceColor: plasmoid.configuration.surfaceColor
            inputBgColor: plasmoid.configuration.inputBgColor
            accentColor: plasmoid.configuration.accentColor
            textColor: root.textColor
            subtextColor: plasmoid.configuration.subtextColor
        }
        Connections {
            target: root
            function onExpandedChanged() { root.expanded ? notes.shown() : notes.flush() }
        }
        Component.onCompleted: if (root.expanded) notes.shown()
    }
}
