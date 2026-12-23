const ENGINES = {
  google: "https://www.google.com/search?q=",
  github: "https://github.com/search?q=",
  archwiki: "https://wiki.archlinux.org/index.php?search=",
  npm: "https://www.npmjs.com/search?q=",
  pypi: "https://pypi.org/search/?q=",
  openwebui: "http://127.0.0.1:3000/?q=",
};

const DEFAULT_DAILY = [
  { title: "Google Sheets", sub: "Spreadsheet", url: "https://docs.google.com/spreadsheets", icon: "sheet", color: "var(--sapphire)" },
  { title: "GitHub", sub: "Repos & PR", url: "https://github.com", icon: "code", color: "var(--lavender)" },
  { title: "Gmail", sub: "Inbox", url: "https://mail.google.com", icon: "mail", color: "var(--pink)" },
  { title: "Google Drive", sub: "Cloud Files", url: "https://drive.google.com", icon: "doc", color: "var(--green)" },
  { title: "YouTube", sub: "Media", url: "https://www.youtube.com", icon: "media", color: "var(--red)" },
  { title: "Arch Wiki", sub: "Docs", url: "https://wiki.archlinux.org", icon: "arch", color: "var(--sky)" },
];

const DEV_STACK = [
  { title: "Open WebUI", sub: "AI :3000", url: "http://127.0.0.1:3000", icon: "ai", color: "var(--sapphire)" },
  { title: "Adminer DB", sub: "SQL :8080", url: "http://127.0.0.1:8080", icon: "db", color: "var(--lavender)" },
  { title: "Mailpit", sub: "SMTP :8025", url: "http://127.0.0.1:8025", icon: "mail", color: "var(--peach)" },
  { title: "App :3000", sub: "Frontend", url: "http://localhost:3000", icon: "globe", color: "var(--green)" },
  { title: "App :8000", sub: "Backend", url: "http://localhost:8000", icon: "code", color: "var(--sky)" },
  { title: "Ollama API", sub: "LLM :11434", url: "http://127.0.0.1:11434", icon: "ai", color: "var(--pink)" },
];

const ICONS = {
  sheet: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>',
  code: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>',
  mail: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="4" width="20" height="16" rx="3"/><polyline points="22,6 12,13 2,6"/></svg>',
  doc: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>',
  media: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg>',
  arch: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L3 20l5-2 4 3 4-3 5 2L12 2z"/></svg>',
  ai: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a4 4 0 0 1 4 4v2h2a3 3 0 0 1 3 3v4a5 5 0 0 1-5 5H8a5 5 0 0 1-5-5v-4a3 3 0 0 1 3-3h2V6a4 4 0 0 1 4-4z"/><circle cx="9.5" cy="13.5" r="1"/><circle cx="14.5" cy="13.5" r="1"/></svg>',
  db: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.66 3.58 3 8 3s8-1.34 8-3V5"/><path d="M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3"/></svg>',
  globe: '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><line x1="3" y1="12" x2="21" y2="12"/><path d="M12 3a13 13 0 0 1 0 18M12 3a13 13 0 0 0 0 18"/></svg>',
};

const DAYS_ID = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"];
const MONTHS_ID = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"];

let activeEngine = localStorage.getItem("chino_search_engine") || "google";

function updateClock() {
  const now = new Date();
  const hh = String(now.getHours()).padStart(2, "0");
  const mm = String(now.getMinutes()).padStart(2, "0");
  const ss = String(now.getSeconds()).padStart(2, "0");
  document.getElementById("clock").textContent = `${hh}:${mm}:${ss}`;
  document.getElementById("date-line").textContent =
    `${DAYS_ID[now.getDay()]}, ${now.getDate()} ${MONTHS_ID[now.getMonth()]} ${now.getFullYear()}`;

  const h = now.getHours();
  let greet = "Selamat Malam";
  if (h >= 4 && h < 11) greet = "Selamat Pagi";
  else if (h >= 11 && h < 15) greet = "Selamat Siang";
  else if (h >= 15 && h < 18) greet = "Selamat Sore";
  document.getElementById("greeting").textContent = `${greet}, GorudenTaiga · Siap ngoding di Rabbit House?`;
}

async function resolveTheme() {
  const pref = localStorage.getItem("chino_nt_theme") || "sync";
  let mode = pref;
  if (pref === "sync") {
    try {
      const res = await fetch("theme-state.json", { cache: "no-store" });
      if (res.ok) {
        const data = await res.json();
        mode = data.mode === "latte" ? "latte" : "mocha";
      } else {
        mode = "mocha";
      }
    } catch {
      mode = "mocha";
    }
  }
  document.documentElement.setAttribute("data-theme", mode);
  document.getElementById("theme-icon").textContent = mode === "latte" ? "☀️" : "🌙";
  const labelMap = {
    sync: mode === "latte" ? "Latte (Sync)" : "Mocha (Sync)",
    mocha: "Mocha (Pin)",
    latte: "Latte (Pin)",
  };
  document.getElementById("theme-label").textContent = labelMap[pref] || "Mocha";
}

function loadCustomLinks() {
  try {
    const raw = localStorage.getItem("chino_daily_links");
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
  } catch {}
  return DEFAULT_DAILY;
}

function saveCustomLinks(items) {
  localStorage.setItem("chino_daily_links", JSON.stringify(items));
}

function renderGrid(containerId, items, removable) {
  const box = document.getElementById(containerId);
  box.textContent = "";
  items.forEach((item, idx) => {
    const a = document.createElement("a");
    a.className = "tile";
    a.href = item.url;

    const ic = document.createElement("div");
    ic.className = "tile-icon";
    if (item.color) ic.style.setProperty("--tile-accent", item.color);
    ic.innerHTML = ICONS[item.icon] || ICONS.globe;

    const meta = document.createElement("div");
    meta.className = "tile-meta";
    const t = document.createElement("div");
    t.className = "tile-title";
    t.textContent = item.title;
    const s = document.createElement("div");
    s.className = "tile-sub";
    s.textContent = item.sub || item.url.replace(/^https?:\/\//, "").split("/")[0];
    meta.append(t, s);

    a.append(ic, meta);

    if (removable) {
      const del = document.createElement("button");
      del.type = "button";
      del.className = "tile-del";
      del.textContent = "×";
      del.title = "Hapus shortcut";
      del.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        const next = loadCustomLinks().filter((_, i) => i !== idx);
        saveCustomLinks(next.length ? next : DEFAULT_DAILY);
        renderGrid("links-grid", loadCustomLinks(), true);
      });
      a.appendChild(del);
    }

    box.appendChild(a);
  });
}

function looksLikeUrl(q) {
  if (/^https?:\/\//i.test(q)) return q;
  if (/^(localhost|127\.0\.0\.1)(:\d+)?(\/.*)?$/i.test(q)) return `http://${q}`;
  if (!q.includes(" ") && /\.[a-z]{2,}(\/.*)?$/i.test(q)) return `https://${q}`;
  return null;
}

function initSearch() {
  const pills = document.querySelectorAll(".engine-pill");
  pills.forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.engine === activeEngine);
    btn.addEventListener("click", () => {
      activeEngine = btn.dataset.engine;
      localStorage.setItem("chino_search_engine", activeEngine);
      pills.forEach((b) => b.classList.toggle("active", b === btn));
      document.getElementById("search-input").focus();
    });
  });

  document.getElementById("search-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const q = document.getElementById("search-input").value.trim();
    if (!q) return;
    const directUrl = looksLikeUrl(q);
    if (directUrl) {
      window.location.href = directUrl;
      return;
    }
    const base = ENGINES[activeEngine] || ENGINES.google;
    window.location.href = base + encodeURIComponent(q);
  });

  document.addEventListener("keydown", (ev) => {
    const inp = document.getElementById("search-input");
    if (ev.key === "/" && document.activeElement.tagName !== "INPUT" && document.activeElement.tagName !== "TEXTAREA") {
      ev.preventDefault();
      inp.focus();
    }
  });
}

const MASCOTS = [
  { id: "witch", name: "Witch 2026", src: "assets/mascot-witch.png" },
  { id: "conductor", name: "Conductor 2023", src: "assets/mascot-conductor.png" },
  { id: "clockwork", name: "Clockwork II", src: "assets/mascot-clockwork.png" },
  { id: "chronicle", name: "Chronicle Mage", src: "assets/mascot-chronicle.png" },
  { id: "magical", name: "Magical 2015", src: "assets/mascot-magical.png" },
];

function applyMascot(idx) {
  const safe = ((idx % MASCOTS.length) + MASCOTS.length) % MASCOTS.length;
  const item = MASCOTS[safe];
  const img = document.getElementById("mascot-img");
  const label = document.getElementById("mascot-name");
  if (img) img.src = item.src;
  if (label) label.textContent = item.name;
  localStorage.setItem("chino_mascot_idx", String(safe));
}

function initControls() {
  const mascotBox = document.getElementById("mascot-box");
  if (localStorage.getItem("chino_hide_mascot") === "1") {
    mascotBox.classList.add("hidden");
  }
  const savedIdx = parseInt(localStorage.getItem("chino_mascot_idx") || "0", 10);
  applyMascot(Number.isNaN(savedIdx) ? 0 : savedIdx);

  const cycleMascot = () => {
    const cur = parseInt(localStorage.getItem("chino_mascot_idx") || "0", 10) || 0;
    if (mascotBox.classList.contains("hidden")) {
      mascotBox.classList.remove("hidden");
      localStorage.setItem("chino_hide_mascot", "0");
    }
    applyMascot(cur + 1);
  };

  document.getElementById("btn-cycle-mascot").addEventListener("click", cycleMascot);
  document.getElementById("mascot-img").addEventListener("click", cycleMascot);

  document.getElementById("btn-mascot").addEventListener("click", () => {
    const hidden = mascotBox.classList.toggle("hidden");
    localStorage.setItem("chino_hide_mascot", hidden ? "1" : "0");
  });

  document.getElementById("btn-theme").addEventListener("click", () => {
    const order = ["sync", "mocha", "latte"];
    const cur = localStorage.getItem("chino_nt_theme") || "sync";
    const next = order[(order.indexOf(cur) + 1) % order.length];
    localStorage.setItem("chino_nt_theme", next);
    resolveTheme();
  });

  const note = document.getElementById("scratch-note");
  const status = document.getElementById("scratch-status");
  note.value = localStorage.getItem("chino_scratch_note") || "";
  note.addEventListener("input", () => {
    localStorage.setItem("chino_scratch_note", note.value);
    status.textContent = "Tersimpan ✓";
  });

  const dlg = document.getElementById("add-dialog");
  document.getElementById("btn-add-link").addEventListener("click", () => dlg.showModal());
  document.getElementById("btn-cancel-add").addEventListener("click", () => dlg.close());
  document.getElementById("add-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const title = document.getElementById("inp-title").value.trim();
    const url = document.getElementById("inp-url").value.trim();
    const icon = document.getElementById("inp-icon").value;
    if (!title || !url) return;
    const list = loadCustomLinks();
    list.push({ title, url, icon, color: "var(--sapphire)" });
    saveCustomLinks(list);
    renderGrid("links-grid", list, true);
    document.getElementById("add-form").reset();
    dlg.close();
  });
}

updateClock();
setInterval(updateClock, 1000);
resolveTheme();
renderGrid("links-grid", loadCustomLinks(), true);
renderGrid("dev-grid", DEV_STACK, false);
initSearch();
initControls();
