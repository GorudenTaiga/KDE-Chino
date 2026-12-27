import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Tawaran menghafalkan pekerjaan yang baru selesai, supaya bisa diulang dari KRunner tanpa AI.
Rectangle {
    id: card

    property var offer: null  // {id, langkah, ubah} dari bridge
    property var request: null
    property var chosen: []   // nomor tulisan yang boleh berganti isi
    property string problem: ""
    property color textColor: "#cdd6f4"
    property color subtextColor: "#a6adc8"
    property color accentColor: "#74c7ec"
    property color inputBgColor: "#313244"
    signal saved(string name)

    visible: offer !== null
    implicitHeight: body.implicitHeight + 20
    radius: 12
    color: "#313244"
    border.width: 1
    border.color: accentColor
    onOfferChanged: { chosen = []; problem = ""; nameInput.text = "" }

    function toggle(index) {
        chosen = chosen.indexOf(index) < 0 ? chosen.concat([index]) : chosen.filter(i => i !== index)
    }

    function save(text) {
        const name = text.trim()
        if (!name || !offer) return
        const sent = offer
        request("POST", "/hafal/simpan", { id: sent.id, nama: name, ubah: chosen }, function(xhr) {
            if (card.offer !== sent) return
            if (xhr.status === 200) {
                card.offer = null
                card.saved(name)
                return
            }
            try { card.problem = JSON.parse(xhr.responseText).error } catch (e) { card.problem = "Layanan Chino AI tidak menjawab." }
        })
    }

    ColumnLayout {
        id: body
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            Text {
                Layout.fillWidth: true
                text: "Hafalkan pekerjaan ini?"
                color: card.textColor; font.family: "Nunito"; font.pixelSize: 13; font.bold: true
            }
            Text {
                text: "Tidak"
                color: closeArea.containsMouse ? card.textColor : card.subtextColor
                font.family: "Nunito"; font.pixelSize: 12
                MouseArea {
                    id: closeArea
                    anchors.fill: parent; anchors.margins: -6
                    hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: card.offer = null
                }
            }
        }
        Text {
            Layout.fillWidth: true
            text: card.offer ? card.offer.langkah.join("  →  ") : ""
            textFormat: Text.PlainText
            color: card.subtextColor; font.family: "Nunito"; font.pixelSize: 12
            wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight
        }
        Text {
            visible: spots.count > 0
            Layout.fillWidth: true
            text: "Klik tulisan yang ingin bisa kamu ganti setiap kali:"
            color: card.subtextColor; font.family: "Nunito"; font.pixelSize: 12
            wrapMode: Text.Wrap
        }
        Flow {
            visible: spots.count > 0
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                id: spots
                model: card.offer ? card.offer.ubah : []
                Rectangle {
                    id: chip
                    required property var modelData
                    required property int index
                    readonly property bool on: card.chosen.indexOf(index) >= 0
                    width: Math.min(chipLabel.implicitWidth + 16, body.width); height: 24; radius: 6
                    color: on ? card.accentColor : card.inputBgColor
                    border.width: 1; border.color: on ? card.accentColor : card.subtextColor
                    Text {
                        id: chipLabel
                        anchors { verticalCenter: parent.verticalCenter; left: parent.left; right: parent.right; margins: 8 }
                        text: chip.modelData.nilai
                        textFormat: Text.PlainText; elide: Text.ElideRight
                        color: chip.on ? "#11111b" : card.textColor
                        font.family: "Nunito"; font.pixelSize: 12
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: card.toggle(chip.index) }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            TextField {
                id: nameInput
                Layout.fillWidth: true
                implicitHeight: 30
                placeholderText: "Nama, misalnya: siapkan kerja"
                placeholderTextColor: card.subtextColor
                color: card.textColor; font.family: "Nunito"; font.pixelSize: 13
                maximumLength: 40
                background: Rectangle { radius: 8; color: card.inputBgColor; border.width: 1; border.color: nameInput.activeFocus ? card.accentColor : card.subtextColor }
                onAccepted: card.save(text)
            }
            Rectangle {
                implicitWidth: saveLabel.implicitWidth + 24; implicitHeight: 30; radius: 8
                color: card.accentColor; opacity: nameInput.text.trim() ? 1 : 0.5
                Text {
                    id: saveLabel; anchors.centerIn: parent
                    text: "Hafalkan"; color: "#11111b"; font.family: "Nunito"; font.pixelSize: 13; font.bold: true
                }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: card.save(nameInput.text) }
            }
        }
        Text {
            visible: card.problem !== ""
            Layout.fillWidth: true
            text: card.problem; textFormat: Text.PlainText
            color: "#f38ba8"; font.family: "Nunito"; font.pixelSize: 12; wrapMode: Text.Wrap
        }
    }
}
