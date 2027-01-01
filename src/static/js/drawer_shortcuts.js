/**
 * 全站高频效率层（Linear + Stripe 标杆微体验）：
 * 1. 右侧上下文速览抽屉（Context Drawer，点击任意 data-quick-peek 按钮或按 Space 零跳页预览）
 * 2. 浮动竞品对比托盘（Comparison Dock，边逛片单边点 +对比，凑齐 2~3 部一键飞入 /compare）
 * 3. Linear 级全键盘导航（g+h/d/f/a/s/c 跳转，j/k 表格行巡检，Enter 进档案，? 唤出快捷键面板）
 * 4. 轻量全局 Toast 提示（供看板、角色切换与对比托盘共用）
 */
(function () {
  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  function showToast(message, tone = "info") {
    let stack = document.getElementById("flToastStack");
    if (!stack) {
      stack = document.createElement("div");
      stack.id = "flToastStack";
      stack.className = "fl-toast-stack";
      stack.setAttribute("aria-live", "polite");
      document.body.appendChild(stack);
    }
    const item = document.createElement("div");
    item.className = `fl-toast is-${tone}`;
    item.textContent = message;
    stack.appendChild(item);
    setTimeout(() => {
      item.classList.add("is-leaving");
      setTimeout(() => item.remove(), 220);
    }, 3200);
  }
  window.FrameLedgerToast = showToast;

  // ---------------- 1. 右侧滑出上下文速览抽屉 ----------------
  function ensureDrawer() {
    let el = document.getElementById("quickPeekDrawer");
    if (el) return el;
    el = document.createElement("aside");
    el.id = "quickPeekDrawer";
    el.className = "context-drawer";
    el.setAttribute("aria-label", "剧目上下文速览抽屉");
    el.hidden = true;
    el.innerHTML = `
      <div class="context-drawer-backdrop" data-close-drawer></div>
      <div class="context-drawer-panel" role="dialog" aria-modal="false">
        <div class="context-drawer-head">
          <span class="mono text-muted" style="font-size:11.5px;">QUICK PEEK · 零离页上下文速览</span>
          <button type="button" class="btn btn-ghost btn-sm" data-close-drawer aria-label="关闭速览">Esc</button>
        </div>
        <div class="context-drawer-body" id="quickPeekBody"></div>
      </div>
    `;
    document.body.appendChild(el);
    el.querySelectorAll("[data-close-drawer]").forEach((btn) =>
      btn.addEventListener("click", () => closeDrawer())
    );
    return el;
  }

  function closeDrawer() {
    const el = document.getElementById("quickPeekDrawer");
    if (el) el.hidden = true;
  }

  async function openQuickPeek(dramaId) {
    const drawer = ensureDrawer();
    const body = document.getElementById("quickPeekBody");
    drawer.hidden = false;
    body.innerHTML = `<div class="panel-meta" style="padding:24px 0;">正在拉取剧目实时档案与 EFC 预测…</div>`;
    try {
      const resp = await fetch(`/api/dramas/${dramaId}/quick-peek`);
      const json = await resp.json();
      if (!json.ok || !json.data) throw new Error(json.error || "加载失败");
      const { drama, efc, audit, recent_budgets, recent_revenues, next_schedules, links } = json.data;
      const posterHtml = drama.cover_url
        ? `<img src="${esc(drama.cover_url)}" alt="${esc(drama.title)}" class="drawer-poster-img" />`
        : `<div class="drawer-poster-fallback mono">${esc(drama.drama_code)}</div>`;

      const blockersHtml = audit.submission_blockers.length
        ? `<div class="drawer-alert">提审阻断：${esc(audit.submission_blockers.join("；"))}</div>`
        : `<div class="drawer-ok">12 月 1 日提审新规已就绪 · ${esc(audit.current_tier)}</div>`;

      const budgetsHtml = recent_budgets.length
        ? recent_budgets
            .map(
              (b) =>
                `<li><span>${esc(b.category)} <small class="text-muted">${esc(b.spent_date)}</small></span><strong class="mono">${b.actual_amount.toFixed(2)}万</strong></li>`
            )
            .join("")
        : `<li class="text-muted">暂无成本凭证</li>`;

      const revHtml = recent_revenues.length
        ? recent_revenues
            .map(
              (r) =>
                `<li><span>${esc(r.settlement_month)} · ${esc(r.channel_type)}</span><strong class="mono text-positive">${r.amount.toFixed(2)}万</strong></li>`
            )
            .join("")
        : `<li class="text-muted">暂无分账回款流水</li>`;

      const schHtml = next_schedules.length
        ? next_schedules
            .map(
              (s) =>
                `<li><span>D${String(s.shoot_day).padStart(2, "0")} · ${esc(s.shoot_date)} · ${esc(s.location)}</span><a class="text-accent" href="${esc(s.call_sheet_url)}">通告单</a></li>`
            )
            .join("")
        : `<li class="text-muted">暂无排期记录</li>`;

      body.innerHTML = `
        <div class="drawer-hero">
          <div class="drawer-poster">${posterHtml}</div>
          <div>
            <div class="mono text-muted" style="font-size:11.5px;">${esc(drama.drama_code)} · ${esc(drama.stage)}</div>
            <h2 class="drawer-title">${esc(drama.title)}</h2>
            <div class="text-muted" style="font-size:12.5px;">${esc(drama.genre)} · ${esc(drama.channel)} · ${drama.episodes}集 · ${esc(drama.studio_name)}</div>
            <div class="drawer-actions">
              <a class="btn btn-primary btn-sm" href="${esc(links.detail)}">进入完整档案</a>
              <a class="btn btn-secondary btn-sm" href="${esc(links.compare)}">竞品对比</a>
            </div>
          </div>
        </div>
        ${blockersHtml}
        <div class="drawer-kpis mono">
          <div><span>预算 / 实支</span><strong>${Number(drama.budget_planned).toFixed(1)} / ${Number(drama.actual_cost).toFixed(1)}万</strong></div>
          <div><span>预测完工 EFC</span><strong class="${efc.will_escalate_future ? "text-accent" : ""}">${Number(efc.efc).toFixed(1)}万 (${esc(efc.risk_level)})</strong></div>
          <div><span>累计分账</span><strong class="text-positive">${Number(drama.revenue_actual).toFixed(1)}万</strong></div>
          <div><span>分账收入倍数 / ROI / 热度</span><strong>${drama.revenue_multiple.toFixed(2)}x · ${drama.true_roi_pct == null ? "—" : drama.true_roi_pct.toFixed(1) + "%"} · ${drama.hongguo_heat || 0}W</strong></div>
        </div>
        <div class="drawer-sec-title">近期制作成本凭证</div>
        <ul class="drawer-list">${budgetsHtml}</ul>
        <div class="drawer-sec-title">近期分账回款流水</div>
        <ul class="drawer-list">${revHtml}</ul>
        <div class="drawer-sec-title">关联片场通告</div>
        <ul class="drawer-list">${schHtml}</ul>
      `;
    } catch (err) {
      body.innerHTML = `<div class="text-accent" style="padding:18px 0;">${esc(err.message || "速览加载失败")}</div>`;
    }
  }
  window.FrameLedgerQuickPeek = openQuickPeek;

  // ---------------- 2. 浮动竞品对比托盘（Comparison Dock） ----------------
  const DOCK_KEY = "frameledger-compare-dock";
  function loadDock() {
    try {
      const raw = JSON.parse(sessionStorage.getItem(DOCK_KEY) || "[]");
      return Array.isArray(raw) ? raw.slice(0, 3) : [];
    } catch (_e) {
      return [];
    }
  }
  function saveDock(items) {
    try {
      sessionStorage.setItem(DOCK_KEY, JSON.stringify(items.slice(0, 3)));
    } catch (_e) {}
  }

  function renderDock() {
    const items = loadDock();
    let dock = document.getElementById("compareDock");
    if (!items.length) {
      if (dock) dock.remove();
      syncCompareButtons(items);
      return;
    }
    if (!dock) {
      dock = document.createElement("div");
      dock.id = "compareDock";
      dock.className = "compare-dock";
      dock.setAttribute("aria-label", "多剧对比浮动托盘");
      document.body.appendChild(dock);
    }
    const ids = items.map((x) => x.id).join(",");
    dock.innerHTML = `
      <span class="compare-dock-label mono">对比托盘 (${items.length}/3)</span>
      <div class="compare-dock-chips">
        ${items
          .map(
            (x) =>
              `<span class="compare-dock-chip">${esc(x.title)} <button type="button" data-dock-remove="${x.id}" aria-label="移除 ${esc(x.title)}">×</button></span>`
          )
          .join("")}
      </div>
      <div class="compare-dock-actions">
        <button type="button" class="btn btn-ghost btn-sm" id="dockClearBtn">清空</button>
        <a class="btn btn-primary btn-sm ${items.length < 2 ? "is-disabled" : ""}" href="${items.length >= 2 ? "/compare?ids=" + ids : "#"}">立即横向对比 →</a>
      </div>
    `;
    dock.querySelectorAll("[data-dock-remove]").forEach((btn) =>
      btn.addEventListener("click", () => {
        saveDock(loadDock().filter((x) => String(x.id) !== btn.dataset.dockRemove));
        renderDock();
      })
    );
    const clr = dock.querySelector("#dockClearBtn");
    if (clr) {
      clr.addEventListener("click", () => {
        saveDock([]);
        renderDock();
      });
    }
    const go = dock.querySelector("a.is-disabled");
    if (go) {
      go.addEventListener("click", (e) => {
        e.preventDefault();
        showToast("请至少再选择 1 部剧目（2–3 部即可对比）", "info");
      });
    }
    syncCompareButtons(items);
  }

  function syncCompareButtons(items) {
    const idSet = new Set(items.map((x) => String(x.id)));
    document.querySelectorAll("[data-compare-add]").forEach((btn) => {
      const has = idSet.has(String(btn.dataset.dramaId));
      btn.classList.toggle("is-selected", has);
      btn.textContent = has ? "✓ 已加对比" : (btn.classList.contains("card-pill-btn") ? "+ 加入对比" : "+对比");
    });
  }

  // ---------------- 3. Linear 级全键盘导航 + ? 快捷键面板 ----------------
  let chordPrefix = "";
  let chordTimer = null;
  let activeRowIdx = -1;

  function ensureShortcutModal() {
    let dlg = document.getElementById("shortcutHelpDialog");
    if (dlg) return dlg;
    dlg = document.createElement("dialog");
    dlg.id = "shortcutHelpDialog";
    dlg.className = "modal-dialog shortcut-dialog";
    dlg.innerHTML = `
      <div class="panel-header" style="margin-bottom:12px;">
        <h2 class="panel-title" style="font-size:17px;">Linear 级制片键盘快捷键</h2>
        <button type="button" class="btn btn-ghost btn-sm" data-close-sc>Esc</button>
      </div>
      <div class="shortcut-grid mono">
        <div><kbd>Ctrl</kbd>+<kbd>K</kbd><span>全站极速命令面板</span></div>
        <div><kbd>g</kbd> <kbd>h</kbd><span>前往片场总览首页</span></div>
        <div><kbd>g</kbd> <kbd>d</kbd><span>前往红果短剧片单库</span></div>
        <div><kbd>g</kbd> <kbd>b</kbd><span>直达制片流水线看板</span></div>
        <div><kbd>g</kbd> <kbd>f</kbd><span>前往红果全网搜剧精算</span></div>
        <div><kbd>g</kbd> <kbd>a</kbd><span>前往七图与桑基数据洞察</span></div>
        <div><kbd>g</kbd> <kbd>s</kbd><span>前往片场排期甘特调度</span></div>
        <div><kbd>g</kbd> <kbd>c</kbd><span>前往多剧竞品对比台</span></div>
        <div><kbd>j</kbd> / <kbd>k</kbd><span>台账表上下高亮巡检</span></div>
        <div><kbd>Space</kbd> / <kbd>Enter</kbd><span>当前行右侧速览 / 进入档案</span></div>
        <div><kbd>?</kbd><span>打开 / 关闭本快捷键面板</span></div>
      </div>
    `;
    document.body.appendChild(dlg);
    dlg.querySelector("[data-close-sc]").addEventListener("click", () => dlg.close());
    dlg.addEventListener("click", (e) => {
      if (e.target === dlg) dlg.close();
    });
    return dlg;
  }

  function initGlobalShortcuts() {
    document.addEventListener("click", (e) => {
      const peekBtn = e.target.closest("[data-quick-peek]");
      if (peekBtn) {
        e.preventDefault();
        e.stopPropagation();
        openQuickPeek(peekBtn.dataset.quickPeek);
        return;
      }
      const cmpBtn = e.target.closest("[data-compare-add]");
      if (cmpBtn) {
        e.preventDefault();
        e.stopPropagation();
        const id = Number(cmpBtn.dataset.dramaId);
        const title = cmpBtn.dataset.dramaTitle || `#${id}`;
        const items = loadDock();
        const exists = items.find((x) => x.id === id);
        if (exists) {
          saveDock(items.filter((x) => x.id !== id));
          showToast(`已从对比托盘移除《${title}》`, "info");
        } else if (items.length >= 3) {
          showToast("对比托盘最多支持 3 部剧目，请先移除 1 部", "error");
        } else {
          items.push({ id, title });
          saveDock(items);
          showToast(`已将《${title}》加入对比托盘（${items.length}/3）`, "success");
        }
        renderDock();
      }
    });

    const routeChords = {
      h: "/",
      d: "/dramas",
      b: "/dramas?view=board",
      f: "/discover",
      a: "/analytics",
      s: "/schedules",
      c: "/compare",
    };

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeDrawer();
        return;
      }
      const tag = (e.target && e.target.tagName) || "";
      if (["INPUT", "TEXTAREA", "SELECT"].includes(tag) || (e.target && e.target.isContentEditable)) {
        return;
      }
      if (e.metaKey || e.ctrlKey || e.altKey) return;

      if (e.key === "?") {
        e.preventDefault();
        const dlg = ensureShortcutModal();
        if (dlg.open) dlg.close();
        else dlg.showModal();
        return;
      }

      if (chordPrefix === "g") {
        const dest = routeChords[e.key.toLowerCase()];
        chordPrefix = "";
        clearTimeout(chordTimer);
        if (dest) {
          e.preventDefault();
          location.assign(dest);
        }
        return;
      }

      if (e.key === "g") {
        chordPrefix = "g";
        clearTimeout(chordTimer);
        chordTimer = setTimeout(() => (chordPrefix = ""), 900);
        return;
      }

      const rows = Array.from(document.querySelectorAll("[data-kb-row]"));
      if (!rows.length) return;
      if (e.key === "j" || e.key === "k") {
        e.preventDefault();
        activeRowIdx =
          e.key === "j"
            ? Math.min(rows.length - 1, activeRowIdx + 1)
            : Math.max(0, activeRowIdx - 1);
        rows.forEach((r, idx) => r.classList.toggle("is-kb-active", idx === activeRowIdx));
        rows[activeRowIdx].scrollIntoView({ block: "nearest", behavior: "smooth" });
      } else if (e.key === " " && activeRowIdx >= 0 && rows[activeRowIdx]) {
        const pid = rows[activeRowIdx].dataset.kbPeek;
        if (pid) {
          e.preventDefault();
          openQuickPeek(pid);
        }
      } else if (e.key === "Enter" && activeRowIdx >= 0 && rows[activeRowIdx]) {
        const href = rows[activeRowIdx].dataset.kbHref;
        if (href) location.assign(href);
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    renderDock();
    initGlobalShortcuts();
  });
})();
