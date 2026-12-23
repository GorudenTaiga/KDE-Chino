import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Kecerahan satu layar.
RowLayout {
    id: row

    required property string label
    required property color labelColor
    required property color textColor
    property alias from: slider.from
    property int level: 0  // hanya dibaca: menulisnya di sini memutus ikatan dari pemiliknya

    signal chosen(int level)

    spacing: 6

    Text {
        text: row.label
        color: row.labelColor
        font.family: "JetBrainsMono Nerd Font"
        font.pixelSize: 12
        Layout.preferredWidth: 42
    }
    Slider {
        id: slider
        objectName: "slider"
        Layout.fillWidth: true
        to: 100
        stepSize: 5
        wheelEnabled: true
        Kirigami.StyleHints.tickMarkStepSize: -1  // tanpa garis-garis kecil
        value: row.level
        onMoved: send.restart()
        onPressedChanged: if (!pressed && send.running) send.restart()
    }
    Text {
        text: Math.round(slider.value) + "%"
        color: row.textColor
        font.family: "JetBrainsMono Nerd Font"
        font.pixelSize: 12
        Layout.preferredWidth: 34
        horizontalAlignment: Text.AlignRight
    }

    // Roda mouse tidak punya "dilepas", jadi dikirim setelah berhenti bergerak.
    Timer {
        id: send
        interval: 250
        onTriggered: slider.pressed ? restart() : row.chosen(Math.round(slider.value))
    }
}
