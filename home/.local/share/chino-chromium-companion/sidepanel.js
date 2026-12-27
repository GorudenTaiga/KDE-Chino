const DEV_STACK = [
  { name: "Open WebUI (AI)", url: "https://ai.localhost", ping: "http://127.0.0.1:3000" },
  { name: "Adminer DB", url: "https://adminer.localhost", ping: "http://127.0.0.1:8080" },
  { name: "Mailpit SMTP", url: "https://mailpit.localhost", ping: "http://127.0.0.1:8025" },
  { name: "MinIO S3", url: "https://s3.localhost", ping: "http://127.0.0.1:9001" },
  { name: "Dozzle Logs", url: "https://dozzle.localhost", ping: "http://127.0.0.1:8088" },
  { name: "Qdrant Vector", url: "https://qdrant.localhost/dashboard", ping: "http://127.0.0.1:6333" },
  { name: "Ollama API", url: "http://127.0.0.1:11434", ping: "http://127.0.0.1:11434" }
];

const TRACKING_PARAMS = new Set([
  "fbclid", "gclid", "dclid", "gbraid", "wbraid", "msclkid", "igshid", "mc_cid",
  "mc_eid", "oly_anon_id", "oly_enc_id", "vero_id", "_hsenc", "_hsmi", "si",
  "spm", "ref_src", "ref_url", "feature", "yclid", "__tn__", "cft"
]);

let toastTid = null;
function toast(msg) {
  const el = document.getElementById("sp-toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toastTid);
  toastTid = setTimeout(() => el.classList.add("hidden"), 2500);
}

function cleanUrl(rawUrl) {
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

function domainOf(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "";
  }
}

function isWebUrl(url) {
  return typeof url === "string" && /^https?:\/\//i.test(url);
}

async function getActiveTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return tab || null;
}

async function refreshHeader() {
  const tab = await getActiveTab();
  const hostEl = document.getElementById("sp-host");
  if (!tab) {
    hostEl.textContent = "Tidak ada tab aktif";
    return null;
  }
  hostEl.textContent = domainOf(tab.url) || tab.title || "Browser Tab";
  const host = domainOf(tab.url);
  const { darkSites = {}, gridTabs = {} } = await chrome.storage.local.get(["darkSites", "gridTabs"]);
  const darkOn = !!(host && darkSites[host]);
  const gridOn = !!gridTabs[tab.id];
  document.getElementById("lbl-dark-state").textContent = darkOn ? "ON" : "OFF";
  document.getElementById("btn-dark-site").classList.toggle("active", darkOn);
  document.getElementById("lbl-grid-state").textContent = gridOn ? "ON" : "Outliner";
  document.getElementById("btn-grid-site").classList.toggle("active", gridOn);
  const muted = !!tab.mutedInfo?.muted;
  document.getElementById("lbl-mute").textContent = muted ? "🔊 Bunyikan Tab Ini" : "🔇 Bisukan Tab Ini";
  return tab;
}

async function runOnTab(tab, func, args = []) {
  if (!tab || !isWebUrl(tab.url)) {
    toast("Fitur ini hanya bekerja pada halaman http(s)");
    return null;
  }
  try {
    const res = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func, args });
    return res?.[0]?.result ?? null;
  } catch (e) {
    toast("Halaman memblokir skrip: " + (e.message || e));
    return null;
  }
}

/* --- Theme --- */
async function initTheme() {
  const { spTheme = "mocha" } = await chrome.storage.local.get("spTheme");
  const apply = (mode) => {
    document.documentElement.dataset.theme = mode;
    document.getElementById("btn-sp-theme").textContent = mode === "latte" ? "☀️" : "🌙";
  };
  apply(spTheme);
  document.getElementById("btn-sp-theme").addEventListener("click", async () => {
    const next = document.documentElement.dataset.theme === "latte" ? "mocha" : "latte";
    await chrome.storage.local.set({ spTheme: next });
    apply(next);
  });
}

/* --- Tabs navigation --- */
function initNavTabs() {
  document.querySelectorAll(".sp-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".sp-tab").forEach((b) => b.classList.toggle("active", b === btn));
      document.querySelectorAll(".sp-pane").forEach((p) => p.classList.toggle("active", p.id === `pane-${btn.dataset.tab}`));
      if (btn.dataset.tab === "tabs") renderOpenTabs();
      if (btn.dataset.tab === "notes") renderClippings();
      if (btn.dataset.tab === "dev") renderDevStack();
    });
  });
}

/* --- Page Studio Actions --- */
function initPageStudio() {
  document.getElementById("btn-dark-site").addEventListener("click", async () => {
    const tab = await getActiveTab();
    if (!tab || !isWebUrl(tab.url)) return toast("Buka situs http(s) dulu");
    const resp = await chrome.runtime.sendMessage({ type: "toggleDark", tab });
    toast(resp?.enabled ? "Dark Mode aktif untuk domain ini" : "Dark Mode dimatikan");
    await refreshHeader();
  });

  document.getElementById("btn-grid-site").addEventListener("click", async () => {
    const tab = await getActiveTab();
    if (!tab || !isWebUrl(tab.url)) return toast("Buka situs http(s) dulu");
    const resp = await chrome.runtime.sendMessage({ type: "toggleGrid", tabId: tab.id });
    toast(resp?.enabled ? "CSS Grid Outliner ON" : "CSS Grid Outliner OFF");
    await refreshHeader();
  });

  document.getElementById("btn-font-site").addEventListener("click", async () => {
    const tab = await getActiveTab();
    const res = await runOnTab(tab, () => {
      const id = "__chino_font_override__";
      const existing = document.getElementById(id);
      if (existing) {
        existing.remove();
        return false;
      }
      const st = document.createElement("style");
      st.id = id;
      st.textContent = "body, p, li, article, h1, h2, h3 { font-family: 'Nunito', system-ui, sans-serif !important; line-height: 1.65 !important; } code, pre { font-family: 'JetBrainsMono Nerd Font', monospace !important; }";
      (document.head || document.documentElement).appendChild(st);
      return true;
    });
    if (res !== null) toast(res ? "Font Nunito diterapkan" : "Font asli dikembalikan");
  });

  document.getElementById("btn-reader").addEventListener("click", async () => {
    const tab = await getActiveTab();
    const ok = await runOnTab(tab, () => {
      const id = "__chino_reader_overlay__";
      const cur = document.getElementById(id);
      if (cur) { cur.remove(); return false; }
      const src = document.querySelector("article") || document.querySelector("main") || document.body;
      const blocks = [...src.querySelectorAll("h1,h2,h3,p,pre,blockquote")].filter((el) => el.innerText.trim().length > 20);
      const wrap = document.createElement("div");
      wrap.id = id;
      Object.assign(wrap.style, {
        position: "fixed", inset: "0", zIndex: "2147483646", overflowY: "auto",
        background: "#1e1e2e", color: "#cdd6f4", padding: "40px 20px",
        fontFamily: "'Nunito', system-ui, sans-serif"
      });
      const inner = document.createElement("div");
      Object.assign(inner.style, { maxWidth: "740px", margin: "0 auto", lineHeight: "1.8", fontSize: "17px" });
      const top = document.createElement("div");
      Object.assign(top.style, { display: "flex", justifyContent: "space-between", marginBottom: "24px", borderBottom: "1px solid #45475a", paddingBottom: "12px" });
      const title = document.createElement("strong");
      title.textContent = document.title;
      title.style.color = "#74c7ec";
      const close = document.createElement("button");
      close.textContent = "Tutup Reader ×";
      Object.assign(close.style, { background: "#313244", color: "#f38ba8", border: "1px solid #f38ba8", borderRadius: "8px", padding: "6px 12px", cursor: "pointer" });
      close.onclick = () => wrap.remove();
      top.append(title, close);
      inner.appendChild(top);
      (blocks.length ? blocks : [src]).forEach((node) => {
        const clone = document.createElement(node.tagName === "PRE" ? "pre" : (node.tagName.startsWith("H") ? node.tagName.toLowerCase() : "p"));
        clone.textContent = node.innerText.trim();
        clone.style.marginBottom = "16px";
        if (clone.tagName === "PRE") {
          Object.assign(clone.style, { background: "#11111b", padding: "12px", borderRadius: "10px", overflowX: "auto", fontFamily: "monospace", fontSize: "14px" });
        }
        inner.appendChild(clone);
      });
      wrap.appendChild(inner);
      document.body.appendChild(wrap);
      return true;
    });
    if (ok !== null) toast(ok ? "Mode Baca dibuka" : "Mode Baca ditutup");
  });

  document.getElementById("btn-clean-copy").addEventListener("click", async () => {
    const tab = await getActiveTab();
    if (!tab?.url) return;
    const c = cleanUrl(tab.url);
    await navigator.clipboard.writeText(c);
    toast("URL bersih disalin!");
  });

  document.getElementById("btn-md-copy").addEventListener("click", async () => {
    const tab = await getActiveTab();
    if (!tab?.url) return;
    const label = (tab.title || domainOf(tab.url) || "Link").replace(/[[\]]/g, "");
    await navigator.clipboard.writeText(`[${label}](${cleanUrl(tab.url)})`);
    toast("Markdown link disalin!");
  });

  document.getElementById("btn-eyedropper").addEventListener("click", async () => {
    if (!("EyeDropper" in window)) return toast("EyeDropper tidak didukung di sesi ini");
    try {
      const res = await new window.EyeDropper().open();
      await navigator.clipboard.writeText(res.sRGBHex);
      const sw = document.getElementById("color-swatch");
      sw.style.background = res.sRGBHex;
      sw.classList.remove("hidden");
      toast(`Warna ${res.sRGBHex} disalin!`);
    } catch {}
  });

  document.getElementById("btn-pip").addEventListener("click", async () => {
    const tab = await getActiveTab();
    const res = await runOnTab(tab, async () => {
      if (document.pictureInPictureElement) {
        await document.exitPictureInPicture();
        return "off";
      }
      const vids = [...document.querySelectorAll("video")].filter((v) => v.readyState > 0);
      if (!vids.length) return "none";
      const target = vids.find((v) => !v.paused) || vids[0];
      await target.requestPictureInPicture();
      return "on";
    });
    if (res === "on") toast("Picture-in-Picture aktif");
    else if (res === "off") toast("Picture-in-Picture ditutup");
    else if (res === "none") toast("Tidak ada video aktif di tab ini");
  });

  document.getElementById("btn-mute-tab").addEventListener("click", async () => {
    const tab = await getActiveTab();
    if (!tab) return;
    const nextMuted = !tab.mutedInfo?.muted;
    await chrome.tabs.update(tab.id, { muted: nextMuted });
    toast(nextMuted ? "Tab dibisukan" : "Suara tab dinyalakan");
    await refreshHeader();
  });

  document.querySelectorAll(".speed-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const speed = parseFloat(btn.dataset.speed);
      const tab = await getActiveTab();
      const count = await runOnTab(tab, (r) => {
        const vids = [...document.querySelectorAll("video")];
        vids.forEach((v) => { v.playbackRate = r; });
        return vids.length;
      }, [speed]);
      if (count !== null) toast(count ? `Kecepatan video -> ${speed}×` : "Tidak ada elemen video");
    });
  });
}

/* --- Tabs & Workspaces --- */
async function renderOpenTabs() {
  const query = document.getElementById("tab-filter").value.trim().toLowerCase();
  const tabs = await chrome.tabs.query({});
  const list = document.getElementById("open-tabs-list");
  list.textContent = "";
  tabs
    .filter((t) => !query || `${t.title || ""} ${t.url || ""}`.toLowerCase().includes(query))
    .slice(0, 60)
    .forEach((t) => {
      const li = document.createElement("li");
      li.className = "list-row" + (t.active ? " active-tab" : "");

      const main = document.createElement("div");
      main.className = "list-main";
      const st = document.createElement("strong");
      st.textContent = (t.pinned ? "📌 " : "") + (t.audible ? "🔊 " : "") + (t.title || "Tanpa judul");
      const sm = document.createElement("small");
      sm.textContent = (domainOf(t.url) || t.url || "") + (t.discarded ? " · tidur" : "");
      main.append(st, sm);
      main.addEventListener("click", async () => {
        await chrome.tabs.update(t.id, { active: true });
        await chrome.windows.update(t.windowId, { focused: true });
      });

      const acts = document.createElement("div");
      acts.className = "row-actions";
      const del = document.createElement("button");
      del.type = "button";
      del.className = "mini-danger";
      del.textContent = "×";
      del.addEventListener("click", async () => {
        await chrome.tabs.remove(t.id);
        renderOpenTabs();
      });
      acts.appendChild(del);
      li.append(main, acts);
      list.appendChild(li);
    });
}

async function renderWorkspaces() {
  const { workspaces = [] } = await chrome.storage.local.get("workspaces");
  const ul = document.getElementById("ws-list");
  ul.textContent = "";
  workspaces.forEach((ws, idx) => {
    const li = document.createElement("li");
    li.className = "list-row";
    const main = document.createElement("div");
    main.className = "list-main";
    const st = document.createElement("strong");
    st.textContent = ws.name;
    const sm = document.createElement("small");
    sm.textContent = `${ws.urls.length} tab · ${new Date(ws.at).toLocaleDateString("id-ID")}`;
    main.append(st, sm);

    const acts = document.createElement("div");
    acts.className = "row-actions";
    const openBtn = document.createElement("button");
    openBtn.type = "button";
    openBtn.className = "mini-btn";
    openBtn.textContent = "Buka";
    openBtn.addEventListener("click", async () => {
      const created = await Promise.all(ws.urls.map((u) => chrome.tabs.create({ url: u, active: false })));
      if (created.length > 1) {
        const gid = await chrome.tabs.group({ tabIds: created.map((c) => c.id) });
        await chrome.tabGroups.update(gid, { title: ws.name, color: "blue" });
      }
      toast(`Workspace "${ws.name}" dibuka (${ws.urls.length} tab)`);
    });
    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "mini-danger";
    delBtn.textContent = "×";
    delBtn.addEventListener("click", async () => {
      const next = workspaces.filter((_, i) => i !== idx);
      await chrome.storage.local.set({ workspaces: next });
      renderWorkspaces();
    });
    acts.append(openBtn, delBtn);
    li.append(main, acts);
    ul.appendChild(li);
  });
}

function initTabsManager() {
  document.getElementById("tab-filter").addEventListener("input", renderOpenTabs);

  document.getElementById("btn-group-tabs").addEventListener("click", async () => {
    const win = await chrome.windows.getCurrent();
    const res = await chrome.runtime.sendMessage({ type: "autoGroup", windowId: win.id });
    toast(`Mengelompokkan ${res?.count || 0} tab berdasarkan domain`);
    renderOpenTabs();
  });

  document.getElementById("btn-dedup-tabs").addEventListener("click", async () => {
    const tabs = await chrome.tabs.query({ currentWindow: true });
    const seen = new Set();
    const dupes = [];
    for (const t of tabs) {
      const key = cleanUrl(t.url || "");
      if (seen.has(key) && !t.pinned) dupes.push(t.id);
      else seen.add(key);
    }
    if (dupes.length) await chrome.tabs.remove(dupes);
    toast(dupes.length ? `Menutup ${dupes.length} tab duplikat` : "Tidak ada tab duplikat");
    renderOpenTabs();
  });

  document.getElementById("btn-discard-tabs").addEventListener("click", async () => {
    const tabs = await chrome.tabs.query({ currentWindow: true });
    let count = 0;
    for (const t of tabs) {
      const host = domainOf(t.url);
      if (t.active || t.pinned || t.audible || t.discarded || host === "127.0.0.1" || host === "localhost" || host.endsWith(".localhost")) {
        continue;
      }
      try {
        await chrome.tabs.discard(t.id);
        count++;
      } catch {}
    }
    toast(count ? `${count} tab menganggur diistirahatkan` : "Tidak ada tab yang perlu di-discard");
    renderOpenTabs();
  });

  document.getElementById("ws-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const inp = document.getElementById("ws-name");
    const tabs = await chrome.tabs.query({ currentWindow: true });
    const urls = tabs.map((t) => t.url).filter((u) => isWebUrl(u));
    if (!urls.length) return toast("Tidak ada tab web untuk disimpan");
    const name = inp.value.trim() || `Workspace ${new Date().toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" })}`;
    const { workspaces = [] } = await chrome.storage.local.get("workspaces");
    workspaces.unshift({ name, urls, at: Date.now() });
    await chrome.storage.local.set({ workspaces: workspaces.slice(0, 20) });
    inp.value = "";
    renderWorkspaces();
    toast(`Workspace "${name}" disimpan`);
  });

  renderOpenTabs();
  renderWorkspaces();
}

/* --- Notes & Web Clippings --- */
async function renderClippings() {
  const { webClips = [] } = await chrome.storage.local.get("webClips");
  const ul = document.getElementById("clip-list");
  ul.textContent = "";
  webClips.forEach((c, idx) => {
    const li = document.createElement("li");
    li.className = "list-row";
    const main = document.createElement("div");
    main.className = "list-main";
    const st = document.createElement("strong");
    st.textContent = c.text;
    const sm = document.createElement("small");
    sm.textContent = `${c.title || domainOf(c.url)} · ${c.url}`;
    main.append(st, sm);
    main.addEventListener("click", () => chrome.tabs.create({ url: c.url }));

    const acts = document.createElement("div");
    acts.className = "row-actions";
    const cp = document.createElement("button");
    cp.type = "button";
    cp.className = "mini-btn";
    cp.textContent = "Copy";
    cp.addEventListener("click", async () => {
      await navigator.clipboard.writeText(`> ${c.text}\n— ${c.url}`);
      toast("Klip disalin!");
    });
    const del = document.createElement("button");
    del.type = "button";
    del.className = "mini-danger";
    del.textContent = "×";
    del.addEventListener("click", async () => {
      const next = webClips.filter((_, i) => i !== idx);
      await chrome.storage.local.set({ webClips: next });
      renderClippings();
    });
    acts.append(cp, del);
    li.append(main, acts);
    ul.appendChild(li);
  });
}

function initNotes() {
  const note = document.getElementById("sp-note");
  const status = document.getElementById("sp-note-status");
  chrome.storage.local.get("spNote", ({ spNote = "" }) => { note.value = spNote; });
  note.addEventListener("input", () => {
    chrome.storage.local.set({ spNote: note.value });
    status.textContent = "Tersimpan ✓";
  });
  document.getElementById("btn-clear-clips").addEventListener("click", async () => {
    await chrome.storage.local.set({ webClips: [] });
    renderClippings();
  });
  renderClippings();
}

/* --- Dev Inspect & Stack --- */
async function scanActivePage() {
  const tab = await getActiveTab();
  const box = document.getElementById("inspect-box");
  const info = await runOnTab(tab, () => {
    const lsKeys = Object.keys(localStorage || {});
    const ssKeys = Object.keys(sessionStorage || {});
    const canonical = document.querySelector('link[rel="canonical"]')?.href || "-";
    const desc = document.querySelector('meta[name="description"]')?.content || "-";
    return {
      title: document.title,
      url: location.href,
      domNodes: document.getElementsByTagName("*").length,
      images: document.images.length,
      links: document.links.length,
      lsCount: lsKeys.length,
      lsSample: lsKeys.slice(0, 6).join(", ") || "-",
      ssCount: ssKeys.length,
      canonical,
      desc: desc.slice(0, 120)
    };
  });
  if (!info) {
    box.textContent = "Tidak tersedia untuk halaman internal Chromium.";
    return;
  }
  box.textContent = [
    `URL     : ${info.url}`,
    `DOM     : ${info.domNodes} node | ${info.images} gambar | ${info.links} tautan`,
    `LocalSt : ${info.lsCount} kunci (${info.lsSample})`,
    `Session : ${info.ssCount} kunci`,
    `Canon   : ${info.canonical}`,
    `Meta    : ${info.desc}`
  ].join("\n");
}

async function renderDevStack() {
  const list = document.getElementById("dev-ports-list");
  list.textContent = "";
  await Promise.all(DEV_STACK.map(async (s) => {
    const a = document.createElement("a");
    a.className = "stack-link";
    a.href = s.url;
    a.target = "_blank";
    const name = document.createElement("span");
    name.textContent = `${s.name} · ${s.url.replace(/^https?:\/\//, "")}`;
    const dot = document.createElement("span");
    dot.textContent = "● ...";
    a.append(name, dot);
    list.appendChild(a);
    const ctrl = new AbortController();
    const tid = setTimeout(() => ctrl.abort(), 900);
    try {
      await fetch(s.ping, { mode: "no-cors", cache: "no-store", signal: ctrl.signal });
      dot.className = "dot-ok";
      dot.textContent = "● UP";
    } catch {
      dot.className = "dot-off";
      dot.textContent = "○ OFF";
    } finally {
      clearTimeout(tid);
    }
  }));
}

function initDevInspect() {
  document.getElementById("btn-refresh-inspect").addEventListener("click", scanActivePage);
  document.getElementById("btn-clear-ls").addEventListener("click", async () => {
    const tab = await getActiveTab();
    await runOnTab(tab, () => localStorage.clear());
    toast("localStorage situs ini dibersihkan");
    scanActivePage();
  });
  document.getElementById("btn-clear-ss").addEventListener("click", async () => {
    const tab = await getActiveTab();
    await runOnTab(tab, () => sessionStorage.clear());
    toast("sessionStorage situs ini dibersihkan");
    scanActivePage();
  });
  renderDevStack();
}

chrome.tabs.onActivated.addListener(() => { refreshHeader(); });
chrome.tabs.onUpdated.addListener((_id, info) => { if (info.status === "complete") refreshHeader(); });

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initNavTabs();
  initPageStudio();
  initTabsManager();
  initNotes();
  initDevInspect();
  refreshHeader();
});
