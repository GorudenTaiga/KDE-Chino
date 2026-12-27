import QtQuick
import org.kde.plasma.plasma5support as P5Support

// Permintaan ke chino-ai-agent.service, dipakai widget dan halaman pengaturannya.
Item {
    id: root

    property string url: "http://127.0.0.1:18789"
    // Token dibaca ulang setelah 401, jadi widget tetap jalan walaupun token diganti.
    property string token: ""
    property var waiting: []

    function refreshToken(callback) {
        waiting.push(callback)
        tokenSource.connectSource("cat \"$HOME/.config/chino/bridge-token\"")
    }

    function request(method, path, body, onDone, onProgress) {
        function attempt(isRetry) {
            var xhr = new XMLHttpRequest()
            xhr.open(method, root.url + path, true)
            xhr.setRequestHeader("X-Chino-Token", root.token)
            if (body !== null) xhr.setRequestHeader("Content-Type", "application/json")
            xhr.onreadystatechange = function() {
                if (xhr.readyState === 3 && xhr.status === 200 && onProgress) onProgress(xhr)
                if (xhr.readyState !== 4) return
                if (xhr.status === 401 && !isRetry) {
                    root.refreshToken(function() { attempt(true) })
                } else {
                    onDone(xhr)
                }
            }
            if (body !== null) xhr.send(JSON.stringify(body))
            else xhr.send()
        }
        if (root.token) attempt(false)
        else refreshToken(function() { attempt(true) })
    }

    P5Support.DataSource {
        id: tokenSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            disconnectSource(sourceName)
            root.token = (data["stdout"] || "").trim()
            var callbacks = root.waiting
            root.waiting = []
            for (var i = 0; i < callbacks.length; i++) callbacks[i]()
        }
    }
}
