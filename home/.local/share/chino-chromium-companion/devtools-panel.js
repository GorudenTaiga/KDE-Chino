function evalPage(expr) {
  return new Promise((resolve) => {
    chrome.devtools.inspectedWindow.eval(expr, (result, exceptionInfo) => {
      resolve({ result, error: exceptionInfo });
    });
  });
}

async function runAudit() {
  const { result } = await evalPage(`(() => {
    const nav = performance.getEntriesByType("navigation")[0];
    const imgsNoAlt = [...document.images].filter(i => !i.hasAttribute("alt") || i.alt.trim() === "").length;
    const h1Count = document.querySelectorAll("h1").length;
    const unsafeBlank = [...document.querySelectorAll('a[target="_blank"]')].filter(a => !(a.rel || "").includes("noopener")).length;
    const ls = {};
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      ls[k] = String(localStorage.getItem(k) || "").slice(0, 120);
    }
    return {
      url: location.href,
      nodes: document.getElementsByTagName("*").length,
      ttfbMs: nav ? Math.round(nav.responseStart - nav.requestStart) : null,
      domReadyMs: nav ? Math.round(nav.domContentLoadedEventEnd) : null,
      loadMs: nav ? Math.round(nav.loadEventEnd) : null,
      images: document.images.length,
      imgsNoAlt,
      h1Count,
      unsafeBlank,
      forms: document.forms.length,
      lsCount: localStorage.length,
      ssCount: sessionStorage.length,
      ls
    };
  })()`);

  if (!result) return;
  document.getElementById("audit-out").textContent = [
    `URL        : ${result.url}`,
    `DOM Nodes  : ${result.nodes}`,
    `Timing     : TTFB ${result.ttfbMs ?? "-"} ms | DOM ${result.domReadyMs ?? "-"} ms | Load ${result.loadMs ?? "-"} ms`,
    `Heading h1 : ${result.h1Count}`,
    `Gambar     : ${result.images} (tanpa alt: ${result.imgsNoAlt})`,
    `Form       : ${result.forms} | target="_blank" tanpa noopener: ${result.unsafeBlank}`
  ].join("\n");

  document.getElementById("storage-out").textContent =
    `localStorage (${result.lsCount}) | sessionStorage (${result.ssCount})\n` +
    JSON.stringify(result.ls, null, 2);
}

document.getElementById("btn-audit").addEventListener("click", runAudit);

document.getElementById("btn-grid").addEventListener("click", async () => {
  await evalPage(`(() => {
    const id = "__chino_devtools_grid__";
    const el = document.getElementById(id);
    if (el) { el.remove(); return; }
    const st = document.createElement("style");
    st.id = id;
    st.textContent = "* { outline: 1px solid rgba(116,199,236,0.45) !important; }";
    (document.head || document.documentElement).appendChild(st);
  })()`);
});

document.getElementById("btn-copy-storage").addEventListener("click", async () => {
  const { result } = await evalPage(`(() => JSON.stringify(localStorage, null, 2))()`);
  if (typeof result === "string") {
    try { await navigator.clipboard.writeText(result); } catch {}
  }
});

runAudit();
