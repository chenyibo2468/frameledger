/**
 * 全站 Ctrl+K / ⌘K 制片人极速命令面板：毫秒检索剧目、厂牌、通告、红果 300+ 片库，未命中一键直连红果全网检索。
 */
(function () {
  const dialog = document.getElementById("cmdkDialog");
  const openBtn = document.getElementById("cmdkOpenBtn");
  if (!dialog) return;

  const input = document.getElementById("cmdkInput");
  const listEl = document.getElementById("cmdkResults");
  let timer = null;
  let activeIndex = 0;
  let flatLinks = [];

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function highlightActive() {
    flatLinks.forEach((el, idx) => {
      el.classList.toggle("is-active", idx === activeIndex);
      if (idx === activeIndex) el.scrollIntoView({ block: "nearest" });
    });
  }

  function renderResults(data) {
    const q = (data.query || "").trim();
    const sections = [];

    if (data.dramas && data.dramas.length) {
      sections.push({
        title: q ? `在库微短剧（${data.dramas.length}）` : "热门在库短剧",
        items: data.dramas.map((d) => ({
          url: d.url,
          title: d.title,
          meta: `${d.code} · ${d.meta}`,
          thumb: d.cover_url || "",
          tag: "档案",
        })),
      });
    }
    if (data.hongguo_hits && data.hongguo_hits.length) {
      sections.push({
        title: "红果公开片库联想（点选即出全套流水）",
        items: data.hongguo_hits.map((h) => ({
          url: h.url,
          title: h.title,
          meta: h.meta,
          tag: "红果",
          accent: true,
        })),
      });
    }
    if (data.studios && data.studios.length) {
      sections.push({
        title: "承制厂牌",
        items: data.studios.map((s) => ({ url: s.url, title: s.name, meta: s.meta, tag: "厂牌" })),
      });
    }
    if (data.schedules && data.schedules.length) {
      sections.push({
        title: "片场通告",
        items: data.schedules.map((sc) => ({ url: sc.url, title: sc.title, meta: sc.meta, tag: "通告" })),
      });
    }
    if (data.shortcuts && data.shortcuts.length) {
      sections.push({
        title: "快捷工作台",
        items: data.shortcuts.map((s) => ({ url: s.url, title: s.label, meta: s.hint, tag: s.tag })),
      });
    }
    if (q) {
      sections.push({
        title: "红果全网直通（搜索库里未收录的新剧）",
        items: [
          {
            url: `/discover?q=${encodeURIComponent(q)}`,
            title: `去红果全网检索《${q}》并自动推演全周期流水`,
            meta: "支持联网拉取真实官方海报、主创信息、6 笔成本与 4 期回款",
            tag: "直搜 ↵",
            accent: true,
          },
        ],
      });
    }

    listEl.innerHTML = sections
      .map(
        (sec) => `
      <div class="cmdk-group">
        <div class="cmdk-group-title">${esc(sec.title)}</div>
        ${sec.items
          .map(
            (it) => `
          <a class="cmdk-item ${it.accent ? "is-accent" : ""}" href="${esc(it.url)}">
            ${it.thumb ? `<img class="cmdk-thumb" src="${esc(it.thumb)}" alt="" />` : ""}
            <div class="cmdk-item-copy">
              <div class="cmdk-item-title">${esc(it.title)}</div>
              <div class="cmdk-item-meta">${esc(it.meta)}</div>
            </div>
            <span class="cmdk-item-tag mono">${esc(it.tag)}</span>
          </a>`
          )
          .join("")}
      </div>`
      )
      .join("");

    flatLinks = Array.from(listEl.querySelectorAll(".cmdk-item"));
    activeIndex = 0;
    highlightActive();
  }

  async function queryServer(kw) {
    try {
      const resp = await fetch(`/api/quick-search?q=${encodeURIComponent(kw)}`);
      const json = await resp.json();
      if (json.ok && json.data) renderResults(json.data);
    } catch (_e) {}
  }

  function openPalette() {
    if (!dialog.open) {
      dialog.showModal();
      input.value = "";
      input.focus();
      queryServer("");
    }
  }

  if (openBtn) openBtn.addEventListener("click", openPalette);
  dialog.querySelectorAll("[data-close-cmdk]").forEach((b) => b.addEventListener("click", () => dialog.close()));
  dialog.addEventListener("click", (e) => {
    if (e.target === dialog) dialog.close();
  });

  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => queryServer(input.value.trim()), 110);
  });

  input.addEventListener("keydown", (e) => {
    if (!flatLinks.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      activeIndex = (activeIndex + 1) % flatLinks.length;
      highlightActive();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      activeIndex = (activeIndex - 1 + flatLinks.length) % flatLinks.length;
      highlightActive();
    } else if (e.key === "Enter") {
      e.preventDefault();
      const target = flatLinks[activeIndex];
      if (target) window.location.href = target.getAttribute("href");
    }
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (dialog.open) dialog.close();
      else openPalette();
    }
  });
})();
