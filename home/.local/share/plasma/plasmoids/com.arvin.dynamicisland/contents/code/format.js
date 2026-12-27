// Stateless media-text formatting. Extracted from main.qml (Phase 2).
// Pure: no access to widget state, so it stays trivially testable and reactive
// bindings in QML are unaffected by moving it here.

function formatMediaText(text) {
    if (!text) return ""

    var cleanText = text.toString().trim()

    // Enhanced media formatting with masculine symbols
    if (cleanText.includes(" - ") && !cleanText.includes("♫") && !cleanText.includes("♪")) {
        return "♫ " + cleanText
    }

    if (cleanText.includes("♫") || cleanText.includes("♪")) {
        return cleanText
    }

    return cleanText.toUpperCase()
}

// AI yang sedang mengendalikan browser (chino-kontrol)
function controlText(control) {
    if (control.keadaan === "dijeda") return "AI dihentikan"
    if (control.keadaan === "menunggu") return control.ai + " menunggu izinmu"
    return control.ai + (control.aksi ? " · " + control.aksi : " memakai browser")
}

function recordText(seconds) {
    function two(n) { return (n < 10 ? "0" : "") + n }
    var hours = Math.floor(seconds / 3600)
    return "Merekam " + (hours ? hours + ":" : "") + two(Math.floor(seconds / 60) % 60) + ":" + two(seconds % 60)
}

function pomodoroText(mode, seconds, note) {
    function two(n) { return (n < 10 ? "0" : "") + n }
    var mm = two(Math.floor(seconds / 60))
    var ss = two(seconds % 60)
    var prefix = (mode === "short" || mode === "long") ? "Istirahat" : (mode === "deep" ? "Deep" : "Fokus")
    var tail = note ? (" · " + String(note).slice(0, 18)) : ""
    return prefix + " " + mm + ":" + ss + tail
}
