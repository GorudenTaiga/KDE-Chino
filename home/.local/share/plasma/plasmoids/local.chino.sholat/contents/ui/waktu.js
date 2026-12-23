.pragma library

const NAMES = { imsak: "Imsak", subuh: "Subuh", terbit: "Terbit", dzuhur: "Dzuhur", ashar: "Ashar", maghrib: "Maghrib", isya: "Isya" }
const PRAYERS = ["subuh", "dzuhur", "ashar", "maghrib", "isya"]
const SOON = 10, NOW = 10  // menit sebelum dan sesudah masuk waktu
const NONE = { kind: "none", key: "", name: "", title: "Jadwal belum ada", left: "", minutes: 0 }

function key(day) {
    return day.getFullYear() + "-" + String(day.getMonth() + 1).padStart(2, "0") + "-" + String(day.getDate()).padStart(2, "0")
}

function times(days, day) {
    const found = days ? days[key(day)] : null
    return found && Object.keys(NAMES).every(name => /^\d\d:\d\d$/.test(found[name])) ? found : null
}

function moment(day, time) {
    return new Date(day.getFullYear(), day.getMonth(), day.getDate(), Number(time.slice(0, 2)), Number(time.slice(3)))
}

function clock(time) {
    return time.replace(":", ".")
}

function duration(minutes) {
    const hours = Math.floor(minutes / 60), rest = minutes % 60
    return [hours ? hours + " jam" : "", rest ? rest + " mnt" : ""].filter(part => part).join(" ")
}

// Sholat berikutnya, atau yang baru saja masuk waktu.
function state(days, now) {
    const tomorrow = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1)
    for (const day of [now, tomorrow]) {
        const found = times(days, day)
        if (!found) return NONE
        for (const name of PRAYERS) {
            const minutes = Math.ceil((moment(day, found[name]) - now) / 60000)
            const passed = (now - moment(day, found[name])) / 60000
            if (passed >= 0 && passed < NOW)
                return { kind: "now", key: name, name: NAMES[name], title: "Waktunya " + NAMES[name], left: "", minutes: 0 }
            if (minutes > 0)
                return { kind: minutes <= SOON ? "soon" : "normal", key: name, name: NAMES[name],
                         title: NAMES[name] + " " + clock(found[name]), left: duration(minutes) + " lagi", minutes: minutes }
        }
    }
    return NONE
}

function rows(days, now) {
    const found = times(days, now)
    if (!found) return []
    const next = state(days, now)
    return Object.keys(NAMES).map(name => {
        const passed = moment(now, found[name]) <= now
        const isNext = name === next.key && (!passed || next.kind === "now")
        return { name: NAMES[name], time: clock(found[name]), small: name === "imsak" || name === "terbit",
                 phase: isNext ? "next" : passed ? "past" : "later" }
    })
}

function dateText(day) {
    return ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"][day.getDay()] + ", " + day.getDate() + " "
        + ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"][day.getMonth()]
        + " " + day.getFullYear()
}

function cityText(name) {
    if (!name) return "Pilih kota"
    return name.replace(/^KOTA /, "").toLowerCase().replace(/(^|[\s.(-])(\w)/g, (all, before, letter) => before + letter.toUpperCase())
}
