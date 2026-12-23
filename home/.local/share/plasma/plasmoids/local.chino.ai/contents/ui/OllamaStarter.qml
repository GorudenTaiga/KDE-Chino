import QtQuick

// Ollama sengaja mati saat tidak dipakai. Dinyalakan hanya jika memang itu yang dipilih.
QtObject {
    id: root

    property string provider
    property var request    // function(method, path, body, onDone)
    property string status: ""
    property int serial: 0
    signal finished()

    function start() {
        var mine = ++root.serial
        root.status = ""
        if (root.provider !== "ollama") return
        root.status = "Menyalakan Ollama..."
        root.request("POST", "/ollama/start", {}, function(xhr) {
            // Popup dibuka lagi atau provider diganti sebelum jawaban ini datang.
            if (mine !== root.serial) return
            root.status = ""
            if (xhr.status === 200) {
                try { root.status = JSON.parse(xhr.responseText).error || "" } catch (e) {}
            }
            root.finished()
        })
    }
}
