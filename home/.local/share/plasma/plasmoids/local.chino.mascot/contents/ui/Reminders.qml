import QtQuick

// Kabar dari chino-watch: `text` untuk balon, `notify` jika desktop sedang tertutup jendela.
Item {
    id: root

    property string runtimeDir
    property string cacheDir
    property bool active: true
    property bool covered: false
    property bool primary: true  // hanya satu layar yang mengirim notifikasi
    property bool remindRam: true
    property bool remindBackup: true
    property int breakMinutes: 90  // 0: mati

    // Fokus dan Gaming: maskot diam, kecuali RAM menipis.
    readonly property bool quiet: mode === "fokus" || mode === "gaming"
    readonly property string kind: ram.open ? "ram" : pause.open && !quiet && !timerRunning ? "break" : backup.open && !quiet ? "backup" : ""
    readonly property string text: kind === "ram" ? ram.text : kind === "break" ? pause.text : kind === "backup" ? backup.text : ""

    property string mode: ""
    property bool timerRunning: false

    readonly property int ramGap: 15 * 60
    readonly property int breakGap: 30
    readonly property int backupGap: 24 * 3600

    signal notify(string kind, string text)

    QtObject {
        id: ram
        property bool open: false
        property bool told: false
        property string text: ""
        property real since: -Infinity
    }
    QtObject {
        id: pause
        property bool open: false
        property int told: -1  // -1: belum, 0: pada batasnya, 1: tiga puluh menit kemudian, dan seterusnya
        property string text: ""
    }
    QtObject {
        id: backup
        property bool open: false
        property string text: ""
        property real dismissed: -Infinity
    }
    property real now: 0

    function reset() {
        ram.open = ram.told = pause.open = backup.open = false
        ram.since = backup.dismissed = -Infinity
        pause.told = -1
        mode = ""
        timerRunning = false
    }

    function dismiss() {
        if (kind === "ram") ram.open = false
        else if (kind === "break") pause.open = false
        else if (kind === "backup") { backup.open = false; backup.dismissed = now }
    }

    function tell(kind, text) {
        if (covered && primary) notify(kind, text)
    }

    function update(news, workMode, pomodoro, seconds) {
        const part = (name, type) => news && typeof news[name] === type && news[name] !== null ? news[name] : null
        now = seconds
        mode = workMode
        timerRunning = !!pomodoro && pomodoro.running === true && pomodoro.endEpoch > now - 60

        const memory = part("ram", "object")
        const low = remindRam && !!memory && memory.low === true && typeof memory.text === "string"
        if (!low) {
            ram.open = ram.told = false
        } else if (!ram.told && now - ram.since >= ramGap) {
            ram.text = memory.text + " Coba tutup yang tidak dipakai, ya."
            ram.open = ram.told = true
            ram.since = now
            tell("ram", ram.text)
        }

        const minutes = part("activeMinutes", "number") || 0
        if (breakMinutes <= 0 || minutes < breakMinutes) {
            pause.open = false
            pause.told = -1
        } else if (!quiet && !timerRunning) {
            const step = Math.floor((minutes - breakMinutes) / breakGap)
            if (step > pause.told) {
                pause.text = "Sudah " + minutes + " menit di depan laptop. Istirahat 5 menit dulu, yuk ☕"
                pause.open = true
                pause.told = step
                tell("break", pause.text)
            }
        }

        const saved = part("backup", "object")
        if (remindBackup && !!saved && saved.bad === true && typeof saved.text === "string") {
            backup.text = saved.text
            backup.open = now - backup.dismissed >= backupGap
        } else {
            backup.open = false
            backup.dismissed = -Infinity
        }
    }

    function read(path) {
        const request = new XMLHttpRequest()
        try {
            request.open("GET", "file://" + path, false)
            request.send()
            return request.responseText || ""
        } catch (e) {
            return ""
        }
    }

    function parse(text) {
        try { return JSON.parse(text) } catch (e) { return null }
    }

    Timer {
        interval: 15000
        running: root.active
        repeat: true
        triggeredOnStart: true
        onTriggered: root.update(root.parse(root.read(root.runtimeDir + "/chino/kabar.json")),
                                 root.read(root.runtimeDir + "/chino/mode").trim(),
                                 root.parse(root.read(root.cacheDir + "/chino-pomodoro-state.json")), Date.now() / 1000)
    }
}
