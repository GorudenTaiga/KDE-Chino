import QtQuick 2.15
import Qt.labs.platform 1.1 as Platform
import org.kde.plasma.private.mpris as Mpris
import "../code/format.js" as Format

// Polls the four JSON caches + MPRIS and writes them onto `islandRoot`. Extracted
// from main.qml (Phase 2). Owns the filePoller tick, the MPRIS backup poll, and the
// MPRIS signal Connections; all ingestion lands on the root's shared fields so the
// root's binding graphs stay reactive.
Item {
    id: poller

    property var islandRoot
    property var mprisModel
    property string homeDirectory: ""

    readonly property string runtimeDir: String(Platform.StandardPaths.writableLocation(Platform.StandardPaths.RuntimeLocation)).replace("file://", "")
    readonly property string diDir: runtimeDir + "/chino/di"
    readonly property string sysJsonFile: diDir + "/dynamic-island-sys.json"
    readonly property string mediaJsonFile: diDir + "/dynamic-island-media.json"
    readonly property string installJsonFile: diDir + "/dynamic-island-install.json"
    readonly property string llmJsonFile: diDir + "/dynamic-island-llm.json"
    readonly property string pomodoroJsonFile: homeDirectory + "/.cache/chino-pomodoro-state.json"
    readonly property string sholatJsonFile: homeDirectory + "/.local/share/chino/sholat.json"

    readonly property string recordFile: runtimeDir + "/chino/rekam.json"
    property var cachedSholatData: null
    property var lastRaw: ({})
    property int slowTick: 0

    function pollRecording() {
        var xhr = new XMLHttpRequest()
        xhr.open("GET", "file://" + recordFile, true)
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== 4)
                return
            var raw = (xhr.responseText || "").trim()
            if (raw === poller.lastRaw["rec"] && islandRoot.recordSeconds < 0)
                return
            poller.lastRaw["rec"] = raw
            var now = Date.now() / 1000, o = null
            try { if (raw) o = JSON.parse(raw) } catch (e) { }
            // Tanpa denyut baru berarti perekamnya mati mendadak.
            var alive = o && now - o.denyut < 10 && o.mulai > 0
            islandRoot.recordSeconds = alive ? Math.max(0, Math.floor(now - o.mulai)) : -1
        }
        xhr.send()
    }

    function pollControl() {
        var xhr = new XMLHttpRequest()
        xhr.open("GET", "file://" + recordFile.replace("rekam.json", "kontrol.json"), true)
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== 4)
                return
            var raw = (xhr.responseText || "").trim()
            if (raw === poller.lastRaw["ctrl"])
                return
            poller.lastRaw["ctrl"] = raw
            var o = null
            try { if (raw) o = JSON.parse(raw) } catch (e) { }
            var alive = o && (o.keadaan === "dijeda" || Date.now() / 1000 - o.denyut < 10)
            islandRoot.controlState = alive ? String(o.keadaan) : ""
            islandRoot.controlLabel = alive ? Format.controlText(o) : ""
        }
        xhr.send()
    }

    function pollTunnel() {
        var xhr = new XMLHttpRequest()
        xhr.open("GET", "file://" + recordFile.replace("rekam.json", "tunnel.json"), true)
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== 4)
                return
            var raw = (xhr.responseText || "").trim()
            if (raw === poller.lastRaw["tunnel"])
                return
            poller.lastRaw["tunnel"] = raw
            var o = null
            try { if (raw) o = JSON.parse(raw) } catch (e) { }
            var alive = !!(o && o.active && o.port > 0)
            islandRoot.tunnelPort = alive ? Number(o.port) : 0
        }
        xhr.send()
    }

    function pollBackup() {
        var xhr = new XMLHttpRequest()
        xhr.open("GET", "file://" + recordFile.replace("rekam.json", "backup.json"), true)
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== 4)
                return
            var raw = (xhr.responseText || "").trim()
            if (raw === poller.lastRaw["backup"])
                return
            poller.lastRaw["backup"] = raw
            var o = null
            try { if (raw) o = JSON.parse(raw) } catch (e) { }
            var alive = !!(o && o.active && (Date.now() / 1000 - Number(o.started || 0)) < 7200)
            islandRoot.backupTarget = alive ? String(o.target || "Lokal") : ""
        }
        xhr.send()
    }

    function pollPomodoro() {
        var xhr = new XMLHttpRequest()
        xhr.open("GET", "file://" + pomodoroJsonFile, true)
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== 4)
                return
            var raw = (xhr.responseText || "").trim()
            if (raw === poller.lastRaw["pomodoro"] && islandRoot.pomodoroSeconds < 0)
                return
            poller.lastRaw["pomodoro"] = raw
            var o = null
            try { if (raw) o = JSON.parse(raw) } catch (e) { }
            var nowSec = Date.now() / 1000
            var endEpoch = o ? Number(o.endEpoch || 0) : 0
            var active = !!(o && o.running === true && endEpoch > nowSec)
            islandRoot.pomodoroMode = active ? String(o.mode || "focus") : ""
            islandRoot.pomodoroSeconds = active ? Math.max(0, Math.floor(endEpoch - nowSec)) : -1
            islandRoot.pomodoroNote = active ? String(o.note || "") : ""
        }
        xhr.send()
    }

    function updateSholatCountdown(data) {
        if (!islandRoot)
            return
        if (!data || !data.days) {
            islandRoot.sholatSoonText = ""
            return
        }
        var now = new Date()
        var yyyy = now.getFullYear()
        var mm = (now.getMonth() + 1 < 10 ? "0" : "") + (now.getMonth() + 1)
        var dd = (now.getDate() < 10 ? "0" : "") + now.getDate()
        var day = data.days[yyyy + "-" + mm + "-" + dd]
        if (!day) {
            islandRoot.sholatSoonText = ""
            return
        }
        var names = ["subuh", "dzuhur", "ashar", "maghrib", "isya"]
        var labels = { subuh: "Subuh", dzuhur: "Dzuhur", ashar: "Ashar", maghrib: "Maghrib", isya: "Isya" }
        var nowMs = now.getTime()
        var bestDiff = 9999999
        var bestName = ""
        for (var i = 0; i < names.length; i++) {
            var key = names[i]
            var raw = String(day[key] || "")
            var parts = raw.split(":")
            if (parts.length !== 2)
                continue
            var target = new Date(now.getFullYear(), now.getMonth(), now.getDate(), Number(parts[0]), Number(parts[1]), 0)
            var diffMs = target.getTime() - nowMs
            if (diffMs > 0 && diffMs <= 15 * 60 * 1000 && diffMs < bestDiff) {
                bestDiff = diffMs
                bestName = labels[key]
            }
        }
        islandRoot.sholatSoonText = bestName ? (bestName + " dlm " + Math.max(1, Math.ceil(bestDiff / 60000)) + "m") : ""
    }

    function pollSholat() {
        if (!cachedSholatData || slowTick % 40 === 0) {
            readJsonFile(sholatJsonFile, function (o) {
                poller.cachedSholatData = o
                poller.updateSholatCountdown(o)
            })
        } else if (slowTick % 10 === 0) {
            updateSholatCountdown(cachedSholatData)
        }
    }

    function readJsonFile(path, assignFn) {
        var xhr = new XMLHttpRequest()
        xhr.open("GET", "file://" + path, true)
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== 4)
                return
            if (!(xhr.status === 200 || xhr.status === 0))
                return
            var raw = (xhr.responseText || "").trim()
            if (!raw || raw === poller.lastRaw[path])
                return
            poller.lastRaw[path] = raw
            try {
                assignFn(JSON.parse(raw))
            } catch (e) { }
        }
        xhr.send()
    }

    function updatePillLlmDisplay(o) {
        if (!islandRoot)
            return
        if (!o) {
            islandRoot.pillLlmModel = ""
            islandRoot.pillLlmPhase = "idle"
            islandRoot.pillLlmTps = 0
            return
        }
        var model = String(o.model || "")
        var phase = String(o.phase || "idle")
        var tps = Number(o.tokens_per_second || 0)
        islandRoot.pillLlmModel = model

        if (phase === "idle") {
            islandRoot.pillLlmPhase = "idle"
            islandRoot.pillLlmTps = 0
            return
        }

        islandRoot.pillLlmPhase = "processing"
        // Only move the displayed rate when it changes meaningfully
        if (tps > 0) {
            if (islandRoot.pillLlmTps <= 0 || Math.abs(tps - islandRoot.pillLlmTps) >= 1.5)
                islandRoot.pillLlmTps = Math.round(tps * 10) / 10
        } else {
            islandRoot.pillLlmTps = 0
        }
    }

    function syncMprisPlayer() {
        if (!islandRoot)
            return
        var player = mprisModel ? mprisModel.currentPlayer : null
        if (!player) {
            if (islandRoot.activePlayer !== "") {
                islandRoot.activePlayer = ""
                islandRoot.playerIdentity = ""
                islandRoot.playerPid = 0
                islandRoot.mediaText = ""
            }
            return
        }

        // Paused / stopped → leave media mode until playback resumes
        if (player.playbackStatus !== Mpris.PlaybackStatus.Playing) {
            if (islandRoot.activePlayer !== "" || islandRoot.mediaText !== "") {
                islandRoot.activePlayer = ""
                islandRoot.playerIdentity = ""
                islandRoot.playerPid = 0
                islandRoot.mediaText = ""
            }
            if (islandRoot.mediaData && islandRoot.mediaData.playing === true)
                islandRoot.mediaData = Object.assign({}, islandRoot.mediaData, { playing: false })
            if (islandRoot.userSticky === "media")
                islandRoot.userSticky = ""
            return
        }

        var artist = player.artist || ""
        var title = player.track || ""
        if (!title)
            return

        islandRoot.activePlayer = player.desktopEntry || player.identity || "media"
        islandRoot.playerIdentity = player.identity || ""
        islandRoot.playerPid = player.kdePid || 0
        var mediaInfo = artist ? (artist + " - " + title) : title
        var formattedInfo = Format.formatMediaText(mediaInfo)
        if (formattedInfo !== islandRoot.mediaText)
            islandRoot.mediaText = formattedInfo
    }

    readonly property int llmTimeoutMs: 10000

    function applyLlmSample(o) {
        islandRoot.llmData = o || ({})
        updatePillLlmDisplay(o)
        if (islandRoot.userSticky === "llm" && !islandRoot.llmModeActive)
            islandRoot.userSticky = ""
    }

    function pollLlm() {
        // Expire even when the file disappears or parsing fails after a good read.
        var last = islandRoot.llmData.updated_ms || 0
        var age = Date.now() - last
        if (last && (age < 0 || age >= llmTimeoutMs))
            applyLlmSample(null)

        readJsonFile(llmJsonFile, function (o) {
            if (!islandRoot || !o || typeof o.updated_ms !== "number")
                return
            var sampleAge = Date.now() - o.updated_ms
            if (sampleAge >= 0 && sampleAge < llmTimeoutMs &&
                    o.updated_ms > (islandRoot.llmData.updated_ms || 0))
                applyLlmSample(o)
        })
    }

    function readJsonCaches() {
        if (!islandRoot)
            return
        readJsonFile(sysJsonFile, function (o) { islandRoot.sysData = o })
        readJsonFile(mediaJsonFile, function (o) {
            // Do not let stale cache flip playing=true over a live paused MPRIS player
            var live = mprisModel ? mprisModel.currentPlayer : null
            if (live && live.playbackStatus !== Mpris.PlaybackStatus.Playing && o)
                o = Object.assign({}, o, { playing: false })
            islandRoot.mediaData = o
            // Only feed pill from cache while actively playing and MPRIS quiet
            if (o && o.playing && o.title && islandRoot.activePlayer === "" && !live)
                islandRoot.mediaText = o.title + (o.artist ? (" - " + o.artist) : "")
            if (!o || !o.playing) {
                if (islandRoot.activePlayer === "" && islandRoot.mediaText !== "")
                    islandRoot.mediaText = ""
                if (islandRoot.userSticky === "media")
                    islandRoot.userSticky = ""
            }
        })
        readJsonFile(installJsonFile, function (o) {
            islandRoot.installData = o
            if (islandRoot.userSticky === "install" && !islandRoot.installModeActive)
                islandRoot.userSticky = ""
        })
        pollLlm()
        pollRecording()
        pollControl()
        pollTunnel()
        pollBackup()
        pollPomodoro()
        pollSholat()
        slowTick = (slowTick + 1) % 10000
        if (islandRoot.userSticky === "media" && !islandRoot.mediaModeActive)
            islandRoot.userSticky = ""
    }

    // Single file poller for the JSON caches + media-cache fallback
    Timer {
        id: filePoller
        interval: 1500
        running: true
        repeat: true
        onTriggered: poller.readJsonCaches()
    }

    // Backup poll — nested MPRIS property signals are easy to miss
    Timer {
        interval: 2500
        running: true
        repeat: true
        onTriggered: poller.syncMprisPlayer()
    }

    Connections {
        target: poller.mprisModel
        function onCurrentPlayerChanged() {
            poller.syncMprisPlayer()
        }
    }

    Connections {
        target: poller.mprisModel ? poller.mprisModel.currentPlayer : null
        enabled: poller.mprisModel !== null && poller.mprisModel.currentPlayer !== null
        function onTrackChanged() { poller.syncMprisPlayer() }
        function onArtistChanged() { poller.syncMprisPlayer() }
        function onPlaybackStatusChanged() { poller.syncMprisPlayer() }
        function onIdentityChanged() { poller.syncMprisPlayer() }
        function onDesktopEntryChanged() { poller.syncMprisPlayer() }
    }
}
