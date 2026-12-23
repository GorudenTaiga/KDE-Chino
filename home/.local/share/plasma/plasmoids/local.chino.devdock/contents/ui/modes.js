.pragma library

const LIST = [
    { id: "biasa", label: "Biasa", tint: "#74c7ec", text: "Semua mengikuti pengaturan Anda sendiri." },
    { id: "fokus", label: "Fokus", tint: "#b4befe", text: "Notifikasi ditahan dan maskot diam." },
    { id: "ngoding", label: "Ngoding", tint: "#a6e3a1", text: "Container dev-env pilihan Anda dinyalakan." },
    { id: "gaming", label: "Gaming", tint: "#f38ba8", text: "Tenaga penuh, notifikasi ditahan, container dan model AI berhenti." },
    { id: "hemat", label: "Hemat", tint: "#94e2d5", text: "Hemat daya, layar laptop 60 Hz, container dan model AI berhenti." }
]

function find(id) {
    return LIST.find(m => m.id === id) || LIST[0]
}

function panelText(mode, running) {
    const label = find(mode).id === "biasa" ? "" : " · " + find(mode).label
    return "Dev" + (running > 0 ? " " + running : "") + label
}
