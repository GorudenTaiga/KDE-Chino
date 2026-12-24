import QtQuick
import QtQuick.Layouts
import org.kde.ksysguard.sensors as Sensors
import "suhu.js" as Suhu

RowLayout {
    id: row

    required property var modelData
    required property bool live
    required property color textColor
    required property color subtextColor
    required property var tint  // fungsi: tingkat panas -> warna
    readonly property int level: modelData.fan ? 0 : Suhu.level(sensor.value || 0, modelData.warm, modelData.hot)

    spacing: 10

    Sensors.Sensor {
        id: sensor
        sensorId: row.modelData.id
        enabled: row.live
        updateRateLimit: 1000
    }

    Text {
        Layout.preferredWidth: 74
        text: row.modelData.name
        color: row.textColor
        font.family: "Nunito"
        font.pixelSize: 13
        font.bold: true
    }
    Item {
        Layout.fillWidth: true
        implicitHeight: 6
        Rectangle {
            visible: !row.modelData.fan
            anchors.fill: parent
            radius: 3
            color: Qt.alpha(row.subtextColor, 0.2)
            Rectangle {
                height: parent.height
                width: parent.width * Math.max(0, Math.min(1, (sensor.value || 0) / 100))
                radius: 3
                color: row.tint(row.level)
            }
        }
    }
    Text {
        Layout.preferredWidth: 70
        horizontalAlignment: Text.AlignRight
        text: Suhu.text(sensor.value, row.modelData.fan)
        color: row.level ? row.tint(row.level) : row.textColor
        font.family: "JetBrainsMono Nerd Font"
        font.pixelSize: 13
        font.bold: true
    }
}
