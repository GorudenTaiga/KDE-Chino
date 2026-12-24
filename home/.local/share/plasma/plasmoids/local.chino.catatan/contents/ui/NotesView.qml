import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "catatan.js" as Catatan

// Daftar catatan dan penyuntingnya. Tersimpan 0,4 detik setelah berhenti mengetik dan saat ditutup.
Item {
    id: view

    required property Store store
    required property color surfaceColor
    required property color inputBgColor
    required property color accentColor
    required property color textColor
    required property color subtextColor

    property string current: ""  // id catatan yang dibuka; kosong: daftar
    property bool dirty: false
    property date now: new Date()

    function open(id) {
        flush()
        const note = store.notes.find(n => n.id === id)
        current = id
        editor.text = note ? note.text : ""
        dirty = false
        editor.cursorPosition = editor.length
        editor.forceActiveFocus()
    }

    function create() {
        flush()
        let id = Date.now()
        while (store.notes.some(n => n.id === id.toString(36))) id++
        open(id.toString(36))
    }

    function flush() {
        delay.stop()
        if (current && dirty) store.put(current, editor.text)
        dirty = false
    }

    function close() {
        flush()
        current = ""
        now = new Date()
    }

    // Popup dibuka: baca ulang, karena panel di monitor lain memakai file yang sama.
    function shown() {
        now = new Date()
        if (dirty) return
        store.load()
        const note = store.notes.find(n => n.id === current)
        if (note) open(current)
        else if (store.notes.length || store.broken) current = ""
        else create()
    }

    Component.onDestruction: flush()

    Timer {
        id: delay
        interval: 400
        onTriggered: view.flush()
    }

    component Label: Text {
        color: view.textColor
        font.family: "Nunito"
        font.pixelSize: 13
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }

    component Link: Label {
        id: link
        signal clicked()
        color: view.accentColor
        font.bold: true
        MouseArea {
            anchors { fill: parent; margins: -6 }
            cursorShape: Qt.PointingHandCursor
            onClicked: link.clicked()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 14
            Label {
                visible: view.current === ""
                Layout.fillWidth: true
                text: "Catatan"
                font.pixelSize: 18
                font.weight: Font.ExtraBold
            }
            Link {
                objectName: "back"
                visible: view.current !== ""
                text: "‹ Semua catatan"
                onClicked: view.close()
            }
            Item { visible: view.current !== ""; Layout.fillWidth: true }
            Link {
                objectName: "remove"
                visible: view.current !== ""
                text: "Hapus"
                color: "#f38ba8"
                onClicked: {
                    view.flush()
                    view.store.remove(view.current)
                    view.current = ""
                }
            }
            Link {
                objectName: "add"
                visible: !view.store.broken
                text: "+ Baru"
                onClicked: view.create()
            }
        }

        Label {
            visible: view.store.broken
            Layout.fillWidth: true
            text: "File catatan tidak bisa dibaca, jadi tidak diubah: ~/.local/share/chino/catatan.ini. Pulihkan dari backup, lalu buka lagi."
            color: "#fab387"
            wrapMode: Text.Wrap
            elide: Text.ElideNone
        }

        Label {
            visible: view.current === "" && !view.store.broken && view.store.notes.length === 0
            Layout.fillWidth: true
            text: "Belum ada catatan."
            color: view.subtextColor
        }

        ListView {
            id: list
            objectName: "list"
            visible: view.current === ""
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 6
            boundsBehavior: Flickable.StopAtBounds
            model: view.store.notes
            ScrollBar.vertical: ScrollBar {}
            delegate: Rectangle {
                id: row
                required property var modelData
                readonly property string preview: Catatan.preview(modelData.text)
                width: list.width
                height: texts.implicitHeight + 18
                radius: 8
                color: hover.containsMouse ? Qt.alpha(view.accentColor, 0.2) : view.surfaceColor
                ColumnLayout {
                    id: texts
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 12; rightMargin: 12 }
                    spacing: 2
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Label {
                            Layout.fillWidth: true
                            text: Catatan.title(row.modelData.text)
                            font.bold: true
                        }
                        Label {
                            text: Catatan.when(row.modelData.changed, view.now)
                            color: view.subtextColor
                            font.pixelSize: 12
                        }
                    }
                    Label {
                        visible: row.preview !== ""
                        Layout.fillWidth: true
                        text: row.preview
                        color: view.subtextColor
                        font.pixelSize: 12
                    }
                }
                MouseArea {
                    id: hover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: view.open(row.modelData.id)
                }
            }
        }

        Rectangle {
            visible: view.current !== ""
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: 8
            color: view.inputBgColor
            border.width: 1
            border.color: editor.activeFocus ? view.accentColor : "transparent"
            ScrollView {
                anchors { fill: parent; margins: 4 }
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                TextArea {
                    id: editor
                    objectName: "editor"
                    color: view.textColor
                    placeholderText: "Tulis di sini. Baris pertama menjadi judul."
                    placeholderTextColor: view.subtextColor
                    selectionColor: view.accentColor
                    selectedTextColor: "#11111b"
                    font.family: "Nunito"
                    font.pixelSize: 14
                    textFormat: TextEdit.PlainText
                    wrapMode: TextEdit.Wrap
                    selectByMouse: true
                    background: null
                    onTextChanged: if (activeFocus) { view.dirty = true; delay.restart() }
                    Keys.onEscapePressed: event => { view.close(); event.accepted = true }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Label {
                objectName: "status"
                Layout.fillWidth: true
                text: view.current !== "" ? (view.dirty ? "Menyimpan..." : editor.text.trim() ? "Tersimpan" : "Catatan kosong tidak disimpan")
                    : view.store.removed ? "1 catatan dihapus" : view.store.notes.length ? view.store.notes.length + " catatan" : ""
                color: view.subtextColor
                font.pixelSize: 12
            }
            Link {
                objectName: "undo"
                visible: view.current === "" && view.store.removed !== null
                text: "Urungkan"
                onClicked: view.store.restore()
            }
        }
    }
}
