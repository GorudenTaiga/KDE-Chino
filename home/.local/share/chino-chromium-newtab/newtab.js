const ENGINES = {
  google:    { name: "Google",     url: "https://www.google.com/search?q=" },
  github:    { name: "GitHub",     url: "https://github.com/search?q=" },
  archwiki:  { name: "Arch Wiki",  url: "https://wiki.archlinux.org/index.php?search=" },
  mdn:       { name: "MDN Docs",   url: "https://developer.mozilla.org/en-US/search?q=" },
  npm:       { name: "npm",        url: "https://www.npmjs.com/search?q=" },
  pypi:      { name: "PyPI",       url: "https://pypi.org/search/?q=" },
  youtube:   { name: "YouTube",    url: "https://www.youtube.com/results?search_query=" },
  openwebui: { name: "Open WebUI", url: "http://127.0.0.1:3000/?q=" },
};

const BANGS = {
  g: "google",
  gh: "github",
  aw: "archwiki",
  mdn: "mdn",
  npm: "npm",
  pypi: "pypi",
  yt: "youtube",
  ai: "openwebui",
};

const VISUAL_SEARCH = {
  lens:     { name: "Google Lens",   action: "https://lens.google.com/v3/upload?hl=id", field: "encoded_image", queryField: "q" },
  yandex:   { name: "Yandex Images", action: "https://yandex.com/images/search?rpt=imageview", field: "upfile", queryField: "text" },
  saucenao: { name: "SauceNAO",      action: "https://saucenao.com/search.php", field: "file", queryField: "" },
};

const DEFAULT_DAILY = [
  { title: "Google Sheets", sub: "Spreadsheet", url: "https://docs.google.com/spreadsheets", icon: "sheet", cat: "daily", color: "var(--sapphire)" },
  { title: "GitHub", sub: "Repos & PR", url: "https://github.com", icon: "code", cat: "dev", color: "var(--lavender)" },
  { title: "Gmail", sub: "Inbox", url: "https://mail.google.com", icon: "mail", cat: "daily", color: "var(--pink)" },
  { title: "Google Drive", sub: "Cloud Files", url: "https://drive.google.com", icon: "doc", cat: "daily", color: "var(--green)" },
  { title: "YouTube", sub: "Media", url: "https://www.youtube.com", icon: "media", cat: "daily", color: "var(--red)" },
  { title: "Arch Wiki", sub: "Linux Docs", url: "https://wiki.archlinux.org", icon: "arch", cat: "dev", color: "var(--sky)" },
  { title: "Claude", sub: "AI Assistant", url: "https://claude.ai", icon: "ai", cat: "ai", color: "var(--peach)" },
  { title: "Gemini", sub: "Google AI", url: "https://gemini.google.com", icon: "ai", cat: "ai", color: "var(--sapphire)" },
];

const DEFAULT_DEV = [
  { title: "Open WebUI", sub: "AI :3000", url: "http://127.0.0.1:3000", caddy: "https://ai.localhost", icon: "ai", color: "var(--sapphire)" },
  { title: "Adminer DB", sub: "SQL :8080", url: "http://127.0.0.1:8080", caddy: "https://adminer.localhost", icon: "db", color: "var(--lavender)" },
  { title: "Mailpit", sub: "SMTP :8025", url: "http://127.0.0.1:8025", caddy: "https://mailpit.localhost", icon: "mail", color: "var(--peach)" },
  { title: "MinIO S3", sub: "Object :9001", url: "http://127.0.0.1:9001", caddy: "https://s3.localhost", icon: "db", color: "var(--green)" },
  { title: "Dozzle Logs", sub: "Docker :8088", url: "http://127.0.0.1:8088", caddy: "https://dozzle.localhost", icon: "code", color: "var(--sky)" },
  { title: "Qdrant", sub: "Vector :6333", url: "http://127.0.0.1:6333/dashboard", caddy: "https://qdrant.localhost/dashboard", icon: "ai", color: "var(--pink)" },
  { title: "Ollama API", sub: "LLM :11434", url: "http://127.0.0.1:11434", caddy: "http://127.0.0.1:11434", icon: "ai", color: "var(--teal)" },
];

const FALLBACK_GALLERY = {
  wallpapers: [
    { id: "bg-mocha.png", name: "Chino Mocha", src: "assets/bg-mocha.png" },
    { id: "bg-latte.png", name: "Chino Latte", src: "assets/bg-latte.png" },
  ],
  sprites: [
    { id: "chino_2026_chara.webp", name: "Witch 2026", src: "assets/mascot-witch.png" },
    { id: "chino_2023_conductor.webp", name: "Conductor 2023", src: "assets/mascot-conductor.png" },
    { id: "chino_2024_clockwork2.png", name: "Clockwork II", src: "assets/mascot-clockwork.png" },
    { id: "chino_2017_chronicle.png", name: "Chronicle Mage", src: "assets/mascot-chronicle.png" },
    { id: "chino_2015_magical.png", name: "Magical 2015", src: "assets/mascot-magical.png" },
  ],
};

const ICONS = {
  sheet: '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>',
  code:  '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>',
  mail:  '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="4" width="20" height="16" rx="3"/><polyline points="22,6 12,13 2,6"/></svg>',
  doc:   '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>',
  media: '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"/></svg>',
  arch:  '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L3 20l5-2 4 3 4-3 5 2L12 2z"/></svg>',
  ai:    '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a4 4 0 0 1 4 4v2h2a3 3 0 0 1 3 3v4a5 5 0 0 1-5 5H8a5 5 0 0 1-5-5v-4a3 3 0 0 1 3-3h2V6a4 4 0 0 1 4-4z"/><circle cx="9.5" cy="13.5" r="1"/><circle cx="14.5" cy="13.5" r="1"/></svg>',
  db:    '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.66 3.58 3 8 3s8-1.34 8-3V5"/><path d="M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3"/></svg>',
  globe: '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><line x1="3" y1="12" x2="21" y2="12"/><path d="M12 3a13 13 0 0 1 0 18M12 3a13 13 0 0 0 0 18"/></svg>',
};

const DAYS_ID = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"];
const MONTHS_ID = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"];

const DEFAULT_PREFS = {
  theme: "sync",
  accent: "sapphire",
  layout: "bento",
  wallpaper: "sync",
  blur: 8,
  dim: 68,
  saturation: 108,
  glass: 72,
  mascotId: "sync",
  mascotPos: "hero",
  mascotSize: 210,
  mascotOpacity: 100,
  mascotFloat: true,
  showSeconds: true,
  caddyMode: false,
  zen: false,
};

let gallery = FALLBACK_GALLERY;
let cliBgState = null;
let activeEngine = localStorage.getItem("chino_search_engine") || "google";
let activeCat = "all";
let prefs = loadPrefs();
let customMediaCache = {}; // IndexedDB data URLs for uploaded images

function loadPrefs() {
  try {
    const raw = localStorage.getItem("chino_nt_prefs_v2");
    if (raw) return { ...DEFAULT_PREFS, ...JSON.parse(raw) };
  } catch {}
  return { ...DEFAULT_PREFS };
}

function savePrefs() {
  localStorage.setItem("chino_nt_prefs_v2", JSON.stringify(prefs));
}

/* IndexedDB helper for user-uploaded custom wallpapers & sprites */
function openMediaDb() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open("chino_nt_media", 1);
    req.onupgradeneeded = () => req.result.createObjectStore("assets");
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function putMedia(key, dataUrl) {
  customMediaCache[key] = dataUrl;
  try {
    const db = await openMediaDb();
    const tx = db.transaction("assets", "readwrite");
    tx.objectStore("assets").put(dataUrl, key);
  } catch {}
}

async function loadAllMedia() {
  try {
    const db = await openMediaDb();
    await new Promise((resolve) => {
      const tx = db.transaction("assets", "readonly");
      const store = tx.objectStore("assets");
      for (const k of ["custom_wp", "custom_spr"]) {
        const req = store.get(k);
        req.onsuccess = () => { if (req.result) customMediaCache[k] = req.result; };
      }
      tx.oncomplete = resolve;
      tx.onerror = resolve;
    });
  } catch {}
}

/* Clock */
function updateClock() {
  const now = new Date();
  const hh = String(now.getHours()).padStart(2, "0");
  const mm = String(now.getMinutes()).padStart(2, "0");
  const ss = String(now.getSeconds()).padStart(2, "0");
  document.getElementById("clock").textContent = prefs.showSeconds ? `${hh}:${mm}:${ss}` : `${hh}:${mm}`;
  document.getElementById("date-line").textContent =
    `${DAYS_ID[now.getDay()]}, ${now.getDate()} ${MONTHS_ID[now.getMonth()]} ${now.getFullYear()}`;

  const h = now.getHours();
  let greet = "Selamat Malam", pill = "Lembur santai";
  if (h >= 4 && h < 11) { greet = "Selamat Pagi"; pill = "Kopi pagi ☕"; }
  else if (h >= 11 && h < 15) { greet = "Selamat Siang"; pill = "Fokus kerja"; }
  else if (h >= 15 && h < 18) { greet = "Selamat Sore"; pill = "Sore produktif"; }
  document.getElementById("greeting").textContent = `${greet}, GorudenTaiga · Siap ngoding di Rabbit House?`;
  document.getElementById("greeting-pill").textContent = pill;
}

/* Theme + Appearance */
async function fetchJsonSafe(path) {
  try {
    const res = await fetch(path, { cache: "no-store" });
    if (res.ok) return await res.json();
  } catch {}
  return null;
}

async function applyAppearance() {
  const themeState = await fetchJsonSafe("theme-state.json");
  const bgState = await fetchJsonSafe("bg-state.json");
  cliBgState = bgState;

  let mode = prefs.theme;
  if (mode === "sync") {
    mode = themeState?.mode === "latte" ? "latte" : "mocha";
  }
  document.documentElement.setAttribute("data-theme", mode);
  document.documentElement.setAttribute("data-accent", prefs.accent);
  document.documentElement.setAttribute("data-layout", prefs.layout);
  document.body.classList.toggle("zen-mode", !!prefs.zen);

  document.getElementById("theme-icon").textContent = mode === "latte" ? "☀️" : "🌙";
  const labelMap = {
    sync: mode === "latte" ? "Latte (Sync)" : "Mocha (Sync)",
    mocha: "Mocha (Pin)",
    latte: "Latte (Pin)",
  };
  document.getElementById("theme-label").textContent = labelMap[prefs.theme] || "Mocha";
  document.getElementById("zen-label").textContent = prefs.zen ? "Keluar Zen" : "Zen";

  // Wallpaper resolution
  let wpSrc = mode === "latte" ? "assets/bg-latte.png" : "assets/bg-mocha.png";
  if (prefs.wallpaper === "uploaded" && customMediaCache.custom_wp) {
    wpSrc = customMediaCache.custom_wp;
  } else if (prefs.wallpaper === "sync" && bgState?.mode === "chino" && bgState?.wallpaperSrc) {
    wpSrc = bgState.wallpaperSrc;
  } else if (prefs.wallpaper !== "sync" && prefs.wallpaper !== "none") {
    const found = gallery.wallpapers.find((w) => w.id === prefs.wallpaper || w.src === prefs.wallpaper);
    if (found) wpSrc = found.src;
  }

  const rootStyle = document.documentElement.style;
  if (prefs.wallpaper === "none" || (prefs.wallpaper === "sync" && bgState?.mode === "solid")) {
    rootStyle.setProperty("--bg-img", "none");
  } else {
    rootStyle.setProperty("--bg-img", `url("${wpSrc}")`);
  }
  rootStyle.setProperty("--bg-blur", `${prefs.blur}px`);
  rootStyle.setProperty("--veil-alpha", (prefs.dim / 100).toFixed(2));
  rootStyle.setProperty("--bg-sat", (prefs.saturation / 100).toFixed(2));
  rootStyle.setProperty("--glass-alpha", (prefs.glass / 100).toFixed(2));

  // Mascot resolution
  let spr = gallery.sprites[0];
  let sprSrc = spr?.src || "assets/mascot-witch.png";
  let sprName = spr?.name || "Chino";
  if (prefs.mascotId === "uploaded" && customMediaCache.custom_spr) {
    sprSrc = customMediaCache.custom_spr;
    sprName = "Kustom";
  } else if (prefs.mascotId === "sync" && bgState?.mascotSrc) {
    sprSrc = bgState.mascotSrc;
    const match = gallery.sprites.find((s) => s.src === bgState.mascotSrc || s.id === bgState.mascot);
    sprName = match ? match.name : "Chino";
  } else if (prefs.mascotId !== "sync") {
    const match = gallery.sprites.find((s) => s.id === prefs.mascotId || s.src === prefs.mascotId);
    if (match) { sprSrc = match.src; sprName = match.name; }
  }

  rootStyle.setProperty("--mascot-size", `${prefs.mascotSize}px`);
  rootStyle.setProperty("--mascot-op", (prefs.mascotOpacity / 100).toFixed(2));
  document.getElementById("mascot-name").textContent = sprName;

  const pos = (prefs.mascotId === "sync" && bgState?.mode && bgState.mode !== "chino") ? "hidden" : prefs.mascotPos;
  const heroBox = document.getElementById("mascot-box");
  const heroImg = document.getElementById("mascot-img");
  const cornerBox = document.getElementById("mascot-corner");
  const cornerImg = document.getElementById("mascot-corner-img");
  const wmBox = document.getElementById("mascot-watermark-layer");
  const wmImg = document.getElementById("mascot-watermark-img");

  heroImg.src = sprSrc;
  cornerImg.src = sprSrc;
  wmImg.src = sprSrc;
  heroImg.classList.toggle("floating", !!prefs.mascotFloat);
  cornerImg.classList.toggle("floating", !!prefs.mascotFloat);
  heroBox.classList.toggle("hidden", pos !== "hero");
  cornerBox.classList.toggle("hidden", pos !== "corner");
  wmBox.classList.toggle("hidden", pos !== "watermark");

  syncStudioControls();
}

/* Quick Launch & Custom Dev Ports */
function loadLinks() {
  try {
    const parsed = JSON.parse(localStorage.getItem("chino_daily_links") || "null");
    if (Array.isArray(parsed) && parsed.length) return parsed;
  } catch {}
  return DEFAULT_DAILY;
}

function saveLinks(items) {
  localStorage.setItem("chino_daily_links", JSON.stringify(items));
}

function loadCustomDevs() {
  try {
    const parsed = JSON.parse(localStorage.getItem("chino_custom_devs") || "null");
    if (Array.isArray(parsed)) return parsed;
  } catch {}
  return [];
}

function saveCustomDevs(items) {
  localStorage.setItem("chino_custom_devs", JSON.stringify(items));
}

function renderLinks() {
  const box = document.getElementById("links-grid");
  box.textContent = "";
  const all = loadLinks();
  all.forEach((item, idx) => {
    if (activeCat !== "all" && (item.cat || "daily") !== activeCat) return;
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

    const actions = document.createElement("div");
    actions.className = "tile-actions";

    const edit = document.createElement("button");
    edit.type = "button";
    edit.className = "tile-act tile-edit";
    edit.textContent = "✎";
    edit.title = "Edit shortcut";
    edit.addEventListener("click", (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      openLinkDialog(idx, item);
    });

    const del = document.createElement("button");
    del.type = "button";
    del.className = "tile-act tile-del";
    del.textContent = "×";
    del.title = "Hapus shortcut";
    del.addEventListener("click", (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      const next = loadLinks().filter((_, i) => i !== idx);
      saveLinks(next.length ? next : DEFAULT_DAILY);
      renderLinks();
    });

    actions.append(edit, del);
    a.append(ic, meta, actions);
    box.appendChild(a);
  });
}

function getAllDevServices() {
  const custom = loadCustomDevs().map((d, i) => ({ ...d, _customIdx: i }));
  return [...DEFAULT_DEV, ...custom];
}

function renderDevGrid() {
  const box = document.getElementById("dev-grid");
  box.textContent = "";
  const caddyBtn = document.getElementById("btn-caddy-mode");
  caddyBtn.textContent = prefs.caddyMode ? "*.localhost" : "127.0.0.1";

  getAllDevServices().forEach((item) => {
    const targetUrl = (prefs.caddyMode && item.caddy) ? item.caddy : item.url;
    const a = document.createElement("a");
    a.className = "tile";
    a.href = targetUrl;
    a.dataset.pingUrl = item.url;

    const ic = document.createElement("div");
    ic.className = "tile-icon";
    if (item.color) ic.style.setProperty("--tile-accent", item.color);
    ic.innerHTML = ICONS[item.icon] || ICONS.code;

    const meta = document.createElement("div");
    meta.className = "tile-meta";
    const t = document.createElement("div");
    t.className = "tile-title";
    t.textContent = item.title;
    const s = document.createElement("div");
    s.className = "tile-sub";
    s.textContent = prefs.caddyMode && item.caddy ? item.caddy.replace("https://", "") : (item.sub || item.url);
    meta.append(t, s);

    const dot = document.createElement("span");
    dot.className = "status-dot";
    dot.title = "Status layanan";

    a.append(ic, meta, dot);

    if (typeof item._customIdx === "number") {
      const actions = document.createElement("div");
      actions.className = "tile-actions";
      const del = document.createElement("button");
      del.type = "button";
      del.className = "tile-act tile-del";
      del.textContent = "×";
      del.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        const next = loadCustomDevs().filter((_, idx) => idx !== item._customIdx);
        saveCustomDevs(next);
        renderDevGrid();
        pingDevServices();
      });
      actions.appendChild(del);
      a.appendChild(actions);
    }

    box.appendChild(a);
  });
}

async function pingDevServices() {
  const tiles = document.querySelectorAll("#dev-grid .tile");
  await Promise.all(Array.from(tiles).map(async (tile) => {
    const dot = tile.querySelector(".status-dot");
    const url = tile.dataset.pingUrl;
    if (!dot || !url) return;
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 1400);
    try {
      await fetch(url, { mode: "no-cors", cache: "no-store", signal: ctrl.signal });
      dot.classList.add("online");
      dot.title = "Online";
    } catch {
      dot.classList.remove("online");
      dot.title = "Offline";
    } finally {
      clearTimeout(timer);
    }
  }));
}

/* Search & Bangs */
function looksLikeUrl(q) {
  if (/^https?:\/\//i.test(q)) return q;
  if (/^(localhost|127\.0\.0\.1|[a-z0-9-]+\.localhost)(:\d+)?(\/.*)?$/i.test(q)) {
    return q.includes(".localhost") ? `https://${q}` : `http://${q}`;
  }
  if (!q.includes(" ") && /\.[a-z]{2,}(\/.*)?$/i.test(q)) return `https://${q}`;
  return null;
}

function parseBang(raw) {
  const m = raw.match(/^!([a-z]+)\s+([\s\S]+)$/i);
  if (!m) return null;
  const engKey = BANGS[m[1].toLowerCase()];
  if (!engKey) return null;
  return { engine: engKey, query: m[2].trim() };
}

let attachedImage = null; // { file, url, width, height }
let visualTarget = localStorage.getItem("chino_visual_target") || "lens";

function fileToPngBlob(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = img.naturalWidth || 1;
      canvas.height = img.naturalHeight || 1;
      canvas.getContext("2d").drawImage(img, 0, 0);
      URL.revokeObjectURL(url);
      canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("toBlob failed"))), "image/png");
    };
    img.onerror = (e) => { URL.revokeObjectURL(url); reject(e); };
    img.src = url;
  });
}

function submitVisualPostForm(targetKey, file, query) {
  const spec = VISUAL_SEARCH[targetKey] || VISUAL_SEARCH.lens;
  const form = document.createElement("form");
  form.method = "POST";
  form.action = spec.action;
  form.enctype = "multipart/form-data";
  form.className = "hidden";

  const fileInput = document.createElement("input");
  fileInput.type = "file";
  fileInput.name = spec.field;
  const dt = new DataTransfer();
  dt.items.add(file);
  fileInput.files = dt.files;
  form.appendChild(fileInput);

  if (spec.queryField && query) {
    const qInput = document.createElement("input");
    qInput.type = "hidden";
    qInput.name = spec.queryField;
    qInput.value = query;
    form.appendChild(qInput);
  }
  document.body.appendChild(form);
  form.submit();
}

function showSearchToast(msg) {
  const el = document.getElementById("search-toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showSearchToast._tid);
  showSearchToast._tid = setTimeout(() => el.classList.add("hidden"), 3500);
}

function initSearch() {
  const form = document.getElementById("search-form");
  const pills = document.querySelectorAll(".engine-pill");
  const vPills = document.querySelectorAll(".vtarget-pill");
  const inp = document.getElementById("search-input");
  const badge = document.getElementById("bang-badge");
  const fileInp = document.getElementById("search-img-input");
  const attachBtn = document.getElementById("btn-img-attach");
  const previewBox = document.getElementById("search-img-preview");
  const thumb = document.getElementById("search-img-thumb");
  const nameEl = document.getElementById("search-img-name");
  const metaEl = document.getElementById("search-img-meta");
  const defaultPlaceholder = inp.placeholder;

  const setActiveEngine = (eng) => {
    activeEngine = eng;
    localStorage.setItem("chino_search_engine", eng);
    pills.forEach((b) => b.classList.toggle("active", b.dataset.engine === eng));
  };
  setActiveEngine(activeEngine);

  const setVisualTarget = (key) => {
    visualTarget = key;
    localStorage.setItem("chino_visual_target", key);
    vPills.forEach((b) => b.classList.toggle("active", b.dataset.vtarget === key));
  };
  setVisualTarget(visualTarget);

  const clearAttachedImage = () => {
    if (attachedImage?.url) URL.revokeObjectURL(attachedImage.url);
    attachedImage = null;
    previewBox.classList.add("hidden");
    attachBtn.classList.remove("active");
    inp.placeholder = defaultPlaceholder;
  };

  const attachImageFile = (file) => {
    if (!file || (!file.type.startsWith("image/") && !/\.(png|jpe?g|webp|gif|bmp)$/i.test(file.name))) {
      return;
    }
    if (attachedImage?.url) URL.revokeObjectURL(attachedImage.url);
    const objUrl = URL.createObjectURL(file);
    const safeFile = file.name ? file : new File([file], "clipboard-image.png", { type: file.type || "image/png" });
    attachedImage = { file: safeFile, url: objUrl, width: 0, height: 0 };
    thumb.src = objUrl;
    nameEl.textContent = safeFile.name;
    const kb = Math.max(1, Math.round(safeFile.size / 1024));
    metaEl.textContent = `${kb} KB · memuat...`;
    const probe = new Image();
    probe.onload = () => {
      if (!attachedImage || attachedImage.url !== objUrl) return;
      attachedImage.width = probe.naturalWidth;
      attachedImage.height = probe.naturalHeight;
      metaEl.textContent = `${probe.naturalWidth}×${probe.naturalHeight} · ${kb} KB`;
    };
    probe.src = objUrl;
    if (activeEngine === "openwebui") setVisualTarget("openwebui");
    previewBox.classList.remove("hidden");
    attachBtn.classList.add("active");
    inp.placeholder = "Tambah keterangan (opsional), lalu Enter untuk mencari dengan gambar...";
    inp.focus();
  };

  pills.forEach((btn) => {
    btn.addEventListener("click", () => {
      setActiveEngine(btn.dataset.engine);
      inp.focus();
    });
  });

  vPills.forEach((btn) => {
    btn.addEventListener("click", () => {
      setVisualTarget(btn.dataset.vtarget);
      inp.focus();
    });
  });

  attachBtn.addEventListener("click", () => fileInp.click());
  fileInp.addEventListener("change", () => {
    const f = fileInp.files?.[0];
    fileInp.value = "";
    if (f) attachImageFile(f);
  });
  document.getElementById("btn-img-clear").addEventListener("click", clearAttachedImage);

  // Drag & drop gambar langsung ke kotak search
  form.addEventListener("dragover", (ev) => {
    if ([...(ev.dataTransfer?.types || [])].includes("Files")) {
      ev.preventDefault();
      form.classList.add("drag-over");
    }
  });
  form.addEventListener("dragleave", () => form.classList.remove("drag-over"));
  form.addEventListener("drop", (ev) => {
    form.classList.remove("drag-over");
    const file = [...(ev.dataTransfer?.files || [])].find((f) => f.type.startsWith("image/"));
    if (file) {
      ev.preventDefault();
      attachImageFile(file);
    }
  });

  // Paste gambar dari clipboard (Ctrl+V di searchbar atau halaman)
  document.addEventListener("paste", (ev) => {
    const tag = document.activeElement?.tagName || "";
    if (tag === "TEXTAREA" || document.activeElement?.closest("dialog")) return;
    const item = [...(ev.clipboardData?.items || [])].find((it) => it.type.startsWith("image/"));
    const file = item?.getAsFile();
    if (file) {
      ev.preventDefault();
      attachImageFile(file);
      showSearchToast("Gambar ditempel ke kolom pencarian — tekan Enter untuk mencari.");
    }
  });

  inp.addEventListener("input", () => {
    const m = inp.value.match(/^!([a-z]+)\b/i);
    const key = m && m[1].toLowerCase();
    const engKey = key && BANGS[key];
    if (key && VISUAL_SEARCH[key]) {
      badge.textContent = `Visual: ${VISUAL_SEARCH[key].name}`;
      badge.classList.remove("hidden");
    } else if (key === "sauce") {
      badge.textContent = "Visual: SauceNAO";
      badge.classList.remove("hidden");
    } else if (engKey && ENGINES[engKey]) {
      badge.textContent = `Bang: ${ENGINES[engKey].name}`;
      badge.classList.remove("hidden");
    } else {
      badge.classList.add("hidden");
    }
  });

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const raw = inp.value.trim();

    if (attachedImage) {
      let target = visualTarget;
      let query = raw;
      const bm = raw.match(/^!(lens|yandex|sauce|saucenao|ai)\b\s*([\s\S]*)$/i);
      if (bm) {
        const k = bm[1].toLowerCase();
        target = k === "ai" ? "openwebui" : (k === "sauce" ? "saucenao" : k);
        query = bm[2].trim();
      }
      if (target === "openwebui") {
        try {
          const pngBlob = await fileToPngBlob(attachedImage.file);
          await navigator.clipboard.write([new ClipboardItem({ "image/png": pngBlob })]);
          showSearchToast("Gambar disalin ke clipboard — tinggal Ctrl+V di Open WebUI!");
        } catch {
          showSearchToast("Membuka Open WebUI (silakan lampirkan gambar)...");
        }
        const baseAi = prefs.caddyMode ? "https://ai.localhost" : "http://127.0.0.1:3000";
        const dest = query ? `${baseAi}/?q=${encodeURIComponent(query)}` : baseAi;
        setTimeout(() => { window.location.href = dest; }, 300);
        return;
      }
      submitVisualPostForm(target, attachedImage.file, query);
      return;
    }

    if (!raw) return;
    if (!attachedImage && /^!(lens|yandex|sauce|saucenao)$/i.test(raw)) {
      const m = raw.match(/^!([a-z]+)$/i)[1].toLowerCase();
      setVisualTarget(m === "sauce" ? "saucenao" : m);
      showSearchToast(`Pilih atau Paste Ctrl+V gambar untuk ${VISUAL_SEARCH[visualTarget]?.name || visualTarget}`);
      fileInp.click();
      return;
    }
    const bang = parseBang(raw);
    if (bang) {
      const url = (bang.engine === "openwebui" && prefs.caddyMode)
        ? `https://ai.localhost/?q=${encodeURIComponent(bang.query)}`
        : ENGINES[bang.engine].url + encodeURIComponent(bang.query);
      window.location.href = url;
      return;
    }
    const directUrl = looksLikeUrl(raw);
    if (directUrl) {
      window.location.href = directUrl;
      return;
    }
    const base = (activeEngine === "openwebui" && prefs.caddyMode)
      ? "https://ai.localhost/?q="
      : (ENGINES[activeEngine] || ENGINES.google).url;
    window.location.href = base + encodeURIComponent(raw);
  });
}

/* Workspace Pad: Notes, Todo, Snippets */
function initWorkspacePad() {
  const status = document.getElementById("scratch-status");
  document.querySelectorAll("[data-pad]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-pad]").forEach((b) => b.classList.toggle("active", b === btn));
      document.querySelectorAll(".pad-pane").forEach((p) => p.classList.toggle("active", p.id === `pad-${btn.dataset.pad}`));
    });
  });

  const note = document.getElementById("scratch-note");
  note.value = localStorage.getItem("chino_scratch_note") || "";
  note.addEventListener("input", () => {
    localStorage.setItem("chino_scratch_note", note.value);
    status.textContent = "Tersimpan ✓";
  });

  // Todo
  const loadTodos = () => {
    try { return JSON.parse(localStorage.getItem("chino_nt_todos") || "[]"); } catch { return []; }
  };
  const renderTodos = () => {
    const items = loadTodos();
    const ul = document.getElementById("todo-list");
    ul.textContent = "";
    const openCount = items.filter((t) => !t.done).length;
    document.getElementById("todo-count").textContent = items.length ? `(${openCount}/${items.length})` : "";
    items.forEach((todo, i) => {
      const li = document.createElement("li");
      li.className = "todo-item" + (todo.done ? " done" : "");
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = !!todo.done;
      cb.addEventListener("change", () => {
        const next = loadTodos();
        next[i].done = cb.checked;
        localStorage.setItem("chino_nt_todos", JSON.stringify(next));
        renderTodos();
      });
      const sp = document.createElement("span");
      sp.textContent = todo.text;
      const del = document.createElement("button");
      del.type = "button";
      del.className = "tile-act tile-del";
      del.textContent = "×";
      del.addEventListener("click", () => {
        const next = loadTodos().filter((_, idx) => idx !== i);
        localStorage.setItem("chino_nt_todos", JSON.stringify(next));
        renderTodos();
      });
      li.append(cb, sp, del);
      ul.appendChild(li);
    });
  };
  document.getElementById("todo-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const inp = document.getElementById("todo-input");
    const val = inp.value.trim();
    if (!val) return;
    const next = loadTodos();
    next.unshift({ text: val, done: false });
    localStorage.setItem("chino_nt_todos", JSON.stringify(next));
    inp.value = "";
    renderTodos();
  });
  renderTodos();

  // Snippets
  const loadSnips = () => {
    try { return JSON.parse(localStorage.getItem("chino_nt_snips") || "[]"); } catch { return []; }
  };
  const renderSnips = () => {
    const items = loadSnips();
    const ul = document.getElementById("snip-list");
    ul.textContent = "";
    items.forEach((sn, i) => {
      const li = document.createElement("li");
      li.className = "snip-item";
      const lbl = document.createElement("strong");
      lbl.textContent = sn.label || "Snippet";
      const code = document.createElement("code");
      code.textContent = sn.val;
      const cp = document.createElement("button");
      cp.type = "button";
      cp.className = "mini-btn";
      cp.textContent = "Copy";
      cp.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(sn.val);
          status.textContent = "Disalin ✓";
        } catch {}
      });
      const del = document.createElement("button");
      del.type = "button";
      del.className = "tile-act tile-del";
      del.textContent = "×";
      del.addEventListener("click", () => {
        const next = loadSnips().filter((_, idx) => idx !== i);
        localStorage.setItem("chino_nt_snips", JSON.stringify(next));
        renderSnips();
      });
      li.append(lbl, code, cp, del);
      ul.appendChild(li);
    });
  };
  document.getElementById("snip-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const lbl = document.getElementById("snip-label");
    const val = document.getElementById("snip-val");
    if (!val.value.trim()) return;
    const next = loadSnips();
    next.unshift({ label: lbl.value.trim() || "Cmd", val: val.value.trim() });
    localStorage.setItem("chino_nt_snips", JSON.stringify(next));
    lbl.value = "";
    val.value = "";
    renderSnips();
  });
  renderSnips();
}

/* Built-in Pomodoro Focus Timer */
let pomo = { total: 25 * 60, left: 25 * 60, running: false, timerId: null };

function chimeSoft() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    [523.25, 659.25, 783.99].forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.frequency.value = freq;
      osc.type = "sine";
      gain.gain.setValueAtTime(0.08, ctx.currentTime + i * 0.14);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + i * 0.14 + 0.45);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(ctx.currentTime + i * 0.14);
      osc.stop(ctx.currentTime + i * 0.14 + 0.46);
    });
  } catch {}
}

function renderPomo() {
  const mm = String(Math.floor(pomo.left / 60)).padStart(2, "0");
  const ss = String(pomo.left % 60).padStart(2, "0");
  document.getElementById("pomo-time").textContent = `${mm}:${ss}`;
  document.getElementById("pomo-state").textContent = pomo.running ? "⏸" : "▶";
  document.getElementById("pomo-dot").classList.toggle("running", pomo.running);
}

function initPomodoro() {
  const btn = document.getElementById("btn-pomo-toggle");
  btn.addEventListener("click", () => {
    pomo.running = !pomo.running;
    if (pomo.running) {
      pomo.timerId = setInterval(() => {
        if (pomo.left > 1) {
          pomo.left -= 1;
        } else {
          pomo.left = pomo.total;
          pomo.running = false;
          clearInterval(pomo.timerId);
          chimeSoft();
        }
        renderPomo();
      }, 1000);
    } else {
      clearInterval(pomo.timerId);
    }
    renderPomo();
  });
  btn.addEventListener("contextmenu", (ev) => {
    ev.preventDefault();
    pomo.running = false;
    clearInterval(pomo.timerId);
    pomo.left = pomo.total;
    renderPomo();
  });
  renderPomo();
}

/* Studio Drawer + Thumbnails */
function syncStudioControls() {
  document.getElementById("rng-blur").value = prefs.blur;
  document.getElementById("val-blur").textContent = `${prefs.blur}px`;
  document.getElementById("rng-dim").value = prefs.dim;
  document.getElementById("val-dim").textContent = `${prefs.dim}%`;
  document.getElementById("rng-sat").value = prefs.saturation;
  document.getElementById("val-sat").textContent = `${prefs.saturation}%`;
  document.getElementById("rng-msize").value = prefs.mascotSize;
  document.getElementById("val-msize").textContent = `${prefs.mascotSize}px`;
  document.getElementById("rng-mop").value = prefs.mascotOpacity;
  document.getElementById("val-mop").textContent = `${prefs.mascotOpacity}%`;
  document.getElementById("rng-glass").value = prefs.glass;
  document.getElementById("val-glass").textContent = `${prefs.glass}%`;
  document.getElementById("chk-mfloat").checked = !!prefs.mascotFloat;
  document.getElementById("chk-seconds").checked = !!prefs.showSeconds;

  document.querySelectorAll("#mascot-pos-row .chip-btn").forEach((b) => b.classList.toggle("active", b.dataset.pos === prefs.mascotPos));
  document.querySelectorAll("#layout-row .chip-btn").forEach((b) => b.classList.toggle("active", b.dataset.layout === prefs.layout));
  document.querySelectorAll("#accent-row .swatch").forEach((b) => b.classList.toggle("active", b.dataset.accent === prefs.accent));
  document.querySelectorAll("#wp-gallery .thumb-item").forEach((b) => b.classList.toggle("active", b.dataset.id === prefs.wallpaper));
  document.querySelectorAll("#spr-gallery .thumb-item").forEach((b) => b.classList.toggle("active", b.dataset.id === prefs.mascotId));
}

function renderGalleries() {
  const wpBox = document.getElementById("wp-gallery");
  wpBox.textContent = "";
  const wpChoices = [
    { id: "sync", name: "Sync Tema/CLI", src: gallery.wallpapers[0]?.src || "assets/bg-mocha.png" },
    ...gallery.wallpapers,
    ...(customMediaCache.custom_wp ? [{ id: "uploaded", name: "Upload Saya", src: customMediaCache.custom_wp }] : []),
    { id: "none", name: "Polos Tanpa WP", src: "" },
  ];
  wpChoices.forEach((item) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "thumb-item";
    btn.dataset.id = item.id;
    if (item.src) {
      const img = document.createElement("img");
      img.src = item.src;
      img.loading = "lazy";
      btn.appendChild(img);
    }
    const sp = document.createElement("span");
    sp.textContent = item.name;
    btn.appendChild(sp);
    btn.addEventListener("click", () => {
      prefs.wallpaper = item.id;
      savePrefs();
      applyAppearance();
    });
    wpBox.appendChild(btn);
  });

  const sprBox = document.getElementById("spr-gallery");
  sprBox.textContent = "";
  const sprChoices = [
    ...gallery.sprites,
    ...(customMediaCache.custom_spr ? [{ id: "uploaded", name: "Upload Saya", src: customMediaCache.custom_spr }] : []),
  ];
  sprChoices.forEach((item) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "thumb-item";
    btn.dataset.id = item.id;
    const img = document.createElement("img");
    img.src = item.src;
    img.loading = "lazy";
    const sp = document.createElement("span");
    sp.textContent = item.name;
    btn.append(img, sp);
    btn.addEventListener("click", () => {
      prefs.mascotId = item.id;
      if (prefs.mascotPos === "hidden") prefs.mascotPos = "hero";
      savePrefs();
      applyAppearance();
    });
    sprBox.appendChild(btn);
  });
}

function readUploadAsDataUrl(file, cb) {
  const reader = new FileReader();
  reader.onload = () => { if (typeof reader.result === "string") cb(reader.result); };
  reader.readAsDataURL(file);
}

function initStudio() {
  const drawer = document.getElementById("studio-drawer");
  const toggleStudio = (open) => {
    const next = open === undefined ? !drawer.classList.contains("open") : open;
    drawer.classList.toggle("open", next);
    drawer.setAttribute("aria-hidden", next ? "false" : "true");
  };
  document.getElementById("btn-studio").addEventListener("click", () => toggleStudio());
  document.getElementById("btn-close-studio").addEventListener("click", () => toggleStudio(false));

  const bindRange = (id, key) => {
    document.getElementById(id).addEventListener("input", (ev) => {
      prefs[key] = Number(ev.target.value);
      savePrefs();
      applyAppearance();
    });
  };
  bindRange("rng-blur", "blur");
  bindRange("rng-dim", "dim");
  bindRange("rng-sat", "saturation");
  bindRange("rng-msize", "mascotSize");
  bindRange("rng-mop", "mascotOpacity");
  bindRange("rng-glass", "glass");

  document.getElementById("chk-mfloat").addEventListener("change", (ev) => {
    prefs.mascotFloat = ev.target.checked;
    savePrefs();
    applyAppearance();
  });
  document.getElementById("chk-seconds").addEventListener("change", (ev) => {
    prefs.showSeconds = ev.target.checked;
    savePrefs();
    updateClock();
  });

  document.querySelectorAll("#mascot-pos-row .chip-btn").forEach((b) => b.addEventListener("click", () => {
    prefs.mascotPos = b.dataset.pos;
    savePrefs();
    applyAppearance();
  }));
  document.querySelectorAll("#layout-row .chip-btn").forEach((b) => b.addEventListener("click", () => {
    prefs.layout = b.dataset.layout;
    savePrefs();
    applyAppearance();
  }));
  document.querySelectorAll("#accent-row .swatch").forEach((b) => b.addEventListener("click", () => {
    prefs.accent = b.dataset.accent;
    savePrefs();
    applyAppearance();
  }));

  document.getElementById("btn-sync-bg").addEventListener("click", () => {
    prefs.wallpaper = "sync";
    prefs.mascotId = "sync";
    savePrefs();
    applyAppearance();
  });

  document.getElementById("inp-upload-wp").addEventListener("change", (ev) => {
    const f = ev.target.files?.[0];
    if (!f) return;
    readUploadAsDataUrl(f, async (url) => {
      await putMedia("custom_wp", url);
      prefs.wallpaper = "uploaded";
      savePrefs();
      renderGalleries();
      applyAppearance();
    });
  });

  document.getElementById("inp-upload-spr").addEventListener("change", (ev) => {
    const f = ev.target.files?.[0];
    if (!f) return;
    readUploadAsDataUrl(f, async (url) => {
      await putMedia("custom_spr", url);
      prefs.mascotId = "uploaded";
      if (prefs.mascotPos === "hidden") prefs.mascotPos = "hero";
      savePrefs();
      renderGalleries();
      applyAppearance();
    });
  });

  document.getElementById("btn-export-cfg").addEventListener("click", () => {
    const dump = {
      prefs,
      links: loadLinks(),
      customDevs: loadCustomDevs(),
      todos: JSON.parse(localStorage.getItem("chino_nt_todos") || "[]"),
      snippets: JSON.parse(localStorage.getItem("chino_nt_snips") || "[]"),
    };
    const blob = new Blob([JSON.stringify(dump, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "chino-chromium-home-config.json";
    a.click();
  });

  document.getElementById("inp-import-cfg").addEventListener("change", (ev) => {
    const f = ev.target.files?.[0];
    if (!f) return;
    f.text().then((txt) => {
      const data = JSON.parse(txt);
      if (data.prefs) { prefs = { ...DEFAULT_PREFS, ...data.prefs }; savePrefs(); }
      if (Array.isArray(data.links)) saveLinks(data.links);
      if (Array.isArray(data.customDevs)) saveCustomDevs(data.customDevs);
      if (Array.isArray(data.todos)) localStorage.setItem("chino_nt_todos", JSON.stringify(data.todos));
      if (Array.isArray(data.snippets)) localStorage.setItem("chino_nt_snips", JSON.stringify(data.snippets));
      location.reload();
    }).catch(() => {});
  });

  document.getElementById("btn-reset-cfg").addEventListener("click", () => {
    prefs = { ...DEFAULT_PREFS };
    savePrefs();
    applyAppearance();
  });

  return toggleStudio;
}

/* Command Palette (Ctrl + K) */
function initPalette(toggleStudio) {
  const dlg = document.getElementById("palette-dialog");
  const inp = document.getElementById("palette-input");
  const listEl = document.getElementById("palette-results");
  let sel = 0;

  const actions = () => {
    const items = [];
    loadLinks().forEach((l) => items.push({ title: l.title, sub: l.url, run: () => { window.location.href = l.url; } }));
    getAllDevServices().forEach((d) => {
      const u = (prefs.caddyMode && d.caddy) ? d.caddy : d.url;
      items.push({ title: `Dev · ${d.title}`, sub: u, run: () => { window.location.href = u; } });
    });
    items.push(
      { title: "Cari dengan Gambar (Upload Foto)", sub: "Google Lens / Yandex / SauceNAO / Open WebUI", run: () => document.getElementById("search-img-input").click() },
      { title: "Acak Mascot Kafuu Chino", sub: "Ganti sprite Chino", run: () => cycleMascot() },
      { title: "Acak Wallpaper Kafuu Chino", sub: "Pilih wallpaper acak", run: () => {
        const wps = gallery.wallpapers;
        if (wps.length) { prefs.wallpaper = wps[Math.floor(Math.random() * wps.length)].id; savePrefs(); applyAppearance(); }
      } },
      { title: "Toggle Zen Mode", sub: "Fokus minimalis [Z]", run: () => { prefs.zen = !prefs.zen; savePrefs(); applyAppearance(); } },
      { title: "Buka Studio Kustomisasi", sub: "Atur wallpaper, mascot & kaca [C]", run: () => toggleStudio(true) },
      { title: "Ganti Tema (Sync / Mocha / Latte)", sub: "Mode warna New Tab", run: () => cycleTheme() },
      { title: "Ping Ulang Service Lokal", sub: "Cek Docker / AI / Caddy", run: () => pingDevServices() },
    );
    return items;
  };

  const render = () => {
    const q = inp.value.trim();
    const low = q.toLowerCase();
    const all = actions();
    let matched = all.filter((it) => !low || it.title.toLowerCase().includes(low) || it.sub.toLowerCase().includes(low)).slice(0, 12);

    const bang = parseBang(q);
    if (bang) {
      matched = [{
        title: `Cari di ${ENGINES[bang.engine].name}: "${bang.query}"`,
        sub: ENGINES[bang.engine].url,
        run: () => { window.location.href = ENGINES[bang.engine].url + encodeURIComponent(bang.query); },
      }, ...matched];
    } else if (q && !matched.length) {
      matched = [{
        title: `Cari di Google: "${q}"`,
        sub: "Pencarian langsung",
        run: () => { window.location.href = ENGINES.google.url + encodeURIComponent(q); },
      }];
    }

    sel = Math.min(sel, Math.max(0, matched.length - 1));
    listEl.textContent = "";
    matched.forEach((it, idx) => {
      const li = document.createElement("li");
      li.className = "palette-item" + (idx === sel ? " active" : "");
      const st = document.createElement("strong");
      st.textContent = it.title;
      const sm = document.createElement("small");
      sm.textContent = it.sub;
      li.append(st, sm);
      li.addEventListener("click", () => { dlg.close(); it.run(); });
      listEl.appendChild(li);
    });
    dlg._matched = matched;
  };

  const open = () => {
    inp.value = "";
    sel = 0;
    render();
    dlg.showModal();
    inp.focus();
  };

  document.getElementById("btn-palette").addEventListener("click", open);
  inp.addEventListener("input", () => { sel = 0; render(); });
  inp.addEventListener("keydown", (ev) => {
    const m = dlg._matched || [];
    if (ev.key === "ArrowDown") { ev.preventDefault(); sel = (sel + 1) % Math.max(1, m.length); render(); }
    else if (ev.key === "ArrowUp") { ev.preventDefault(); sel = (sel - 1 + Math.max(1, m.length)) % Math.max(1, m.length); render(); }
    else if (ev.key === "Enter" && m[sel]) { ev.preventDefault(); dlg.close(); m[sel].run(); }
  });
  dlg.addEventListener("click", (ev) => { if (ev.target === dlg) dlg.close(); });
  return open;
}

/* Helpers & Dialogs */
function cycleMascot() {
  if (!gallery.sprites.length) return;
  const idx = gallery.sprites.findIndex((s) => s.id === prefs.mascotId);
  const next = gallery.sprites[(idx + 1) % gallery.sprites.length];
  prefs.mascotId = next.id;
  if (prefs.mascotPos === "hidden") prefs.mascotPos = "hero";
  savePrefs();
  applyAppearance();
}

function cycleTheme() {
  const order = ["sync", "mocha", "latte"];
  prefs.theme = order[(order.indexOf(prefs.theme) + 1) % order.length];
  savePrefs();
  applyAppearance();
}

function openLinkDialog(editIdx = -1, item = null) {
  const dlg = document.getElementById("add-dialog");
  document.getElementById("add-dialog-title").textContent = editIdx >= 0 ? "Edit Shortcut" : "Tambah Shortcut Baru";
  document.getElementById("inp-edit-idx").value = String(editIdx);
  document.getElementById("inp-title").value = item?.title || "";
  document.getElementById("inp-url").value = item?.url || "";
  document.getElementById("inp-cat").value = item?.cat || "daily";
  document.getElementById("inp-icon").value = item?.icon || "globe";
  dlg.showModal();
}

function initControls(toggleStudio, openPalette) {
  document.getElementById("btn-cycle-mascot").addEventListener("click", cycleMascot);
  document.getElementById("mascot-img").addEventListener("click", cycleMascot);
  document.getElementById("mascot-corner-img").addEventListener("click", cycleMascot);
  document.getElementById("btn-theme").addEventListener("click", cycleTheme);
  document.getElementById("btn-zen").addEventListener("click", () => {
    prefs.zen = !prefs.zen;
    savePrefs();
    applyAppearance();
  });

  document.querySelectorAll("#cat-tabs .mini-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeCat = btn.dataset.cat;
      document.querySelectorAll("#cat-tabs .mini-tab").forEach((b) => b.classList.toggle("active", b === btn));
      renderLinks();
    });
  });

  document.getElementById("btn-caddy-mode").addEventListener("click", () => {
    prefs.caddyMode = !prefs.caddyMode;
    savePrefs();
    renderDevGrid();
  });
  document.getElementById("btn-ping-dev").addEventListener("click", pingDevServices);

  // Add/Edit Link dialog
  const linkDlg = document.getElementById("add-dialog");
  document.getElementById("btn-add-link").addEventListener("click", () => openLinkDialog(-1));
  document.getElementById("btn-cancel-add").addEventListener("click", () => linkDlg.close());
  document.getElementById("add-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const editIdx = parseInt(document.getElementById("inp-edit-idx").value, 10);
    const entry = {
      title: document.getElementById("inp-title").value.trim(),
      url: document.getElementById("inp-url").value.trim(),
      cat: document.getElementById("inp-cat").value,
      icon: document.getElementById("inp-icon").value,
      color: "var(--accent)",
    };
    if (!entry.title || !entry.url) return;
    const list = loadLinks();
    if (editIdx >= 0 && editIdx < list.length) list[editIdx] = entry;
    else list.push(entry);
    saveLinks(list);
    renderLinks();
    linkDlg.close();
  });

  // Add Custom Dev Port dialog
  const devDlg = document.getElementById("dev-dialog");
  document.getElementById("btn-add-dev").addEventListener("click", () => devDlg.showModal());
  document.getElementById("btn-cancel-dev").addEventListener("click", () => devDlg.close());
  document.getElementById("dev-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const title = document.getElementById("inp-dev-title").value.trim();
    let rawUrl = document.getElementById("inp-dev-url").value.trim();
    const sub = document.getElementById("inp-dev-sub").value.trim();
    if (!title || !rawUrl) return;
    if (/^\d+$/.test(rawUrl)) rawUrl = `http://127.0.0.1:${rawUrl}`;
    else if (!/^https?:\/\//i.test(rawUrl)) rawUrl = `https://${rawUrl}`;
    const list = loadCustomDevs();
    list.push({ title, url: rawUrl, caddy: rawUrl, sub: sub || rawUrl.replace(/^https?:\/\//, ""), icon: "code", color: "var(--accent)" });
    saveCustomDevs(list);
    document.getElementById("dev-form").reset();
    devDlg.close();
    renderDevGrid();
    pingDevServices();
  });

  // Global keyboard shortcuts inside New Tab
  document.addEventListener("keydown", (ev) => {
    const tag = document.activeElement?.tagName || "";
    const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
    if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") {
      ev.preventDefault();
      openPalette();
      return;
    }
    if (ev.key === "Escape") {
      toggleStudio(false);
      return;
    }
    if (typing) return;
    if (ev.key === "/") {
      ev.preventDefault();
      document.getElementById("search-input").focus();
    } else if (ev.key.toLowerCase() === "z") {
      prefs.zen = !prefs.zen;
      savePrefs();
      applyAppearance();
    } else if (ev.key.toLowerCase() === "c") {
      toggleStudio();
    }
  });
}

(async function boot() {
  await loadAllMedia();
  const g = await fetchJsonSafe("assets/gallery.json");
  if (g && Array.isArray(g.wallpapers) && Array.isArray(g.sprites)) {
    gallery = {
      wallpapers: g.wallpapers.length ? g.wallpapers : FALLBACK_GALLERY.wallpapers,
      sprites: g.sprites.length ? g.sprites : FALLBACK_GALLERY.sprites,
    };
  }
  updateClock();
  setInterval(updateClock, 1000);
  renderGalleries();
  await applyAppearance();
  renderLinks();
  renderDevGrid();
  pingDevServices();
  setInterval(pingDevServices, 15000);
  initSearch();
  initWorkspacePad();
  initPomodoro();
  const toggleStudio = initStudio();
  const openPalette = initPalette(toggleStudio);
  initControls(toggleStudio, openPalette);
})();
