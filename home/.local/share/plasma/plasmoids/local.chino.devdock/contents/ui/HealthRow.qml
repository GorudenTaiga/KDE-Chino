import QtQuick
import QtQuick.Layouts

// Ringkasan `chino doctor`. Diklik untuk melihat rinciannya.
Rectangle {
    id: row

    required property color surfaceColor
    required property color inputBgColor
    required property color accentColor
    required property color textColor
    required property color subtextColor
    property var health: null  // null: belum diperiksa, []: pemeriksaan gagal
    property bool open: false

    readonly property var problems: (health || []).filter(c => !c.ok && !c.note)
    readonly property var notes: (health || []).filter(c => !c.ok && c.note)
    readonly property bool unknown: health !== null && health.length === 0

    signal refresh()

    implicitHeight: column.implicitHeight + 12
    radius: 8
    color: problems.length ? "#22f38ba8" : surfaceColor
    border.width: 1
    border.color: problems.length ? "#66f38ba8" : "#33b4befe"

    function sentence() {
        const names = list => list.map(c => c.name).join(", ")
        if (health === null) return "Memeriksa sistem..."
        if (unknown) return "Tidak bisa memeriksa"
        if (problems.length) return problems.length + " masalah: " + names(problems)
        if (notes.length) return "Sistem sehat · " + notes.length + " catatan: " + names(notes)
        return "Sistem sehat · " + health.length + " pemeriksaan"
    }

    ColumnLayout {
        id: column
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 6 }
        spacing: 6

        Item {
            objectName: "kepala"
            Layout.fillWidth: true
            implicitHeight: 20
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 4
                anchors.rightMargin: 4
                spacing: 8
                Rectangle {
                    implicitWidth: 8; implicitHeight: 8; radius: 4
                    color: row.problems.length ? "#f38ba8" : row.health === null || row.unknown ? "#6c7086" : "#a6e3a1"
                }
                Text {
                    objectName: "kalimat"
                    Layout.fillWidth: true
                    text: row.sentence()
                    color: row.textColor
                    font.family: "Nunito"
                    font.pixelSize: 12
                    font.bold: true
                    elide: Text.ElideRight
                }
                Text {
                    text: row.open ? "Tutup" : "Rincian"
                    color: row.accentColor
                    font.family: "Nunito"
                    font.pixelSize: 12
                }
            }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: row.open = !row.open
            }
        }

        ColumnLayout {
            objectName: "rincian"
            visible: row.open
            Layout.fillWidth: true
            Layout.leftMargin: 4
            Layout.rightMargin: 4
            Layout.bottomMargin: 4
            spacing: 6

            Repeater {
                model: row.problems.concat(row.notes)
                delegate: ColumnLayout {
                    id: item
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        Layout.fillWidth: true
                        text: (item.modelData.text.startsWith(item.modelData.name) ? "" : item.modelData.name + ": ") + item.modelData.text
                        textFormat: Text.PlainText
                        color: item.modelData.note ? row.subtextColor : row.textColor
                        font.family: "Nunito"
                        font.pixelSize: 12
                        wrapMode: Text.Wrap
                    }
                    Rectangle {
                        visible: item.modelData.fix !== ""
                        Layout.fillWidth: true
                        implicitHeight: fix.implicitHeight + 10
                        radius: 6
                        color: row.inputBgColor
                        TextEdit {
                            id: fix
                            objectName: "fix-" + item.modelData.name
                            anchors { left: parent.left; right: copy.left; verticalCenter: parent.verticalCenter; margins: 6 }
                            text: item.modelData.fix
                            textFormat: TextEdit.PlainText
                            readOnly: true
                            selectByMouse: true
                            color: row.textColor
                            selectionColor: row.accentColor
                            selectedTextColor: "#11111b"
                            font.family: "JetBrainsMono Nerd Font"
                            font.pixelSize: 12
                            wrapMode: Text.Wrap
                        }
                        Text {
                            id: copy
                            anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                            text: "Salin"
                            color: row.accentColor
                            font.family: "Nunito"
                            font.pixelSize: 12
                            font.bold: true
                            MouseArea {
                                anchors { fill: parent; margins: -5 }
                                cursorShape: Qt.PointingHandCursor
                                onClicked: { fix.selectAll(); fix.copy(); fix.deselect(); copy.text = "Tersalin" }
                            }
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: row.unknown ? "Perintah chino tidak ditemukan atau gagal dijalankan."
                        : "Lainnya baik: " + (row.health || []).filter(c => c.ok).length + " pemeriksaan"
                    color: row.subtextColor
                    font.family: "Nunito"
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                }
                Text {
                    text: "Periksa ulang"
                    color: row.accentColor
                    font.family: "Nunito"
                    font.pixelSize: 12
                    font.bold: true
                    MouseArea {
                        anchors { fill: parent; margins: -5 }
                        cursorShape: Qt.PointingHandCursor
                        onClicked: row.refresh()
                    }
                }
            }
        }
    }
}
