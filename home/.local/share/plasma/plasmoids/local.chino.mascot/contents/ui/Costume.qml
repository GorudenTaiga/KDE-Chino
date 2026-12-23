import QtQuick

// Kostum mana yang dipakai. `base` dan `pickedDay` tersimpan di setelan widget.
QtObject {
    id: root

    enum Style { Fixed, Daily, WorkMode }

    property int style: Costume.Daily
    property int count: 1
    property int base: 0
    property int pickedDay: 0  // hari `base` dipilih; besoknya berganti ke kostum berikutnya
    property int day: 0
    property string workMode: ""

    readonly property var modes: ({ fokus: 3, ngoding: 0, gaming: 5, hemat: 6 })
    readonly property bool working: style === Costume.WorkMode && modes[workMode] !== undefined
    property int picked: -1  // pilihan sendiri selama mode ini saja
    onWorkModeChanged: picked = -1

    readonly property int index: {
        if (working) {
            if (picked >= 0) return wrap(picked)
            const own = wrap(modes[workMode])
            return own === wrap(base) ? wrap(own + 1) : own
        }
        return wrap(base + (style === Costume.Daily ? day - pickedDay : 0))
    }

    signal save(int index, int day)

    function wrap(i) { return ((i % count) + count) % count }

    function choose(i) {
        if (working) picked = wrap(i)
        else save(wrap(i), day)
    }

    function dayOf(seconds) {  // nomor hari menurut jam laptop
        return Math.floor((seconds - new Date(seconds * 1000).getTimezoneOffset() * 60) / 86400)
    }
}
