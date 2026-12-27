.pragma library

var CATEGORIES = [
    { id: "all", label: "Semua" },
    { id: "kde", label: "KDE-Chino" },
    { id: "chino", label: "Chino CLI" },
    { id: "linux", label: "Linux Dasar" },
    { id: "arch", label: "Arch & Dev" }
];

var ENTRIES = [
    // --- KDE-Chino ---
    {
        cat: "kde",
        catLabel: "KDE-Chino",
        title: "Vicinae, KRunner & Riwayat Clipboard",
        syntax: "Alt+Space · Meta+P · Meta+V",
        desc: "Buka Vicinae (Alt+Space) untuk launcher cepat & skrip Raycast-compatible, KRunner (Meta+P) untuk aksi chino (proyek/mode/rekam/brankas/webapp), atau Meta+V untuk riwayat clipboard.",
        example: "Ketik 'proyek', 'brankas', atau 'webapp ai' di Meta+P"
    },
    {
        cat: "kde",
        catLabel: "KDE-Chino",
        title: "Screenshot & Anotasi Cepat (Satty)",
        syntax: "Meta+Shift+S · Print",
        desc: "Pilih area layar untuk ditangkap, lalu tambahkan panah, teks, sorotan, atau blur sebelum disalin ke clipboard dan disimpan otomatis.",
        example: "chino-tangkap"
    },
    {
        cat: "kde",
        catLabel: "KDE-Chino",
        title: "Chino AI, Kendali Desktop & Stop Darurat",
        syntax: "Meta+A · Meta+Ctrl+M · Meta+Shift+X",
        desc: "Meta+A membuka asisten AI di panel atas. Mode Kendali (Meta+Ctrl+M) membiarkan AI menggerakkan kursor/browser dengan izin. Gerakkan mouse atau tekan Meta+Shift+X untuk memutus seketika.",
        example: "chino-kontrol berhenti"
    },
    {
        cat: "kde",
        catLabel: "KDE-Chino",
        title: "Virtual Desktop, Drop-down Terminal & Window Floating",
        syntax: "Meta+1..4 · Ctrl+Alt+T · Meta+Tab",
        desc: "Pindah cepat antar 4 Virtual Desktop murni floating (tema Klassy + Kvantum kaca blur) tanpa auto-tiling, atau buka terminal drop-down dari mana saja.",
        example: "kdotool getactivewindow"
    },
    {
        cat: "kde",
        catLabel: "KDE-Chino",
        title: "Dynamic Island Kontekstual (Panel Atas)",
        syntax: "Hover = Kartu Detail · Klik = Aksi Kontekstual",
        desc: "Menampilkan musik MPRIS, progress install pacman, Ollama tok/s, tunnel publik aktif, timer Pomodoro, status Backup, serta hitung mundur Sholat < 15 menit secara adaptif.",
        example: "chino-share 3000  # tampilkan indikator tunnel aktif"
    },
    {
        cat: "kde",
        catLabel: "KDE-Chino",
        title: "DevDock Panel (Docker, Mode Kerja, Acer & Auto-Theme)",
        syntax: "Ikon Kopi di Panel Kanan Atas",
        desc: "Kontrol 1-klik container DevEnv (Postgres, MySQL, Redis, MinIO, Dozzle, Qdrant), Ollama GPU/VRAM, mode Ngoding/Gaming/Hemat, profil kipas Acer, serta toggle Auto-Theme (jam matahari).",
        example: "devenv ui  # buka Rainfrog TUI database"
    },
    {
        cat: "kde",
        catLabel: "KDE-Chino",
        title: "Rabbit House Home Studio (Chromium)",
        syntax: "C · Ctrl+K · Z · Ctrl+V Gambar",
        desc: "Di Tab Baru Chromium: C membuka Studio Wallpaper/Sprite Kafuu Chino, Ctrl+K Command Palette, Z Mode Zen. Paste Ctrl+V, klik kamera, atau drag foto ke searchbar untuk Lens/Yandex/SauceNAO/Open WebUI.",
        example: "chino-webapp ai  # buka Open WebUI tanpa bar tab"
    },
    {
        cat: "kde",
        catLabel: "KDE-Chino",
        title: "Chino Browser Studio (Lintas Semua Situs)",
        syntax: "Alt+Shift+P (Side Panel) · Alt+Shift+D (Dark) · Alt+Shift+L (Clean URL) · ch (Omnibox)",
        desc: "Side Panel di semua tab: Dark Mode per-domain, Reader Mode, CSS Grid Outliner (Alt+Shift+G), Color Eyedropper, PiP Video, Group Tab/Workspaces, Web Klip, & tab F12 'Chino Dev'. Ketik 'ch ' di address bar untuk kontrol instan.",
        example: "webapp adminer  # di KRunner Meta+P atau terminal: chino-webapp dozzle"
    },
    {
        cat: "kde",
        catLabel: "KDE-Chino",
        title: "Kustomisasi Latar & Sprite Kafuu Chino Semua Aplikasi",
        syntax: "chino-bg mode|set|random",
        desc: "Ganti mode tampilan antara Chino (glass + karakter), Glass (blur bersih), atau Solid (rapat saat share screen) di Code-OSS, Kitty, Vesktop, Obsidian, Chromium, & jendela KWin.",
        example: "chino-bg set chromium-mascot chino_2023_conductor.webp"
    },

    // --- Chino CLI ---
    {
        cat: "chino",
        catLabel: "Chino CLI",
        title: "Kelola & Cek Kesehatan Sistem KDE-Chino",
        syntax: "chino doctor | apply | sync | system",
        desc: "Periksa swap zram, sisa disk, backup, service, paket *-debug AUR, driver Acer & Boot Chino; terapkan isi repo ke ~ atau sinkronkan perubahan kembali ke repo.",
        example: "chino doctor && chino apply --dry-run"
    },
    {
        cat: "chino",
        catLabel: "Chino CLI",
        title: "Brankas Secret & .env Terenkripsi (age + sops)",
        syntax: "chino-brankas init|set|get|copy|import-env|run",
        desc: "Simpan API key atau .env dalam profil JSON terenkripsi age+sops, salin ke clipboard dengan auto-hapus 30 detik, atau suntikkan langsung ke proses tanpa file plaintext.",
        example: "chino-brankas import-env .env -p api && chino-brankas run api -- python app.py"
    },
    {
        cat: "chino",
        catLabel: "Chino CLI",
        title: "DevEnv Stack & WebApp Lokal",
        syntax: "devenv up|stop|status|ui|dump|restore · chino-webapp",
        desc: "Kelola Docker stack ~/Projects/dev-env (Postgres 18, MySQL 8.4, SQL Server 22, Redis 7, Mongo 8, MinIO, Dozzle, Qdrant) serta buka WebUI sebagai app window mandiri.",
        example: "devenv up postgres redis mailpit && chino-webapp adminer"
    },
    {
        cat: "chino",
        catLabel: "Chino CLI",
        title: "Buka Proyek & HTTPS Lokal Otomatis (*.localhost)",
        syntax: "chino-proyek open <nama> · chino-proxy add <nama> <port>",
        desc: "Buka VS Code, Kitty terminal, container DB proyek, dan daftarkan reverse proxy HTTPS Caddy lokal otomatis tanpa sudo.",
        example: "chino-proxy add tokoku 8000  # -> https://tokoku.localhost"
    },
    {
        cat: "chino",
        catLabel: "Chino CLI",
        title: "Bagikan Server Lokal Sementara (Cloudflared / Tailscale)",
        syntax: "chino-share <port>|stop · tailscale",
        desc: "Buat link HTTPS publik sementara ke port localhost lewat Cloudflared dengan badge langsung di Dynamic Island.",
        example: "chino-share 5173"
    },
    {
        cat: "chino",
        catLabel: "Chino CLI",
        title: "Backup Lokal & Off-site Google Drive",
        syntax: "chino-backup status|run|cloud-status|cloud|restore-test",
        desc: "Backup terenkripsi Restic ke partisi Umum & Google Drive via rclone; pantau tanggal backup terakhir dan uji pemulihan.",
        example: "chino-backup status && chino-backup cloud-status"
    },
    {
        cat: "chino",
        catLabel: "Chino CLI",
        title: "Update Aman Arch Linux + Titik Kembali / Snapshot",
        syntax: "chino-update [lihat|kembali|--snapshot]",
        desc: "Cek Arch News, simpan daftar versi paket sebelum upgrade, buat snapshot Timeshift saat paket inti berubah (--snapshot), dan verifikasi hardware sesudah reboot.",
        example: "chino-update lihat && chino-update --snapshot"
    },
    {
        cat: "chino",
        catLabel: "Chino CLI",
        title: "Mode Kerja, Tema, Ruang Disk & Mesin Waktu File",
        syntax: "chino-mode · chino-theme · chino-ruang · chino-versi · formaknot",
        desc: "Atur mode daya/notifikasi (biasa/fokus/ngoding/gaming/hemat), tema Mocha/Latte, lacak pembengkakan folder, pulihkan versi file, atau buka FormaKnot.",
        example: "chino-versi history ~/Projects/app/main.py"
    },

    // --- Linux Dasar ---
    {
        cat: "linux",
        catLabel: "Linux Dasar",
        title: "Navigasi Direktori Cepat (cd / zoxide / yazi)",
        syntax: "pwd · cd <dir> · z <kata> · y",
        desc: "pwd menampilkan lokasi sekarang; z (zoxide) langsung melompat ke folder yang sering dikunjungi; y membuka Yazi file manager terminal dengan preview.",
        example: "z arch-setup && y"
    },
    {
        cat: "linux",
        catLabel: "Linux Dasar",
        title: "Daftar File & Baca Isi File Berwarna",
        syntax: "eza -la --icons · bat <file> · head/tail",
        desc: "eza adalah pengganti modern ls dengan status git & ikon; bat menggantikan cat dengan syntax highlighting; tail -f memantau baris terbaru secara live.",
        example: "eza -la --git --icons && tail -n 40 -f ~/.local/state/chino/debug.log"
    },
    {
        cat: "linux",
        catLabel: "Linux Dasar",
        title: "Cari File & Teks Super Cepat (fd, rg, tv, fzf)",
        syntax: "fd <pola> · rg <teks> [path] · tv",
        desc: "fd mencari nama file (mengabaikan .git/node_modules); rg (ripgrep) mencari isi teks di ribuan file; tv (Television) & Ctrl+R mencari riwayat perintah interaktif.",
        example: "rg -n 'TODO|FIXME' ~/Projects/arch-setup --glob '*.py'"
    },
    {
        cat: "linux",
        catLabel: "Linux Dasar",
        title: "Salin, Pindah, Buat Folder & Symbolic Link",
        syntax: "mkdir -p · cp -a · mv · rm -rf · ln -s",
        desc: "mkdir -p membuat folder bertingkat; cp -a mempertahankan izin & symlink; ln -s membuat pintasan (symlink) ke file atau direktori asli.",
        example: "mkdir -p ~/Projects/baru && ln -s ~/Projects/baru ~/.local/share/tautan"
    },
    {
        cat: "linux",
        catLabel: "Linux Dasar",
        title: "Izin File & Kepemilikan (chmod / chown)",
        syntax: "chmod +x <script> · chmod 600 <key> · chown -R user:group",
        desc: "+x memberi izin eksekusi pada skrip; 600 membatasi baca/tulis hanya untuk pemilik (wajib untuk private key SSH & age).",
        example: "chmod +x ./deploy.sh && chmod 600 ~/.config/sops/age/keys.txt"
    },
    {
        cat: "linux",
        catLabel: "Linux Dasar",
        title: "Kompresi & Ekstrak Arsip (ouch / tar)",
        syntax: "ouch c|d <file> · tar -xzvf <arsip.tar.gz>",
        desc: "ouch otomatis mengenali zip, tar.gz, tar.zst, 7z tanpa menghafal flag tar; gunakan tar bila butuh standar script lintas server.",
        example: "ouch d rilis-app.tar.zst && ouch c folder_kerja backup.tar.zst"
    },
    {
        cat: "linux",
        catLabel: "Linux Dasar",
        title: "Pipeline, Redireksi & Pencarian Bantuan",
        syntax: "cmd1 | cmd2 · > · >> · && · clue <cmd> · man <cmd>",
        desc: "Pipe (|) mengirim output ke perintah berikutnya; && lanjut hanya jika sukses; clue menampilkan ringkasan cepat perintah + contoh langsung di shell.",
        example: "clue rg && ss -Hltnp | rg 5432"
    },

    // --- Arch & Dev ---
    {
        cat: "arch",
        catLabel: "Arch & Dev",
        title: "Pacman & AUR (yay) + Bersihkan Cache",
        syntax: "pacman -S|-Ss|-Rns|-Qmq · yay · paccache -rk2",
        desc: "Pasang paket resmi lewat pacman, AUR lewat yay; hapus paket yatim atau cache lama memakai paccache agar cukup ruang untuk rollback update.",
        example: "pacman -Ss ripgrep && sudo paccache -rk2"
    },
    {
        cat: "arch",
        catLabel: "Arch & Dev",
        title: "Kelola Service & Baca Log (systemctl / journalctl)",
        syntax: "systemctl [--user] status|restart <unit> · journalctl",
        desc: "Cek layanan sistem/pengguna dan lacak error live menggunakan journalctl (-u unit, -f follow, -p err khusus error sejak boot terakhir).",
        example: "systemctl --user status chino-watch.service && journalctl --user -u chino-watch -n 30 --no-pager"
    },
    {
        cat: "arch",
        catLabel: "Arch & Dev",
        title: "Port Aktif, Jaringan & Request HTTP (ss / ip / xh / curl)",
        syntax: "ss -Hltnp · ip -br a · xh GET/POST · curl -I",
        desc: "Lihat proses mana yang memakai port tertentu, cek IP lokal, atau uji endpoint REST API secara bersih dengan xh (HTTP client ramah JSON).",
        example: "ss -Hltnp | rg ':(3000|8000|5432)' && xh GET http://127.0.0.1:8080"
    },
    {
        cat: "arch",
        catLabel: "Arch & Dev",
        title: "Monitor Proses, Memori & Ruang Disk",
        syntax: "btop · ps aux · free -h · df -h · lsblk",
        desc: "Pantau CPU/GPU/RAM interaktif dengan btop, periksa pemakaian disk tiap partisi dengan df -h, dan lihat daftar drive fisik dengan lsblk.",
        example: "free -h && df -hT / /home && ps aux | rg chromium"
    },
    {
        cat: "arch",
        catLabel: "Arch & Dev",
        title: "Git Workflow Harian & Inspeksi Cepat",
        syntax: "git status -s · git switch -c · git diff · git log --oneline",
        desc: "Periksa perubahan ringkas, buat branch baru yang bersih, tinjau diff baris demi baris sebelum commit, atau cek riwayat commit terakhir.",
        example: "git status -s && git log --oneline --graph -n 10"
    },
    {
        cat: "arch",
        catLabel: "Arch & Dev",
        title: "Docker, Logs Container & Exec",
        syntax: "docker ps · docker logs -f · docker exec -it · compose",
        desc: "Pantau container berjalan, ikuti log aplikasi di dalam container secara real-time, atau masuk ke shell interaktif container untuk debugging.",
        example: "docker ps --format 'table {{.Names}}\\t{{.Status}}\\t{{.Ports}}' && docker logs -n 50 -f dev-postgres"
    }
];

function filterEntries(entries, categoryId, queryText) {
    var q = String(queryText || "").trim().toLowerCase();
    var out = [];
    for (var i = 0; i < entries.length; i++) {
        var e = entries[i];
        if (categoryId && categoryId !== "all" && e.cat !== categoryId)
            continue;
        if (q) {
            var hay = (e.title + " " + e.syntax + " " + e.desc + " " + e.example + " " + e.catLabel).toLowerCase();
            if (hay.indexOf(q) < 0)
                continue;
        }
        out.push(e);
    }
    return out;
}
