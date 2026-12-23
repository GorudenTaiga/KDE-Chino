import QtQuick
import org.kde.plasma.plasma5support as P5Support

// Menjalankan devdock-helper.py. Setiap klik dijalankan, walaupun perintah yang sama belum selesai.
P5Support.DataSource {
    id: runner

    property string helperPath
    property int busyCount: 0
    readonly property bool busy: busyCount > 0

    property int serial: 0
    property int lastAction: 0
    property var running: ({})

    signal reply(var data)

    engine: "executable"
    connectedSources: []

    function run(args, poll) {
        var cmd = "python3 '" + helperPath.replace(/'/g, "'\\''") + "' " + args
        if (poll && running[cmd]) return
        serial++
        if (!poll) {
            // Plasma mengabaikan perintah yang teksnya sama dengan yang sedang berjalan.
            cmd += " #" + serial
            lastAction = serial
            busyCount++
        }
        running[cmd] = { serial: serial, poll: !!poll }
        connectSource(cmd)
    }

    onNewData: function(cmd, data) {
        var started = running[cmd]
        delete running[cmd]
        disconnectSource(cmd)
        if (!started) return
        if (!started.poll) busyCount--
        else if (started.serial < lastAction) return  // dibaca sebelum klik terakhir
        try {
            var parsed = JSON.parse((data["stdout"] || "").trim())
        } catch (e) {
            return
        }
        reply(parsed)
    }
}
