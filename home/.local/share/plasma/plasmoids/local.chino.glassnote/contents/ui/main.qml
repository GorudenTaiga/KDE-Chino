import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    readonly property color bgColor: plasmoid.configuration.bgColor || "#d91e1e2e"
    readonly property color borderColor: plasmoid.configuration.borderColor || "#66b4befe"
    readonly property color accentColor: plasmoid.configuration.accentColor || "#b4befe"
    readonly property color textColor: plasmoid.configuration.textColor || "#cdd6f4"

    property bool dirty: false
    property bool checklistMode: false

    Timer {
        id: saveTimer
        interval: 350
        repeat: false
        onTriggered: {
            plasmoid.configuration.noteText = editor.text
            root.dirty = false
        }
    }

    function parsedLines() {
        var raw = editor.text || ""
        if (!raw) return []
        var lines = raw.split("\n")
        var out = []
        for (var i = 0; i < lines.length; i++) {
            var ln = lines[i]
            var trimmed = ln.trim()
            if (!trimmed) continue
            var isTask = false
            var checked = false
            var body = ln
            if (/^-\s*\[[xX]\]\s*/.test(trimmed)) {
                isTask = true; checked = true; body = trimmed.replace(/^-\s*\[[xX]\]\s*/, "")
            } else if (/^-\s*\[\s*\]\s*/.test(trimmed)) {
                isTask = true; checked = false; body = trimmed.replace(/^-\s*\[\s*\]\s*/, "")
            } else if (trimmed.startsWith("☑ ")) {
                isTask = true; checked = true; body = trimmed.slice(2)
            } else if (trimmed.startsWith("☐ ")) {
                isTask = true; checked = false; body = trimmed.slice(2)
            } else if (trimmed.startsWith("• ")) {
                isTask = true; checked = false; body = trimmed.slice(2)
            }
            out.push({ lineIdx: i, isTask: isTask, checked: checked, body: body })
        }
        return out
    }

    function toggleTaskLine(lineIdx) {
        var lines = (editor.text || "").split("\n")
        if (lineIdx < 0 || lineIdx >= lines.length) return
        var trimmed = lines[lineIdx].trim()
        if (/^-\s*\[[xX]\]\s*/.test(trimmed)) {
            lines[lineIdx] = "- [ ] " + trimmed.replace(/^-\s*\[[xX]\]\s*/, "")
        } else if (/^-\s*\[\s*\]\s*/.test(trimmed)) {
            lines[lineIdx] = "- [x] " + trimmed.replace(/^-\s*\[\s*\]\s*/, "")
        } else if (trimmed.startsWith("☑ ")) {
            lines[lineIdx] = "☐ " + trimmed.slice(2)
        } else if (trimmed.startsWith("☐ ")) {
            lines[lineIdx] = "☑ " + trimmed.slice(2)
        } else if (trimmed.startsWith("• ")) {
            lines[lineIdx] = "☑ " + trimmed.slice(2)
        }
        editor.text = lines.join("\n")
        plasmoid.configuration.noteText = editor.text
        root.dirty = false
    }

    fullRepresentation: Item {
        id: rootItem
        implicitWidth: 336
        implicitHeight: 224

        DropShadow {
            anchors.fill: card
            horizontalOffset: 0
            verticalOffset: 6
            radius: 12
            samples: 15
            cached: true
            color: "#66000000"
            source: card
        }

        Rectangle {
            id: card
            anchors.fill: parent
            anchors.margins: 4
            radius: 12
            color: root.bgColor
            border.width: 1
            border.color: root.borderColor
            antialiasing: true

            // Subtle top highlight hairline
            Rectangle {
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.leftMargin: 18
                anchors.rightMargin: 18
                anchors.topMargin: 1
                height: 1
                radius: 1
                color: "#22ffffff"
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.leftMargin: 18
                anchors.rightMargin: 16
                anchors.topMargin: 13
                anchors.bottomMargin: 12
                spacing: 8

                // Header
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6

                    Text {
                        Layout.fillWidth: true
                        text: plasmoid.configuration.title || "☕ Rabbit House Notes"
                        color: root.accentColor
                        font.family: "Nunito"
                        font.pixelSize: 13
                        font.bold: true
                        elide: Text.ElideRight
                    }

                    // Tiny save state indicator dot
                    Rectangle {
                        width: 7
                        height: 7
                        radius: 4
                        color: root.dirty ? "#f9e2af" : "#a6e3a1"
                        opacity: 0.9
                    }

                    // Toggle Checklist / Edit view
                    Rectangle {
                        Layout.preferredWidth: 26
                        Layout.preferredHeight: 22
                        radius: 6
                        color: root.checklistMode ? "#33f5c2e7" : (modeMouse.containsMouse ? "#33b4befe" : "#1ab4befe")
                        border.width: 1
                        border.color: root.checklistMode ? "#77f5c2e7" : "#33b4befe"

                        Text {
                            anchors.centerIn: parent
                            text: root.checklistMode ? "✎" : "☑"
                            color: root.checklistMode ? "#f5c2e7" : root.accentColor
                            font.family: "Nunito"
                            font.pixelSize: 13
                            font.bold: true
                        }
                        MouseArea {
                            id: modeMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.checklistMode = !root.checklistMode
                        }
                    }

                    // Quick "+ checkbox" button
                    Rectangle {
                        Layout.preferredWidth: 24
                        Layout.preferredHeight: 22
                        radius: 6
                        color: addMouse.containsMouse ? "#33b4befe" : "#1ab4befe"
                        border.width: 1
                        border.color: "#33b4befe"

                        Text {
                            anchors.centerIn: parent
                            anchors.verticalCenterOffset: -1
                            text: "+"
                            color: root.accentColor
                            font.family: "Nunito"
                            font.pixelSize: 14
                            font.bold: true
                        }
                        MouseArea {
                            id: addMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                root.checklistMode = false
                                var prefix = (editor.text.length > 0 && !editor.text.endsWith("\n")) ? "\n☐ " : "☐ "
                                editor.text = editor.text + prefix
                                editor.forceActiveFocus()
                                editor.cursorPosition = editor.text.length
                            }
                        }
                    }

                    // Clear button
                    Rectangle {
                        Layout.preferredWidth: 24
                        Layout.preferredHeight: 22
                        radius: 6
                        color: clrMouse.containsMouse ? "#33f38ba8" : "#18cdd6f4"

                        Text {
                            anchors.centerIn: parent
                            text: "×"
                            color: clrMouse.containsMouse ? "#f38ba8" : "#9399b2"
                            font.family: "Nunito"
                            font.pixelSize: 14
                            font.bold: true
                        }
                        MouseArea {
                            id: clrMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                editor.text = ""
                                editor.forceActiveFocus()
                            }
                        }
                    }
                }

                // Divider
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: "#22b4befe"
                }

                // Checklist interactive mode
                ScrollView {
                    id: checklist
                    visible: root.checklistMode
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                    ColumnLayout {
                        width: checklist.availableWidth
                        spacing: 4

                        Repeater {
                            model: root.checklistMode ? root.parsedLines() : []
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: itemRow.implicitHeight + 8
                                radius: 8
                                color: modelData.isTask ? (rowMouse.containsMouse ? "#28b4befe" : "#14b4befe") : "transparent"

                                RowLayout {
                                    id: itemRow
                                    anchors.fill: parent
                                    anchors.leftMargin: 6
                                    anchors.rightMargin: 6
                                    anchors.topMargin: 4
                                    anchors.bottomMargin: 4
                                    spacing: 8

                                    Rectangle {
                                        visible: modelData.isTask
                                        width: 15
                                        height: 15
                                        radius: 6
                                        color: modelData.checked ? "#a6e3a1" : "transparent"
                                        border.width: 1
                                        border.color: modelData.checked ? "#a6e3a1" : root.accentColor
                                        Text {
                                            anchors.centerIn: parent
                                            visible: modelData.checked
                                            text: "✓"
                                            color: "#11111b"
                                            font.pixelSize: 12
                                            font.bold: true
                                        }
                                    }

                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.body
                                        color: modelData.checked ? "#7f849c" : root.textColor
                                        font.family: "Nunito"
                                        font.pixelSize: 13
                                        font.bold: !modelData.isTask
                                        font.strikeout: modelData.checked
                                        wrapMode: Text.Wrap
                                    }
                                }

                                MouseArea {
                                    id: rowMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    enabled: modelData.isTask
                                    cursorShape: modelData.isTask ? Qt.PointingHandCursor : Qt.ArrowCursor
                                    onClicked: root.toggleTaskLine(modelData.lineIdx)
                                }
                            }
                        }
                    }
                }

                // Editable note area
                ScrollView {
                    visible: !root.checklistMode
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                    TextArea {
                        id: editor
                        color: root.textColor
                        placeholderText: "Tulis catatan atau checklist (☐ / •) di sini..."
                        placeholderTextColor: "#6c7086"
                        selectionColor: "#5574c7ec"
                        selectedTextColor: "#eff1f5"
                        font.family: "Nunito"
                        font.pixelSize: 13
                        font.weight: Font.Normal
                        wrapMode: TextEdit.Wrap
                        padding: 2
                        selectByMouse: true
                        background: Item {}

                        Component.onCompleted: {
                            text = plasmoid.configuration.noteText || ""
                        }

                        onTextChanged: {
                            if (text !== (plasmoid.configuration.noteText || "")) {
                                root.dirty = true
                                saveTimer.restart()
                            }
                        }
                    }
                }

                Connections {
                    target: plasmoid.configuration
                    function onNoteTextChanged() {
                        var v = plasmoid.configuration.noteText || ""
                        if (!editor.activeFocus && editor.text !== v) {
                            editor.text = v
                        }
                    }
                }

                // Subtle footer
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: editor.text.length === 0 ? "Kosong · klik untuk menulis" : (editor.text.split("\n").filter(function(l) { return l.trim().length > 0 }).length + " baris")
                        color: "#7f849c"
                        font.family: "Nunito"
                        font.pixelSize: 12
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: root.dirty ? "menyimpan…" : "tersimpan"
                        color: root.dirty ? "#f9e2af" : "#7f849c"
                        font.family: "Nunito"
                        font.pixelSize: 12
                    }
                }
            }
        }
    }
}
