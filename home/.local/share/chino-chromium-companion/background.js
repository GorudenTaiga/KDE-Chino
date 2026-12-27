const TRACKING_PARAMS = new Set([
  "fbclid", "gclid", "dclid", "gbraid", "wbraid", "msclkid", "igshid", "mc_cid",
  "mc_eid", "oly_anon_id", "oly_enc_id", "vero_id", "_hsenc", "_hsmi", "si",
  "spm", "ref_src", "ref_url", "feature", "yclid", "__tn__", "cft"
]);

const GROUP_COLORS = ["blue", "purple", "cyan", "green", "pink", "yellow", "orange", "grey"];

const LOCAL_STACK = [
  { key: "ai", title: "Open WebUI (AI)", url: "https://ai.localhost" },
  { key: "adminer", title: "Adminer DB", url: "https://adminer.localhost" },
  { key: "mailpit", title: "Mailpit SMTP", url: "https://mailpit.localhost" },
  { key: "s3", title: "MinIO S3", url: "https://s3.localhost" },
  { key: "dozzle", title: "Dozzle Logs", url: "https://dozzle.localhost" },
  { key: "qdrant", title: "Qdrant Vector", url: "https://qdrant.localhost/dashboard" }
];

const QUICK_SEARCH = {
  gh: { name: "GitHub", url: "https://github.com/search?q=" },
  aw: { name: "Arch Wiki", url: "https://wiki.archlinux.org/index.php?search=" },
  mdn: { name: "MDN Web Docs", url: "https://developer.mozilla.org/en-US/search?q=" },
  npm: { name: "npm", url: "https://www.npmjs.com/search?q=" },
  pypi: { name: "PyPI", url: "https://pypi.org/search/?q=" },
  yt: { name: "YouTube", url: "https://www.youtube.com/results?search_query=" },
  ai: { name: "Open WebUI", url: "https://ai.localhost/?q=" }
};

function cleanUrlString(rawUrl) {
  try {
    const u = new URL(rawUrl);
    if (!/^https?:$/i.test(u.protocol)) return rawUrl;
    for (const k of [...u.searchParams.keys()]) {
      if (k.startsWith("utm_") || TRACKING_PARAMS.has(k.toLowerCase())) {
        u.searchParams.delete(k);
      }
    }
    return u.toString();
  } catch {
    return rawUrl;
  }
}

function xmlEscape(s) {
  return String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function isInjectableUrl(url) {
  return typeof url === "string" && /^https?:\/\//i.test(url);
}

function domainOf(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "";
  }
}

async function copyTextInTab(tabId, text, notice) {
  if (!tabId) return;
  try {
    await chrome.scripting.executeScript({
      target: { tabId },
      func: (val, msg) => {
        navigator.clipboard?.writeText(val).catch(() => {});
        if (!msg) return;
        const id = "__chino_companion_toast__";
        document.getElementById(id)?.remove();
        const el = document.createElement("div");
        el.id = id;
        el.textContent = msg;
        Object.assign(el.style, {
          position: "fixed",
          bottom: "20px",
          right: "20px",
          zIndex: "2147483647",
          padding: "10px 14px",
          borderRadius: "10px",
          background: "rgba(30, 30, 46, 0.94)",
          color: "#74c7ec",
          border: "1px solid rgba(116, 199, 236, 0.55)",
          fontFamily: "system-ui, sans-serif",
          fontSize: "13px",
          fontWeight: "600",
          boxShadow: "0 10px 28px rgba(0, 0, 0, 0.45)"
        });
        document.body?.appendChild(el);
        setTimeout(() => el.remove(), 2200);
      },
      args: [text, notice || ""]
    });
  } catch {}
}

const DARK_CSS = `
  html[data-chino-dark="1"] {
    filter: invert(0.91) hue-rotate(180deg) contrast(0.96) !important;
    background: #11111b !important;
  }
  html[data-chino-dark="1"] img,
  html[data-chino-dark="1"] video,
  html[data-chino-dark="1"] picture,
  html[data-chino-dark="1"] canvas,
  html[data-chino-dark="1"] [style*="background-image"] {
    filter: invert(1) hue-rotate(180deg) !important;
  }
`;

const GRID_CSS = `
  html[data-chino-grid="1"] * {
    outline: 1px solid rgba(116, 199, 236, 0.42) !important;
  }
  html[data-chino-grid="1"] div,
  html[data-chino-grid="1"] section,
  html[data-chino-grid="1"] main {
    outline-color: rgba(203, 166, 247, 0.5) !important;
  }
`;

async function setPageAttr(tabId, attrName, cssText, forceState) {
  if (!tabId) return false;
  const results = await chrome.scripting.executeScript({
    target: { tabId },
    func: (attr, css, forced) => {
      const root = document.documentElement;
      const cur = root.getAttribute(attr) === "1";
      const next = typeof forced === "boolean" ? forced : !cur;
      const styleId = `__chino_style_${attr}__`;
      if (next) {
        if (!document.getElementById(styleId)) {
          const st = document.createElement("style");
          st.id = styleId;
          st.textContent = css;
          (document.head || root).appendChild(st);
        }
        root.setAttribute(attr, "1");
      } else {
        root.removeAttribute(attr);
        document.getElementById(styleId)?.remove();
      }
      return next;
    },
    args: [attrName, cssText, forceState]
  });
  return !!results?.[0]?.result;
}

async function toggleSiteDark(tab) {
  if (!tab || !isInjectableUrl(tab.url)) return false;
  const host = domainOf(tab.url);
  const next = await setPageAttr(tab.id, "data-chino-dark", DARK_CSS, undefined);
  const { darkSites = {} } = await chrome.storage.local.get("darkSites");
  if (host) {
    if (next) darkSites[host] = true;
    else delete darkSites[host];
    await chrome.storage.local.set({ darkSites });
  }
  return next;
}

async function autoGroupDomainTabs(windowId) {
  const tabs = await chrome.tabs.query({ windowId });
  const buckets = new Map();
  for (const t of tabs) {
    if (t.pinned) continue;
    const host = domainOf(t.url) || "lainnya";
    if (!buckets.has(host)) buckets.set(host, []);
    buckets.get(host).push(t.id);
  }
  let idx = 0;
  let groupedCount = 0;
  for (const [host, ids] of buckets.entries()) {
    if (ids.length < 2) continue;
    const gid = await chrome.tabs.group({ tabIds: ids });
    await chrome.tabGroups.update(gid, {
      title: host.replace(/\.(com|org|net|io|dev|id)$/i, ""),
      color: GROUP_COLORS[idx % GROUP_COLORS.length]
    });
    idx++;
    groupedCount += ids.length;
  }
  return groupedCount;
}

async function appendClipping(clip) {
  const { webClips = [] } = await chrome.storage.local.get("webClips");
  webClips.unshift({
    text: clip.text,
    url: cleanUrlString(clip.url),
    title: clip.title || domainOf(clip.url),
    at: Date.now()
  });
  await chrome.storage.local.set({ webClips: webClips.slice(0, 60) });
}

function setupContextMenus() {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: "chino-clean-url",
      title: "Chino: Salin URL Bersih (Bebas Tracking)",
      contexts: ["page", "link"]
    });
    chrome.contextMenus.create({
      id: "chino-copy-md",
      title: "Chino: Salin sebagai Markdown [Judul](URL)",
      contexts: ["page", "link"]
    });
    chrome.contextMenus.create({
      id: "chino-clip-text",
      title: "Chino: Simpan Kutipan ke Studio Notes",
      contexts: ["selection"]
    });
    chrome.contextMenus.create({
      id: "chino-search-aw",
      title: "Chino: Cari \"%s\" di Arch Wiki",
      contexts: ["selection"]
    });
    chrome.contextMenus.create({
      id: "chino-search-gh",
      title: "Chino: Cari \"%s\" di GitHub",
      contexts: ["selection"]
    });
    chrome.contextMenus.create({
      id: "chino-ask-ai",
      title: "Chino: Tanya \"%s\" ke Open WebUI",
      contexts: ["selection"]
    });
    chrome.contextMenus.create({
      id: "chino-img-lens",
      title: "Chino: Cari Gambar di Google Lens",
      contexts: ["image"]
    });
    chrome.contextMenus.create({
      id: "chino-img-saucenao",
      title: "Chino: Cari Ilustrasi / Sumber di SauceNAO",
      contexts: ["image"]
    });
    chrome.contextMenus.create({
      id: "chino-img-yandex",
      title: "Chino: Cari Gambar di Yandex Images",
      contexts: ["image"]
    });
  });
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.sidePanel?.setPanelBehavior?.({ openPanelOnActionClick: true }).catch(() => {});
  setupContextMenus();
});

chrome.runtime.onStartup.addListener(() => {
  chrome.sidePanel?.setPanelBehavior?.({ openPanelOnActionClick: true }).catch(() => {});
  setupContextMenus();
});

chrome.tabs.onUpdated.addListener(async (tabId, changeInfo, tab) => {
  if (changeInfo.status !== "complete" || !isInjectableUrl(tab?.url)) return;
  const host = domainOf(tab.url);
  if (!host) return;
  const { darkSites = {}, gridTabs = {} } = await chrome.storage.local.get(["darkSites", "gridTabs"]);
  if (darkSites[host]) {
    setPageAttr(tabId, "data-chino-dark", DARK_CSS, true).catch(() => {});
  }
  if (gridTabs[tabId]) {
    setPageAttr(tabId, "data-chino-grid", GRID_CSS, true).catch(() => {});
  }
});

chrome.tabs.onRemoved.addListener(async (tabId) => {
  const { gridTabs = {} } = await chrome.storage.local.get("gridTabs");
  if (gridTabs[tabId]) {
    delete gridTabs[tabId];
    await chrome.storage.local.set({ gridTabs });
  }
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  const rawUrl = info.linkUrl || info.pageUrl || tab?.url || "";
  const cleaned = cleanUrlString(rawUrl);

  if (info.menuItemId === "chino-clean-url") {
    await copyTextInTab(tab?.id, cleaned, "URL bersih disalin!");
  } else if (info.menuItemId === "chino-copy-md") {
    const label = (info.selectionText || tab?.title || domainOf(cleaned) || "Link").replace(/[[\]]/g, "");
    await copyTextInTab(tab?.id, `[${label}](${cleaned})`, "Link Markdown disalin!");
  } else if (info.menuItemId === "chino-clip-text" && info.selectionText) {
    await appendClipping({ text: info.selectionText.trim(), url: cleaned, title: tab?.title });
    await copyTextInTab(tab?.id, info.selectionText.trim(), "Kutipan disimpan ke Chino Side Panel!");
  } else if (info.menuItemId === "chino-search-aw" && info.selectionText) {
    chrome.tabs.create({ url: QUICK_SEARCH.aw.url + encodeURIComponent(info.selectionText.trim()) });
  } else if (info.menuItemId === "chino-search-gh" && info.selectionText) {
    chrome.tabs.create({ url: QUICK_SEARCH.gh.url + encodeURIComponent(info.selectionText.trim()) });
  } else if (info.menuItemId === "chino-ask-ai" && info.selectionText) {
    const prompt = `${info.selectionText.trim()}\n\nSumber: ${cleaned}`;
    chrome.tabs.create({ url: `https://ai.localhost/?q=${encodeURIComponent(prompt)}` });
  } else if (info.menuItemId === "chino-img-lens" && info.srcUrl) {
    chrome.tabs.create({ url: `https://lens.google.com/uploadbyurl?url=${encodeURIComponent(info.srcUrl)}` });
  } else if (info.menuItemId === "chino-img-saucenao" && info.srcUrl) {
    chrome.tabs.create({ url: `https://saucenao.com/search.php?url=${encodeURIComponent(info.srcUrl)}` });
  } else if (info.menuItemId === "chino-img-yandex" && info.srcUrl) {
    chrome.tabs.create({ url: `https://yandex.com/images/search?rpt=imageview&url=${encodeURIComponent(info.srcUrl)}` });
  }
});

chrome.commands.onCommand.addListener(async (cmd) => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab) return;
  if (cmd === "copy-clean-url") {
    const clean = cleanUrlString(tab.url || "");
    await copyTextInTab(tab.id, clean, "URL bersih disalin!");
  } else if (cmd === "toggle-dark-site") {
    const enabled = await toggleSiteDark(tab);
    await copyTextInTab(tab.id, tab.url, enabled ? "Catppuccin Dark aktif di situs ini" : "Filter gelap dimatikan");
  } else if (cmd === "toggle-dev-grid" && isInjectableUrl(tab.url)) {
    const on = await setPageAttr(tab.id, "data-chino-grid", GRID_CSS, undefined);
    const { gridTabs = {} } = await chrome.storage.local.get("gridTabs");
    if (on) gridTabs[tab.id] = true;
    else delete gridTabs[tab.id];
    await chrome.storage.local.set({ gridTabs });
  }
});

chrome.omnibox.onInputChanged.addListener(async (text, suggest) => {
  const q = text.trim().toLowerCase();
  const out = [];

  for (const s of LOCAL_STACK) {
    if (!q || s.key.includes(q) || s.title.toLowerCase().includes(q)) {
      out.push({
        content: `url:${s.url}`,
        description: `<match>DevStack · ${xmlEscape(s.title)}</match> <dim>${xmlEscape(s.url)}</dim>`
      });
    }
  }

  const tabs = await chrome.tabs.query({});
  for (const t of tabs) {
    if (out.length >= 9) break;
    const hay = `${t.title || ""} ${t.url || ""}`.toLowerCase();
    if (!q || hay.includes(q)) {
      out.push({
        content: `tab:${t.windowId}:${t.id}`,
        description: `<match>Tab:</match> ${xmlEscape(t.title)} <dim>— ${xmlEscape(domainOf(t.url))}</dim>`
      });
    }
  }

  if (q === "clean" || "clean url".includes(q)) {
    out.push({ content: "cmd:clean", description: "Aksi · Bersihkan tracking parameter pada URL tab ini" });
  }
  if (q === "group" || "group tabs".includes(q)) {
    out.push({ content: "cmd:group", description: "Aksi · Kelompokkan semua tab berdasarkan domain" });
  }
  suggest(out.slice(0, 10));
});

chrome.omnibox.onInputEntered.addListener(async (text) => {
  const raw = text.trim();
  if (raw.startsWith("tab:")) {
    const [, winId, tabId] = raw.split(":").map(Number);
    if (tabId) {
      await chrome.tabs.update(tabId, { active: true });
      if (winId) await chrome.windows.update(winId, { focused: true });
    }
    return;
  }
  if (raw.startsWith("url:")) {
    const [active] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (active) await chrome.tabs.update(active.id, { url: raw.slice(4) });
    return;
  }
  if (raw === "cmd:clean" || raw.toLowerCase() === "clean") {
    const [active] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (active?.url) {
      const cleaned = cleanUrlString(active.url);
      if (cleaned !== active.url) await chrome.tabs.update(active.id, { url: cleaned });
    }
    return;
  }
  if (raw === "cmd:group" || raw.toLowerCase() === "group") {
    const [active] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (active) await autoGroupDomainTabs(active.windowId);
    return;
  }
  const bm = raw.match(/^!([a-z]+)\s+([\s\S]+)$/i);
  if (bm && QUICK_SEARCH[bm[1].toLowerCase()]) {
    const dest = QUICK_SEARCH[bm[1].toLowerCase()].url + encodeURIComponent(bm[2].trim());
    const [active] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (active) await chrome.tabs.update(active.id, { url: dest });
    return;
  }
  const matched = await chrome.tabs.query({});
  const hit = matched.find((t) => `${t.title} ${t.url}`.toLowerCase().includes(raw.toLowerCase()));
  if (hit) {
    await chrome.tabs.update(hit.id, { active: true });
    await chrome.windows.update(hit.windowId, { focused: true });
  } else if (raw) {
    chrome.tabs.create({ url: `https://www.google.com/search?q=${encodeURIComponent(raw)}` });
  }
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.type === "autoGroup") {
    autoGroupDomainTabs(msg.windowId).then((count) => sendResponse({ ok: true, count }));
    return true;
  }
  if (msg?.type === "toggleDark") {
    toggleSiteDark(msg.tab).then((enabled) => sendResponse({ ok: true, enabled }));
    return true;
  }
  if (msg?.type === "toggleGrid") {
    setPageAttr(msg.tabId, "data-chino-grid", GRID_CSS, undefined).then(async (on) => {
      const { gridTabs = {} } = await chrome.storage.local.get("gridTabs");
      if (on) gridTabs[msg.tabId] = true;
      else delete gridTabs[msg.tabId];
      await chrome.storage.local.set({ gridTabs });
      sendResponse({ ok: true, enabled: on });
    });
    return true;
  }
});
