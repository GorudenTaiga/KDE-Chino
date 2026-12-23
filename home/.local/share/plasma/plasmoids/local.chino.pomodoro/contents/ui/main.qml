import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Qt.labs.platform as Platform
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    readonly property color bgColor: plasmoid.configuration.bgColor || "#ee1e1e2e"
    readonly property color surfaceColor: plasmoid.configuration.surfaceColor || "#cc313244"
    readonly property color borderColor: plasmoid.configuration.borderColor || "#70b4befe"
    readonly property color accentColor: plasmoid.configuration.accentColor || "#b4befe"
    readonly property color textColor: plasmoid.configuration.textColor || "#cdd6f4"
    readonly property color subtextColor: plasmoid.configuration.subtextColor || "#a6adc8"

    property string mode: "focus" // focus | deep | short | long
    property int totalSeconds: (plasmoid.configuration.focusMinutes || 25) * 60
    property int remainingSeconds: totalSeconds
    property bool running: false
    property int completedSessions: 0
    property int focusedSecondsToday: 0
    property string dndCookie: ""
    property string toastText: ""
    readonly property bool scrumEnabled: plasmoid.configuration.scrumEnabled
    readonly property string scrumScript: Platform.StandardPaths.writableLocation(Platform.StandardPaths.HomeLocation).toString().replace("file://", "") + "/.local/bin/scrum-sync.py"

    readonly property color modeColor: mode === "focus" ? root.accentColor : (mode === "deep" ? "#f5c2e7" : "#a6e3a1")
    readonly property real progress: totalSeconds > 0 ? Math.max(0, Math.min(1, 1 - remainingSeconds / totalSeconds)) : 0

    function fmtTime(sec) {
        var m = Math.floor(sec / 60)
        var s = sec % 60
        return (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s
    }

    function publishRpcState() {
        var endEp = running ? (Math.floor(Date.now() / 1000) + remainingSeconds) : 0
        var note = (typeof taskNoteInput !== "undefined" && taskNoteInput && taskNoteInput.text) ? taskNoteInput.text.trim() : ""
        var payload = JSON.stringify({
            running: root.running,
            mode: root.mode,
            remainingSeconds: root.remainingSeconds,
            endEpoch: endEp,
            note: note
        })
        var b64 = Qt.btoa(unescape(encodeURIComponent(payload)))
        execSource.connectSource("python3 -c \"import base64,pathlib; p=pathlib.Path.home()/'.cache/chino-pomodoro-state.json'; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(base64.b64decode('" + b64 + "'))\"")
    }

    function setMode(newMode) {
        stopTimer(false)
        mode = newMode
        if (newMode === "focus") totalSeconds = (plasmoid.configuration.focusMinutes || 25) * 60
        else if (newMode === "deep") totalSeconds = 50 * 60
        else if (newMode === "short") totalSeconds = (plasmoid.configuration.shortBreakMinutes || 5) * 60
        else totalSeconds = (plasmoid.configuration.longBreakMinutes || 15) * 60
        remainingSeconds = totalSeconds
        ringCanvas.requestPaint()
        publishRpcState()
    }

    function setDnd(enable) {
        if (!plasmoid.configuration.autoDnd) return
        if (enable && !dndCookie) {
            execSource.connectSource("qdbus6 org.freedesktop.Notifications /org/freedesktop/Notifications org.kde.Notifications.Inhibit 'Rabbit House Timer' 'Focus session active' 2>/dev/null || true")
        } else if (!enable && dndCookie) {
            var c = dndCookie
            dndCookie = ""
            execSource.connectSource("qdbus6 org.freedesktop.Notifications /org/freedesktop/Notifications org.kde.Notifications.UnInhibit " + c + " 2>/dev/null || true")
        }
    }

    function toggleMusic(play) {
        if (!plasmoid.configuration.autoMusic) return
        execSource.connectSource("playerctl " + (play ? "play" : "pause") + " 2>/dev/null || true")
    }

    function startTimer() {
        if (running) return
        running = true
        if (mode === "focus" || mode === "deep") {
            setDnd(true)
            toggleMusic(true)
        }
        publishRpcState()
    }

    function stopTimer(restoreDnd) {
        running = false
        if (restoreDnd) setDnd(false)
        publishRpcState()
    }

    function toggleRunning() {
        if (running) stopTimer(true)
        else startTimer()
    }

    function resetTimer() {
        stopTimer(true)
        remainingSeconds = totalSeconds
        ringCanvas.requestPaint()
        publishRpcState()
    }

    function finishSession() {
        stopTimer(true)
        if (mode === "focus" || mode === "deep") {
            completedSessions += 1
            toggleMusic(false)
            execSource.connectSource("notify-send -a 'Rabbit House Timer' 'Sesi Fokus Selesai ☕' 'Waktunya istirahat sejenak" + (scrumEnabled ? " atau catat ke Scrum Draft!'" : "!'"))
            setMode((completedSessions % 4 === 0) ? "long" : "short")
        } else {
            execSource.connectSource("notify-send -a 'Rabbit House Timer' 'Istirahat Selesai' 'Siap lanjut fokus lagi!'")
            setMode("focus")
        }
    }

    function logFocusSession() {
        if (scrumEnabled) logToScrumDraft()
        else logToFile()
        toastTimer.restart()
    }

    function logToScrumDraft() {
        var note = taskNoteInput.text.trim() || "Sesi fokus Rabbit House Timer"
        var hrs = Math.max(0.25, Math.round((focusedSecondsToday / 3600) * 4) / 4)
        var payload = JSON.stringify({
            task: note,
            duration: String(hrs),
            status: "DONE",
            openSheet: false,
            tryWebhook: false
        })
        var b64 = Qt.btoa(unescape(encodeURIComponent(payload)))
        execSource.connectSource("python3 '" + scrumScript + "' add '" + b64 + "'")
        toastText = "Disimpan ke Scrum Draft (" + hrs + "j) ✓"
    }

    function logToFile() {
        var note = taskNoteInput.text.trim() || "Sesi fokus Rabbit House Timer"
        var hrs = Math.max(0.25, Math.round((focusedSecondsToday / 3600) * 4) / 4)
        var payload = JSON.stringify({
            ts: new Date().toISOString(),
            task: note,
            duration: String(hrs)
        })
        var b64 = Qt.btoa(unescape(encodeURIComponent(payload)))
        execSource.connectSource("python3 -c \"import base64,pathlib; p=pathlib.Path.home()/'.local/share/chino-pomodoro/focus-log.jsonl'; p.parent.mkdir(parents=True,exist_ok=True); f=p.open('a',encoding='utf-8'); f.write(base64.b64decode('" + b64 + "').decode('utf-8')+'\\n'); f.close()\"")
        toastText = "Tersimpan (" + hrs + "j) ✓"
    }

    Timer {
        interval: 1000
        running: root.running
        repeat: true
        onTriggered: {
            if (root.mode === "focus" || root.mode === "deep") {
                root.focusedSecondsToday += 1
            }
            if (root.remainingSeconds > 1) {
                root.remainingSeconds -= 1
                ringCanvas.requestPaint()
            } else {
                root.remainingSeconds = 0
                ringCanvas.requestPaint()
                root.finishSession()
            }
        }
    }

    Timer {
        id: toastTimer
        interval: 4000
        onTriggered: root.toastText = ""
    }

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            var out = (data["stdout"] || "").trim()
            if (sourceName.indexOf("Notifications.Inhibit") >= 0 && /^\d+$/.test(out)) {
                root.dndCookie = out
            }
            disconnectSource(sourceName)
        }
    }

    Component.onDestruction: setDnd(false)

    compactRepresentation: Item {
        Layout.preferredWidth: pillRow.implicitWidth + 14
        Layout.preferredHeight: 28
        Layout.minimumWidth: 68

        Rectangle {
            anchors { fill: parent; leftMargin: -5; rightMargin: -5 }
            radius: 8
            color: root.textColor
            opacity: hoverArea.containsMouse && !root.expanded ? 0.12 : 0
            Behavior on opacity { NumberAnimation { duration: 120 } }
        }

        RowLayout {
            id: pillRow
            anchors.centerIn: parent
            spacing: 5

            Text {
                text: (root.mode === "focus" || root.mode === "deep") ? "☕" : "🌿"
                font.pixelSize: 13
            }

            Text {
                text: root.fmtTime(root.remainingSeconds)
                color: root.running ? root.modeColor : root.textColor
                font.family: "JetBrainsMono Nerd Font"
                font.pixelSize: 12
                font.bold: true
            }
        }

        MouseArea {
            id: hoverArea
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton
            cursorShape: Qt.PointingHandCursor
            onClicked: function(mouse) {
                if (mouse.button === Qt.MiddleButton) root.toggleRunning()
                else root.expanded = !root.expanded
            }
        }
    }

    fullRepresentation: Rectangle {
        Layout.preferredWidth: 340
        Layout.preferredHeight: 440
        Layout.minimumWidth: 310
        Layout.minimumHeight: 400
        radius: 12
        color: root.bgColor

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 10

            // Header
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "☕ Rabbit House Timer"
                    color: root.textColor
                    font.family: "Nunito"
                    font.pixelSize: 14
                    font.bold: true
                    Layout.fillWidth: true
                }
                Rectangle {
                    radius: 8; color: root.surfaceColor
                    implicitWidth: sessTxt.implicitWidth + 12; implicitHeight: 22
                    Text {
                        id: sessTxt; anchors.centerIn: parent
                        text: root.completedSessions + " sesi · " + Math.round(root.focusedSecondsToday / 60) + "m"
                        color: root.modeColor; font.family: "JetBrainsMono Nerd Font"; font.pixelSize: 12; font.bold: true
                    }
                }
            }

            // Mode selector
            RowLayout {
                Layout.fillWidth: true
                spacing: 5
                Repeater {
                    model: [
                        { id: "focus", label: "Fokus 25" },
                        { id: "deep", label: "Deep 50" },
                        { id: "short", label: "Break 5" },
                        { id: "long", label: "Break 15" }
                    ]
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        height: 26
                        radius: 8
                        readonly property bool active: root.mode === modelData.id
                        color: active ? Qt.rgba(root.modeColor.r, root.modeColor.g, root.modeColor.b, 0.25) : root.surfaceColor
                        border.width: 1
                        border.color: active ? root.modeColor : "#33585b70"
                        Text {
                            anchors.centerIn: parent
                            text: modelData.label
                            color: active ? root.modeColor : root.subtextColor
                            font.family: "Nunito"
                            font.pixelSize: 12
                            font.bold: active
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.setMode(modelData.id)
                        }
                    }
                }
            }

            // Progress ring + countdown
            Item {
                Layout.alignment: Qt.AlignHCenter
                width: 152
                height: 152

                Canvas {
                    id: ringCanvas
                    anchors.fill: parent
                    onPaint: {
                        var ctx = getContext("2d")
                        ctx.reset()
                        var cx = width / 2
                        var cy = height / 2
                        var r = 64
                        ctx.lineWidth = 8
                        ctx.lineCap = "round"

                        ctx.beginPath()
                        ctx.arc(cx, cy, r, 0, Math.PI * 2)
                        ctx.strokeStyle = "#33585b70"
                        ctx.stroke()

                        if (root.progress > 0) {
                            ctx.beginPath()
                            ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + root.progress * Math.PI * 2)
                            ctx.strokeStyle = root.modeColor.toString()
                            ctx.stroke()
                        }
                    }
                    Connections {
                        target: root
                        function onModeColorChanged() { ringCanvas.requestPaint() }
                    }
                }

                ColumnLayout {
                    anchors.centerIn: parent
                    spacing: 2
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: root.fmtTime(root.remainingSeconds)
                        color: root.textColor
                        font.family: "JetBrainsMono Nerd Font"
                        font.pixelSize: 28
                        font.bold: true
                    }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: root.running ? "Fokus berjalan…" : "Siap"
                        color: root.subtextColor
                        font.family: "Nunito"
                        font.pixelSize: 12
                    }
                }
            }

            // Controls
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 8

                Rectangle {
                    width: 110; height: 34; radius: 8
                    color: root.modeColor
                    Text {
                        anchors.centerIn: parent
                        text: root.running ? "⏸ Pause" : "▶ Mulai"
                        color: "#11111b"
                        font.family: "Nunito"
                        font.pixelSize: 13
                        font.bold: true
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.toggleRunning()
                    }
                }

                Rectangle {
                    width: 72; height: 34; radius: 8
                    color: root.surfaceColor; border.width: 1; border.color: "#44585b70"
                    Text {
                        anchors.centerIn: parent
                        text: "↺ Reset"
                        color: root.textColor
                        font.family: "Nunito"
                        font.pixelSize: 12
                        font.bold: true
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.resetTimer()
                    }
                }
            }

            // Toggles: DND & Music
            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                Rectangle {
                    Layout.fillWidth: true; height: 26; radius: 8
                    color: plasmoid.configuration.autoDnd ? "#28a6e3a1" : root.surfaceColor
                    border.width: 1; border.color: plasmoid.configuration.autoDnd ? "#66a6e3a1" : "#33585b70"
                    Text {
                        anchors.centerIn: parent
                        text: "🔕 Auto DND: " + (plasmoid.configuration.autoDnd ? "ON" : "OFF")
                        color: plasmoid.configuration.autoDnd ? "#a6e3a1" : root.subtextColor
                        font.family: "Nunito"; font.pixelSize: 12; font.bold: true
                    }
                    MouseArea {
                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                        onClicked: plasmoid.configuration.autoDnd = !plasmoid.configuration.autoDnd
                    }
                }

                Rectangle {
                    Layout.fillWidth: true; height: 26; radius: 8
                    color: plasmoid.configuration.autoMusic ? "#2874c7ec" : root.surfaceColor
                    border.width: 1; border.color: plasmoid.configuration.autoMusic ? "#6674c7ec" : "#33585b70"
                    Text {
                        anchors.centerIn: parent
                        text: "🎵 Auto Musik: " + (plasmoid.configuration.autoMusic ? "ON" : "OFF")
                        color: plasmoid.configuration.autoMusic ? "#74c7ec" : root.subtextColor
                        font.family: "Nunito"; font.pixelSize: 12; font.bold: true
                    }
                    MouseArea {
                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                        onClicked: plasmoid.configuration.autoMusic = !plasmoid.configuration.autoMusic
                    }
                }
            }

            // Quick Focus Session Logger
            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                TextField {
                    id: taskNoteInput
                    Layout.fillWidth: true
                    height: 32
                    placeholderText: root.scrumEnabled ? "Catatan fokus untuk Scrum Draft..." : "Catatan sesi fokus..."
                    placeholderTextColor: "#6c7086"
                    color: root.textColor
                    font.family: "Nunito"; font.pixelSize: 12
                    background: Rectangle {
                        radius: 8; color: root.surfaceColor
                        border.width: 1; border.color: taskNoteInput.activeFocus ? root.modeColor : "#33585b70"
                    }
                }

                Rectangle {
                    height: 32; radius: 8; implicitWidth: logTxt.implicitWidth + 14
                    color: root.surfaceColor; border.width: 1; border.color: root.accentColor
                    Text {
                        id: logTxt; anchors.centerIn: parent; text: root.scrumEnabled ? "+ Scrum" : "+ Catat"
                        color: root.accentColor; font.family: "Nunito"; font.pixelSize: 12; font.bold: true
                    }
                    MouseArea {
                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                        onClicked: root.logFocusSession()
                    }
                }
            }

            Text {
                visible: root.toastText !== ""
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                text: root.toastText
                color: "#a6e3a1"
                font.family: "Nunito"
                font.pixelSize: 12
            }
        }
    }
}
