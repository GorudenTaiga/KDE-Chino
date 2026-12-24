.pragma library

// Suhu GPU dari sensor Acer, bukan dari NVIDIA: bertanya ke kartunya akan mencegahnya tidur saat memakai baterai.
const KINDS = [
    { name: "CPU", match: /^cpu\/all\/maximumTemperature$/, warm: 85, hot: 95 },
    { name: "GPU", match: /^lmsensors\/acer-[^/]+\/temp2$/, warm: 80, hot: 87 },
    { name: "RAM", match: /^lmsensors\/spd5118-[^/]+\/temp1$/, warm: 75, hot: 85 },
    { name: "SSD", match: /^lmsensors\/nvme-[^/]+\/temp1$/, warm: 70, hot: 80 },
    { name: "WiFi", match: /^lmsensors\/iwlwifi[^/]+\/temp1$/, warm: 80, hot: 95 },
    { name: "Kipas CPU", match: /^lmsensors\/acer-[^/]+\/fan1$/, fan: true },
    { name: "Kipas GPU", match: /^lmsensors\/acer-[^/]+\/fan2$/, fan: true }
]

// Sensor yang benar-benar ada di laptop ini. Alamatnya bisa berubah, jadi dicari, tidak ditulis langsung.
function rows(ids) {
    const out = []
    for (const kind of KINDS) {
        const found = ids.filter(id => kind.match.test(id)).sort()
        found.forEach((id, i) => out.push({
            id: id, name: kind.name + (found.length > 1 ? " " + (i + 1) : ""),
            fan: !!kind.fan, warm: kind.warm || 0, hot: kind.hot || 0 }))
    }
    return out
}

// 0 normal, 1 hangat, 2 panas
function level(value, warm, hot) { return value >= hot ? 2 : value >= warm ? 1 : 0 }

function text(value, fan) {
    if (value === undefined || value === null || isNaN(value) || (!fan && value <= 0)) return "–"
    return fan ? (value > 0 ? Math.round(value) + " rpm" : "Mati") : Math.round(value) + "°C"
}
