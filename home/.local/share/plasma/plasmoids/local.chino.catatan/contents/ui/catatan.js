.pragma library

// Isi file menjadi daftar catatan. null jika rusak, supaya tidak ditimpa daftar kosong.
function parse(text) {
    if (!text) return []
    try {
        const list = JSON.parse(text)
        return Array.isArray(list) && list.every(n => n && typeof n.id === "string" && typeof n.text === "string") ? list : null
    } catch (e) { return null }
}

// Catatan yang baru diubah selalu di atas. Yang kosong tidak disimpan.
function put(list, id, text, now) {
    const rest = list.filter(n => n.id !== id)
    return text.trim() ? [{ id: id, text: text, changed: now }].concat(rest) : rest
}

function lines(text) {
    return text.split("\n").map(l => l.trim()).filter(l => l)
}

function title(text) { return lines(text)[0] || "Catatan baru" }
function preview(text) { return lines(text).slice(1).join(" · ") }

function when(changed, now) {
    const d = new Date(changed), days = Math.round((new Date(now).setHours(0, 0, 0, 0) - new Date(changed).setHours(0, 0, 0, 0)) / 86400000)
    const two = n => String(n).padStart(2, "0")
    if (days <= 0) return two(d.getHours()) + "." + two(d.getMinutes())
    if (days === 1) return "Kemarin"
    return d.getDate() + " " + ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"][d.getMonth()]
        + (d.getFullYear() === new Date(now).getFullYear() ? "" : " " + d.getFullYear())
}
