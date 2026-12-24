import QtQuick
import QtCore
import "catatan.js" as Catatan

// Daftar catatan di file sendiri, bukan di pengaturan panel: tetap ada walau widget atau susunan panel diganti.
// Settings menulis ke file sementara lalu menukarnya, jadi laptop yang mati mendadak tidak merusak file lama.
Item {
    id: store

    property url location: StandardPaths.writableLocation(StandardPaths.GenericDataLocation) + "/chino/catatan.ini"
    property var notes: []
    property bool broken: false
    property var removed: null  // catatan yang terakhir dihapus, untuk diurungkan

    Settings {
        id: file
        location: store.location
    }

    function load() {
        file.sync()
        const list = Catatan.parse(file.value("catatan", ""))
        broken = list === null
        notes = list || []
    }

    function save(list) {
        if (broken) return
        notes = list
        file.setValue("catatan", JSON.stringify(list))
        file.sync()
    }

    function put(id, text) {
        const old = notes.find(n => n.id === id)
        if (old ? old.text !== text : text.trim()) save(Catatan.put(notes, id, text, Date.now()))
    }

    function remove(id) {
        removed = notes.find(n => n.id === id) || null
        save(notes.filter(n => n.id !== id))
    }

    function restore() {
        if (removed) save([removed].concat(notes.filter(n => n.id !== removed.id)).sort((a, b) => b.changed - a.changed))
        removed = null
    }

    Component.onCompleted: load()
}
