.pragma library
// Dipakai bersama oleh splash di semua layar, supaya sekali tampil hanya ada satu gambar.
let name = null

// `all`: nama file yang ada; `shown`: yang sudah tampil di putaran ini. Mengembalikan catatan baru.
function next(all, shown) {
    let seen = shown.filter(n => all.includes(n)), avoid = seen
    if (seen.length >= all.length) {  // putaran baru, tetapi tidak langsung mengulang yang terakhir
        avoid = all.length > 1 ? seen.slice(-1) : []
        seen = []
    }
    const rest = all.filter(n => !avoid.includes(n))
    name = rest[Math.floor(Math.random() * rest.length)]
    return seen.concat(name)
}
