/**
 * FrameLedger v3.0.0（Stage 4）开源在线站点主渲染与路由引擎
 * Hash Router + 10 大业务视图（含变更审计中心）+ 事前风控预警 + A4 决算单 + 7 图 2× PNG 导出。
 */
(function () {
  const S = window.FLStore;
  const C = window.FLCharts;

  const listState = { q: "", genre: "", channel: "", stage: "", studio_id: "", sort: "heat_desc", view: "grid", page: 1 };
  const analyticsFilter = { genre: "", channel: "", stage: "" };
  const scheduleFilter = { status: "", drama_id: "" };
  const complianceFilter = { q: "", status: "", tier: "", warning: false, rectify: false, blocked: false, ai_only: false };
  const revenueFilter = { q: "", status: "", channel_type: "", drama_id: "" };
  const auditFilter = { entity_type: "", action: "", q: "", page: 1 };
  let lastRenderCtx = null;

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function todayIso() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  function currentMonthIso() {
    return todayIso().slice(0, 7);
  }

  function tierShort(amountCent, special) {
    return special || amountCent >= 30000 ? "一类" : amountCent >= 10000 ? "二类" : "三类";
  }

  function showFlash(msg, type = "success") {
    const stack = document.getElementById("flashStack");
    if (!stack) return;
    const el = document.createElement("div");
    el.className = `flash-item flash-${type}`;
    el.innerHTML = `<span>${esc(msg)}</span><button type="button" class="flash-close" aria-label="关闭">&times;</button>`;
    el.querySelector(".flash-close").addEventListener("click", () => el.remove());
    stack.prepend(el);
    setTimeout(() => el.remove(), 5000);
  }

  function stageBadgeClass(stage) {
    if (stage === "红果热播") return "badge-accent";
    if (stage === "开机拍摄") return "badge-warning";
    if (stage === "已收官") return "badge-positive";
    return "badge-neutral";
  }

  function auditBadgeClass(status) {
    if (status === "审定通过") return "badge-positive";
    if (status === "需整改") return "badge-accent";
    if (status === "省局复审") return "badge-warning";
    return "badge-neutral";
  }

  function renderChecksPills(row, showLabels = false) {
    return `<div class="audit-checks">${Object.entries(S.AUDIT_CHECKS)
      .map(([k, label]) => {
        const ok = !!row[k];
        return `<span class="badge ${ok ? "badge-positive" : "badge-accent"}" title="${esc(label)}">${ok ? "✓" : "✕"}${showLabels ? " " + esc(label) : ""}</span>`;
      })
      .join("")}</div>`;
  }

  function splitCoverTitle(raw) {
    const t = String(raw || "");
    if (t.includes("：")) {
      const idx = t.indexOf("：");
      return [t.slice(0, Math.min(idx + 1, 9)), t.slice(idx + 1, idx + 10)];
    }
    if (t.length > 8) {
      const half = Math.ceil(t.length / 2);
      return [t.slice(0, half), t.slice(half, half + 9)];
    }
    return [t, ""];
  }

  function renderSlateSvg(drama, compact = false) {
    const pal = S.COVER_PALETTES[drama.cover_palette] || S.COVER_PALETTES.cinnabar;
    const [line1, line2] = splitCoverTitle(drama.title);
    const patId = `sl-${drama.id}-${compact ? "s" : "l"}-${Math.floor(Math.random() * 9999)}`;
    return `
      <svg class="slate-poster-svg" viewBox="0 0 270 380" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${esc(drama.title)}">
        <defs>
          <pattern id="${patId}" width="24" height="24" patternUnits="userSpaceOnUse" patternTransform="rotate(-32)">
            <rect width="12" height="24" fill="${pal.accent}" opacity="0.88" />
            <rect x="12" width="12" height="24" fill="#F4F1EA" opacity="0.16" />
          </pattern>
        </defs>
        <rect width="270" height="380" fill="${pal.bg}" />
        <g stroke="${pal.grid}" stroke-width="1">
          <line x1="0" y1="76" x2="270" y2="76" /><line x1="0" y1="152" x2="270" y2="152" />
          <line x1="0" y1="228" x2="270" y2="228" /><line x1="0" y1="304" x2="270" y2="304" />
          <line x1="90" y1="34" x2="90" y2="380" /><line x1="180" y1="34" x2="180" y2="380" />
        </g>
        <rect x="0" y="0" width="270" height="26" fill="url(#${patId})" />
        <line x1="0" y1="26" x2="270" y2="26" stroke="#F4F1EA" stroke-opacity="0.24" stroke-width="1" />
        <circle cx="206" cy="134" r="76" fill="none" stroke="${pal.accent}" stroke-opacity="0.34" stroke-width="1.2" />
        <circle cx="206" cy="134" r="46" fill="${pal.accent}" fill-opacity="0.14" />
        <path d="M22 50 L36 50 M22 50 L22 64 M248 50 L234 50 M248 50 L248 64 M22 356 L36 356 M22 356 L22 342 M248 356 L234 356 M248 356 L248 342"
              stroke="#F4F1EA" stroke-opacity="0.38" stroke-width="1.4" fill="none" />
        <text x="26" y="64" fill="${pal.sub}" font-family="Consolas, monospace" font-size="11.5" letter-spacing="1.4">${esc(drama.drama_code)}</text>
        <text x="244" y="64" text-anchor="end" fill="#F4F1EA" fill-opacity="0.56" font-family="Consolas, monospace" font-size="10.5">9:16 · ${drama.episodes}EP</text>
        <rect x="26" y="184" width="3.5" height="92" rx="1.75" fill="${pal.accent}" />
        <text x="40" y="212" fill="#FBF9F5" font-family="Noto Serif SC, Songti SC, serif" font-size="${compact ? 22 : 23}" font-weight="700">${esc(line1)}</text>
        ${line2 ? `<text x="40" y="246" fill="${pal.sub}" font-family="Noto Serif SC, Songti SC, serif" font-size="${compact ? 19 : 20}" font-weight="600">${esc(line2)}</text>` : ""}
        <text x="40" y="286" fill="#F4F1EA" fill-opacity="0.72" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="12">${esc(drama.genre)} · ${esc(drama.channel)}</text>
        <rect x="26" y="316" width="84" height="24" rx="12" fill="${pal.accent}" fill-opacity="0.22" stroke="${pal.accent}" stroke-opacity="0.72" stroke-width="1" />
        <text x="68" y="332" text-anchor="middle" fill="#FBF9F5" font-family="PingFang SC, Microsoft YaHei, sans-serif" font-size="11.5">${esc(drama.stage)}</text>
        <text x="244" y="332" text-anchor="end" fill="${drama.hongguo_heat > 0 ? pal.sub : "#F4F1EA"}" fill-opacity="${drama.hongguo_heat > 0 ? "1" : "0.52"}" font-family="Consolas, monospace" font-size="${drama.hongguo_heat > 0 ? 12 : 11}" font-weight="${drama.hongguo_heat > 0 ? 600 : 400}">${drama.hongguo_heat > 0 ? `热度 ${drama.hongguo_heat}W` : "制作筹备期"}</text>
      </svg>`;
  }

  function renderDramaCard(d) {
    return `
      <a class="drama-card" href="#/dramas/${d.id}">
        <div class="drama-thumb">${renderSlateSvg(d, true)}</div>
        <div class="drama-card-body">
          <div class="drama-card-top">
            <span class="drama-code">${esc(d.drama_code)}</span>
            <span class="badge ${stageBadgeClass(d.stage)}"><span class="badge-dot"></span>${esc(d.stage)}</span>
          </div>
          <h3 class="drama-card-title" title="${esc(d.title)}">${esc(d.title)}</h3>
          <div class="drama-card-sub">${esc(d.genre)} · ${esc(d.channel)} · ${d.episodes}集 · ${esc(d.studio_name)}</div>
          <div class="drama-card-stats">
            <div><span class="mini-metric-label">预算/实支</span><span class="mini-metric-val ${d.is_over_budget ? "text-accent" : ""}">${d.budget_planned.toFixed(0)}/${d.actual_cost.toFixed(0)}万</span></div>
            <div><span class="mini-metric-label">红果热度</span><span class="mini-metric-val">${d.hongguo_heat ? d.hongguo_heat + "W" : "待上线"}</span></div>
            <div><span class="mini-metric-label">净 ROI</span><span class="mini-metric-val ${d.net_roi >= 2.5 ? "text-positive" : ""}">${d.net_roi ? d.net_roi.toFixed(2) + "x" : "--"}</span></div>
          </div>
        </div>
      </a>`;
  }

  function updateNavHighlight(activeKey) {
    const nav = document.getElementById("mainNav");
    const indicator = document.getElementById("navIndicator");
    if (!nav || !indicator) return;
    const links = Array.from(nav.querySelectorAll(".nav-link"));
    links.forEach((el) => el.classList.toggle("is-active", el.dataset.nav === activeKey));
    const active = nav.querySelector(".nav-link.is-active") || links[0];
    if (active) {
      indicator.style.width = `${active.offsetWidth}px`;
      indicator.style.transform = `translateX(${active.offsetLeft - 4}px)`;
      indicator.style.opacity = "1";
    }
  }

  function bindNavHoverOnce() {
    const nav = document.getElementById("mainNav");
    const indicator = document.getElementById("navIndicator");
    if (!nav || !indicator || nav.dataset.bound) return;
    nav.dataset.bound = "1";
    const links = Array.from(nav.querySelectorAll(".nav-link"));
    links.forEach((link) => {
      link.addEventListener("mouseenter", () => {
        nav.classList.add("has-hover");
        links.forEach((el) => el.classList.remove("is-hovered"));
        link.classList.add("is-hovered");
        indicator.style.width = `${link.offsetWidth}px`;
        indicator.style.transform = `translateX(${link.offsetLeft - 4}px)`;
      });
    });
    nav.addEventListener("mouseleave", () => {
      nav.classList.remove("has-hover");
      links.forEach((el) => el.classList.remove("is-hovered"));
      const active = nav.querySelector(".nav-link.is-active");
      if (active) {
        indicator.style.width = `${active.offsetWidth}px`;
        indicator.style.transform = `translateX(${active.offsetLeft - 4}px)`;
      }
    });
  }

  /* ---------------- 页面 1：首页总览（含制片待办速览 + 键盘切换） ---------------- */

  function renderHome(root) {
    C.disposeAll();
    updateNavHighlight("home");
    const { kpis: k, featured_drama: feat, scrub_series: scrub, spotlight } = S.getHomeSummary();
    const maxH = scrub.length ? Math.max(...scrub.map((x) => x.hongguo_heat)) : 1;
    const minH = scrub.length ? Math.min(...scrub.map((x) => x.hongguo_heat)) : 0;
    const floorH = minH * 0.72;
    const spanH = Math.max(1, maxH - floorH);

    root.innerHTML = `
      <section class="hero-editorial">
        <div class="reveal-once">
          <div class="hero-kicker"><span class="hero-kicker-dot"></span><span>红果微短剧工业化制片台账 · v3.0.0（Stage 4 终审公网版）</span></div>
          <h1 class="hero-headline">从第一张通告，<br>到最后一笔分账。</h1>
          <p class="hero-lead">${k.shooting_count} 部正在拍摄，${k.over_budget_count} 部实支超过预算。打通 7 表关系台账、合规越线事前预警、收支双账本、变更审计中心与七图 2× 导出。</p>
          <div class="hero-actions">
            <a class="btn btn-primary" href="#/schedules">查看拍摄通告</a>
            <a class="btn btn-secondary" href="#/analytics">进入七图数据洞察</a>
            <a class="btn btn-ghost" href="#/dramas">检索全部 ${k.total_dramas} 部片单</a>
          </div>
          <div class="kpi-ledger">
            <div class="kpi-cell"><div class="kpi-label">在库微短剧</div><div class="kpi-value">${k.total_dramas}</div><div class="kpi-sub">在制/热播 ${k.active_count} · 拍摄中 ${k.shooting_count}</div></div>
            <div class="kpi-cell"><div class="kpi-label">预算执行率</div><div class="kpi-value ${k.over_budget_count > 0 ? "is-accent" : ""}">${k.exec_rate.toFixed(1)}%</div><div class="kpi-sub">实支 ${k.total_actual.toFixed(1)} 万 · 超支 ${k.over_budget_count} 部</div></div>
            <div class="kpi-cell"><div class="kpi-label">红果峰值热度</div><div class="kpi-value">${k.peak_heat.toLocaleString()}W</div><div class="kpi-sub">上线均值 ${k.avg_heat.toLocaleString()} 万</div></div>
            <div class="kpi-cell"><div class="kpi-label">综合净 ROI</div><div class="kpi-value">${k.avg_roi.toFixed(2)}x</div><div class="kpi-sub">累计分账 ${k.total_revenue.toFixed(2)} 万元</div></div>
          </div>
        </div>
        ${feat ? `
          <div class="featured-slate-wrap reveal-once reveal-delay-1">
            <a class="featured-slate-card" href="#/dramas/${feat.id}">
              ${renderSlateSvg(feat)}
              <div class="featured-slate-footer">
                <div class="featured-slate-meta"><span>当期头牌热剧 · ${esc(feat.studio_name)}</span><span class="mono text-accent">查看档案</span></div>
                <div class="featured-slate-metrics">
                  <div><span class="mini-metric-label">核定 / 实支</span><span class="mini-metric-val">${feat.budget_planned.toFixed(0)}/${feat.actual_cost.toFixed(0)}万</span></div>
                  <div><span class="mini-metric-label">累计分账</span><span class="mini-metric-val text-positive">${feat.revenue_actual.toFixed(1)}万</span></div>
                  <div><span class="mini-metric-label">净 ROI</span><span class="mini-metric-val text-accent">${feat.net_roi.toFixed(2)}x</span></div>
                </div>
              </div>
            </a>
          </div>` : ""}
      </section>

      <nav class="readiness-strip todo-strip" aria-label="制片待办速览">
        <strong>制片待办速览</strong>
        <a href="#/compliance" id="todoBlocked">提审阻断 <b>${k.blocked_count}</b> 部</a>
        <a href="#/compliance" id="todoEscalated">越线提级 <b>${k.escalated_count}</b> 部</a>
        <a href="#/revenues" id="todoReconciling">待核回款 <b>${k.reconciling_amount.toFixed(2)}</b> 万</a>
        <a href="#/schedules" id="todoDelayed">延期通告 <b>${k.delayed_schedule_count}</b> 条</a>
        <a href="#/audit-logs">变更审计中心 →</a>
      </nav>

      ${scrub.length ? `
      <section class="scrub-section">
        <div class="scrub-card">
          <div class="scrub-header">
            <div>
              <h2 class="scrub-readout-title" id="scrubTitle" aria-live="polite">${esc(scrub[0].title)}</h2>
              <div class="scrub-readout-sub" id="scrubSub">${esc(scrub[0].drama_code)} · ${esc(scrub[0].genre)} · 实支 ${scrub[0].actual_cost} 万 / 预算 ${scrub[0].budget_planned} 万</div>
              <a class="panel-meta" id="scrubLink" href="#/dramas/${scrub[0].id}">查看档案 →</a>
            </div>
            <div class="scrub-readout-nums">
              <div><span class="mini-metric-label">红果峰值热度</span><span class="scrub-big-num" id="scrubHeat">${scrub[0].hongguo_heat} 万</span></div>
              <div><span class="mini-metric-label">累计分账</span><span class="mini-metric-val" style="font-size:20px;" id="scrubRev">${scrub[0].revenue_actual} 万</span></div>
              <div><span class="mini-metric-label">净 ROI</span><span class="mini-metric-val text-positive" style="font-size:20px;" id="scrubRoi">${scrub[0].net_roi}x</span></div>
            </div>
          </div>
          <div class="scrub-bars" id="scrubBars">
            ${scrub.map((item, idx) => {
              const pct = Math.min(100, Math.round(24 + ((item.hongguo_heat - floorH) / spanH) * 76));
              return `<a class="scrub-bar-item ${idx === 0 ? "is-active" : ""}" href="#/dramas/${item.id}" data-idx="${idx}" aria-label="${esc(item.title)}，左右键切换，回车查看档案">
                <span class="scrub-bar-fill" style="height:${pct}%;"></span>
                <span class="scrub-bar-code">${esc(item.drama_code.slice(-2))}</span>
              </a>`;
            }).join("")}
          </div>
        </div>
      </section>` : ""}

      <section class="section-block">
        <div class="section-head">
          <h2 class="section-title">在制推进与红果热播精选</h2>
          <a class="btn btn-secondary btn-sm" href="#/dramas">打开完整片单台账</a>
        </div>
        <div class="drama-grid">${spotlight.map(renderDramaCard).join("")}</div>
      </section>`;

    document.getElementById("todoBlocked").addEventListener("click", () => {
      Object.assign(complianceFilter, { q: "", status: "", tier: "", warning: false, rectify: false, blocked: true, ai_only: false });
    });
    document.getElementById("todoEscalated").addEventListener("click", () => {
      Object.assign(complianceFilter, { q: "", status: "", tier: "", warning: true, rectify: false, blocked: false, ai_only: false });
    });
    document.getElementById("todoReconciling").addEventListener("click", () => {
      Object.assign(revenueFilter, { q: "", status: "对账中", channel_type: "", drama_id: "" });
    });
    document.getElementById("todoDelayed").addEventListener("click", () => {
      Object.assign(scheduleFilter, { status: "延期", drama_id: "" });
    });

    const barWrap = document.getElementById("scrubBars");
    if (barWrap) {
      const items = Array.from(barWrap.querySelectorAll(".scrub-bar-item"));
      const activate = (el) => {
        items.forEach((x) => x.classList.remove("is-active"));
        el.classList.add("is-active");
        const d = scrub[Number(el.dataset.idx)];
        document.getElementById("scrubTitle").textContent = d.title;
        document.getElementById("scrubSub").textContent = `${d.drama_code} · ${d.genre} · 实支 ${d.actual_cost} 万 / 预算 ${d.budget_planned} 万`;
        document.getElementById("scrubHeat").textContent = `${d.hongguo_heat} 万`;
        document.getElementById("scrubRev").textContent = `${d.revenue_actual} 万`;
        document.getElementById("scrubRoi").textContent = `${d.net_roi}x`;
        document.getElementById("scrubLink").setAttribute("href", `#/dramas/${d.id}`);
      };
      items.forEach((el, idx) => {
        el.addEventListener("mouseenter", () => { barWrap.classList.add("is-scrubbing"); activate(el); });
        el.addEventListener("focus", () => { barWrap.classList.add("is-scrubbing"); activate(el); });
        el.addEventListener("keydown", (e) => {
          if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
          e.preventDefault();
          const step = e.key === "ArrowLeft" ? -1 : 1;
          items[(idx + step + items.length) % items.length].focus();
        });
      });
      barWrap.addEventListener("mouseleave", () => barWrap.classList.remove("is-scrubbing"));
    }
  }

  /* ---------------- 页面 2：短剧片单库 ---------------- */

  function renderDramas(root) {
    C.disposeAll();
    updateNavHighlight("dramas");
    const allMatched = S.listDramas(listState);
    const perPage = 9;
    const pages = Math.max(1, Math.ceil(allMatched.length / perPage));
    if (listState.page > pages) listState.page = 1;
    const pageItems = allMatched.slice((listState.page - 1) * perPage, listState.page * perPage);
    const studios = S.listStudios();

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">红果短剧片单库</h1>
          <p class="page-desc">共检索到 <strong class="mono">${allMatched.length}</strong> 部短剧档案，支持多条件组合筛选、画册/台账双视图切换与 CSV 导出。</p>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <button type="button" class="btn btn-secondary btn-sm" id="exportCsvBtn">导出当前 CSV</button>
          <a class="btn btn-primary btn-sm" href="#/dramas/new">立项新短剧</a>
        </div>
      </div>

      <div class="filter-bar">
        <input class="input filter-search" type="search" id="fQ" value="${esc(listState.q)}" placeholder="检索剧名、编号或厂牌…" />
        <select class="select" id="fGenre"><option value="">全部题材</option>${S.GENRES.map((g) => `<option value="${g}" ${listState.genre === g ? "selected" : ""}>${g}</option>`).join("")}</select>
        <select class="select" id="fChannel"><option value="">全部频向</option>${S.CHANNELS.map((c) => `<option value="${c}" ${listState.channel === c ? "selected" : ""}>${c}</option>`).join("")}</select>
        <select class="select" id="fStage"><option value="">全部阶段</option>${S.STAGES.map((s) => `<option value="${s}" ${listState.stage === s ? "selected" : ""}>${s}</option>`).join("")}</select>
        <select class="select" id="fStudio"><option value="">全部承制厂牌</option>${studios.map((st) => `<option value="${st.id}" ${String(listState.studio_id) === String(st.id) ? "selected" : ""}>${esc(st.name)}</option>`).join("")}</select>
        <select class="select" id="fSort">
          <option value="heat_desc" ${listState.sort === "heat_desc" ? "selected" : ""}>按红果热度降序</option>
          <option value="roi_desc" ${listState.sort === "roi_desc" ? "selected" : ""}>按净 ROI 降序</option>
          <option value="budget_desc" ${listState.sort === "budget_desc" ? "selected" : ""}>按核定预算降序</option>
          <option value="overrun_desc" ${listState.sort === "overrun_desc" ? "selected" : ""}>按超支率降序</option>
          <option value="date_desc" ${listState.sort === "date_desc" ? "selected" : ""}>按开机时间最新</option>
          <option value="code_asc" ${listState.sort === "code_asc" ? "selected" : ""}>按编号升序</option>
        </select>
        <button type="button" class="btn btn-ghost btn-sm" id="fReset">重置</button>
        <div style="margin-left:auto;display:flex;gap:6px;">
          <button type="button" class="btn btn-sm ${listState.view === "grid" ? "btn-secondary" : "btn-ghost"}" id="vGrid">画册视图</button>
          <button type="button" class="btn btn-sm ${listState.view === "table" ? "btn-secondary" : "btn-ghost"}" id="vTable">台账表视图</button>
        </div>
      </div>

      ${!pageItems.length ? `<div class="panel" style="text-align:center;padding:52px 24px;"><h2 class="serif">未检索到符合条件的短剧</h2><p class="text-muted">可重置筛选条件或立项录入新剧。</p></div>` :
        listState.view === "table" ? `
        <div class="ledger-table-wrap"><table class="ledger-table">
          <thead><tr><th>编号</th><th>短剧名称</th><th>题材 / 频向</th><th>承制厂牌</th><th>阶段</th><th class="num-right">预算(万)</th><th class="num-right">实支(万)</th><th class="num-right">偏差率</th><th class="num-right">红果热度</th><th class="num-right">净 ROI</th><th style="text-align:right;white-space:nowrap;">操作</th></tr></thead>
          <tbody>${pageItems.map((d) => `
            <tr>
              <td class="mono text-muted">${esc(d.drama_code)}</td>
              <td><a href="#/dramas/${d.id}" style="font-weight:600;">${esc(d.title)}</a></td>
              <td>${esc(d.genre)} · ${esc(d.channel)}</td>
              <td>${esc(d.studio_name)}</td>
              <td><span class="badge ${stageBadgeClass(d.stage)}"><span class="badge-dot"></span>${esc(d.stage)}</span></td>
              <td class="num-right">${d.budget_planned.toFixed(1)}</td>
              <td class="num-right">${d.actual_cost.toFixed(1)}</td>
              <td class="num-right ${d.overrun_rate > 0 ? "text-accent" : "text-positive"}">${d.overrun_rate > 0 ? "+" : ""}${d.overrun_rate.toFixed(1)}%</td>
              <td class="num-right">${d.hongguo_heat ? d.hongguo_heat + "W" : "--"}</td>
              <td class="num-right">${d.net_roi ? d.net_roi.toFixed(2) + "x" : "--"}</td>
              <td style="text-align:right;white-space:nowrap;"><a class="btn btn-ghost btn-sm" href="#/dramas/${d.id}">档案</a><a class="btn btn-ghost btn-sm" href="#/dramas/${d.id}/edit">编辑</a></td>
            </tr>`).join("")}</tbody>
        </table></div>` : `<div class="drama-grid">${pageItems.map(renderDramaCard).join("")}</div>`}

      ${pages > 1 ? `<nav class="pagination">${Array.from({ length: pages }, (_, i) => i + 1).map((p) => `<button type="button" class="page-pill ${p === listState.page ? "is-active" : ""}" data-page="${p}">${p}</button>`).join("")}</nav>` : ""}`;

    const sync = () => {
      listState.q = document.getElementById("fQ").value;
      listState.genre = document.getElementById("fGenre").value;
      listState.channel = document.getElementById("fChannel").value;
      listState.stage = document.getElementById("fStage").value;
      listState.studio_id = document.getElementById("fStudio").value;
      listState.sort = document.getElementById("fSort").value;
      listState.page = 1;
      renderDramas(root);
    };
    ["fGenre", "fChannel", "fStage", "fStudio", "fSort"].forEach((id) => document.getElementById(id).addEventListener("change", sync));
    document.getElementById("fQ").addEventListener("keydown", (e) => { if (e.key === "Enter") sync(); });
    document.getElementById("fQ").addEventListener("search", sync);
    document.getElementById("fReset").addEventListener("click", () => { Object.assign(listState, { q: "", genre: "", channel: "", stage: "", studio_id: "", sort: "heat_desc", page: 1 }); renderDramas(root); });
    document.getElementById("vGrid").addEventListener("click", () => { listState.view = "grid"; renderDramas(root); });
    document.getElementById("vTable").addEventListener("click", () => { listState.view = "table"; renderDramas(root); });
    document.getElementById("exportCsvBtn").addEventListener("click", () => { S.exportCsv(allMatched); showFlash(`已导出 ${allMatched.length} 部短剧 CSV`); });
    root.querySelectorAll("[data-page]").forEach((btn) => btn.addEventListener("click", () => { listState.page = Number(btn.dataset.page); renderDramas(root); }));
  }

  /* ---------------- 页面 3：单剧深度档案（含事前越线预警 + A4 决算单） ---------------- */

  function renderSettlementSheet(d, audit) {
    const sumPlanned = d.budget_entries.reduce((a, b) => a + Number(b.planned_amount || 0), 0);
    const sumRev = d.revenue_entries.reduce((a, r) => a + Number(r.amount || 0), 0);
    const checksDone = Object.keys(S.AUDIT_CHECKS).filter((k) => audit[k]).length;
    return `
      <article class="settlement-sheet">
        <header><b>帧序　/　制片决算单</b><span>${esc(d.drama_code)}　　${todayIso()}</span></header>
        <h1>${esc(d.title)}</h1>
        <p>${esc(d.studio_name)}　　${esc(d.genre)} / ${esc(d.channel)}　　${d.episodes} 集　　${esc(d.stage)}</p>
        <p>开机 ${esc(d.start_date)}　　上线 ${esc(d.release_date || "待定")}　　金额单位为万元</p>
        <h2>收支决算</h2>
        <table>
          <thead><tr><th>核定预算</th><th>实际支出</th><th>实支减预算</th><th>累计分账</th><th>已到账</th><th>对账中</th><th>回款率</th></tr></thead>
          <tbody><tr>
            <td>${d.budget_planned.toFixed(2)}</td><td>${d.actual_cost.toFixed(2)}</td><td>${d.budget_variance.toFixed(2)}</td>
            <td>${d.revenue_actual.toFixed(2)}</td><td>${d.revenue_received.toFixed(2)}</td><td>${d.revenue_reconciling.toFixed(2)}</td>
            <td>${d.revenue_collection_rate.toFixed(2)}%</td>
          </tr></tbody>
        </table>
        <p>净利 ${d.net_profit.toFixed(2)}　　净 ROI ${d.net_roi.toFixed(2)} 倍</p>
        <h2>合规备案与 12 月 1 日提审新规</h2>
        <p>${esc(audit.filing_code)}　　${esc(d.current_tier)}　　${esc(audit.audit_status)}　　审核人 ${esc(audit.reviewer)}</p>
        <p>单集最短 ${d.min_episode_seconds} 秒　　专项核验 ${checksDone}/4　　${d.has_ai_content ? `AI 证明 ${audit.ai_proof_done}/4` : "未声明 AI 内容"}　<strong>${audit.is_submission_blocked ? "提审阻断" : "提审就绪"}</strong></p>
        <h2>制作成本流水</h2>
        <table>
          <thead><tr><th>入账日期</th><th>科目</th><th>预算</th><th>实支</th><th>经办人</th><th>凭证备注</th></tr></thead>
          <tbody>${d.budget_entries.length ? d.budget_entries.map((b) => `<tr><td>${esc(b.spent_date)}</td><td>${esc(b.category)}</td><td>${Number(b.planned_amount).toFixed(2)}</td><td>${Number(b.actual_amount).toFixed(2)}</td><td>${esc(b.handler)}</td><td>${esc(b.voucher_note)}</td></tr>`).join("") : `<tr><td colspan="6">尚无支出</td></tr>`}</tbody>
          <tfoot><tr><th colspan="2" scope="row">成本合计</th><td>${sumPlanned.toFixed(2)}</td><td>${d.actual_cost.toFixed(2)}</td><td colspan="2"></td></tr></tfoot>
        </table>
        <h2>分账回款明细</h2>
        <table>
          <thead><tr><th>账期</th><th>登记日期</th><th>渠道</th><th>金额</th><th>状态</th><th>经办人</th><th>凭证备注</th></tr></thead>
          <tbody>${d.revenue_entries.length ? d.revenue_entries.map((r) => `<tr><td>${esc(r.settlement_month)}</td><td>${esc(r.settled_date)}</td><td>${esc(r.channel_type)}</td><td>${Number(r.amount).toFixed(2)}</td><td>${esc(r.status)}</td><td>${esc(r.handler)}</td><td>${esc(r.voucher_note)}</td></tr>`).join("") : `<tr><td colspan="7">尚无回款流水</td></tr>`}</tbody>
          <tfoot><tr><th colspan="3" scope="row">回款流水合计</th><td>${sumRev.toFixed(2)}</td><td colspan="3"></td></tr></tfoot>
        </table>
        <footer>制片签字 __________________　　财务复核 __________________　　日期 ______________</footer>
      </article>`;
  }

  function renderDramaDetail(root, id) {
    updateNavHighlight("dramas");
    const d = S.getDrama(id);
    if (!d) {
      root.innerHTML = `<section class="panel" style="text-align:center;padding:48px;"><h2>未找到该短剧档案</h2><a class="btn btn-primary" href="#/dramas">返回片单库</a></section>`;
      return;
    }
    const nextDay = d.schedules.reduce((m, s) => Math.max(m, s.shoot_day), 0) + 1;
    const barW = Math.min(100, d.budget_utilization);
    const stageIdx = S.STAGES.indexOf(d.stage);
    const audit = d.compliance;

    root.innerHTML = `
      <div class="detail-actions" style="margin-bottom:18px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
        <a class="btn btn-ghost btn-sm" href="#/dramas">返回短剧片单库</a>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <button type="button" class="btn btn-secondary btn-sm" id="printSheetBtn">打印 A4 决算单</button>
          <a class="btn btn-secondary btn-sm" href="#/dramas/${d.id}/edit">编辑剧目档案</a>
          <button type="button" class="btn btn-danger-outline btn-sm" id="deleteDramaBtn">删除剧目</button>
        </div>
      </div>

      <section class="detail-hero">
        <div style="border-radius:12px;overflow:hidden;border:1px solid var(--border-strong);box-shadow:var(--shadow-poster);">${renderSlateSvg(d)}</div>
        <div>
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px;">
            <span class="mono text-muted">${esc(d.drama_code)}</span>
            <span class="badge ${stageBadgeClass(d.stage)}"><span class="badge-dot"></span>${esc(d.stage)}</span>
            <span class="badge badge-neutral">${esc(d.genre)} · ${esc(d.channel)} · ${d.episodes} 集 · 单集 ${d.min_episode_seconds} 秒</span>
            ${d.has_ai_content ? `<span class="badge badge-warning">含 AI 内容</span>` : ""}
          </div>
          <h1 class="page-title" style="margin-bottom:10px;">${esc(d.title)}</h1>
          <p class="page-desc" style="margin-top:0;margin-bottom:16px;">${esc(d.logline || "暂未录入剧情看点简介。")}</p>

          <ol class="stage-track" aria-label="生命周期阶段">
            ${S.STAGES.map((st, idx) => `<li class="${idx <= stageIdx ? "completed" : ""}" ${idx === stageIdx ? 'aria-current="step"' : ""}>${st}</li>`).join("")}
          </ol>

          <div class="kpi-ledger" style="margin-bottom:20px;">
            <div class="kpi-cell"><div class="kpi-label">累计实支 / 核定预算</div><div class="kpi-value ${d.is_over_budget ? "is-accent" : ""}">${d.actual_cost.toFixed(2)} <span style="font-size:14px;color:var(--text-muted);">/ ${d.budget_planned.toFixed(2)}万</span></div><div class="kpi-sub">${d.is_over_budget ? `<span class="text-accent">已超支 +${d.overrun_rate.toFixed(1)}%</span>` : `<span class="text-positive">预算可控（执行 ${d.budget_utilization.toFixed(1)}%）</span>`}</div></div>
            <div class="kpi-cell"><div class="kpi-label">红果峰值热度</div><div class="kpi-value">${d.hongguo_heat ? d.hongguo_heat.toLocaleString() + "W" : "--"}</div><div class="kpi-sub">追剧收藏 ${d.favorites_count} 万</div></div>
            <div class="kpi-cell"><div class="kpi-label">累计分账 / 净 ROI</div><div class="kpi-value text-positive">${d.net_roi ? d.net_roi.toFixed(2) + "x" : "--"}</div><div class="kpi-sub">分账 ${d.revenue_actual.toFixed(2)} 万 · 净利 ${d.net_profit >= 0 ? "+" : ""}${d.net_profit.toFixed(2)} 万</div></div>
            <div class="kpi-cell"><div class="kpi-label">承制厂牌与档期</div><div class="kpi-value" style="font-size:16px;font-family:var(--font-sans);">${esc(d.studio_name)}</div><div class="kpi-sub mono" style="white-space:nowrap;">开机 ${esc(d.start_date)}</div><div class="kpi-sub mono" style="margin-top:2px;white-space:nowrap;">上线 ${esc(d.release_date || "待定")}</div></div>
          </div>

          <section class="panel audit-card" style="margin-bottom:18px;">
            <div class="panel-header">
              <h2 class="panel-title">合规备案 <span class="badge ${auditBadgeClass(audit.audit_status)}"><span class="badge-dot"></span>${esc(audit.audit_status)}</span></h2>
              <button type="button" class="btn btn-secondary btn-sm" id="gotoComplianceBtn">前往合规审核 →</button>
            </div>
            <div class="audit-meta">
              <span class="mono">${esc(audit.filing_code)}</span>
              <span>责任人 ${esc(audit.reviewer)}</span>
              <span>立项 ${esc(audit.planned_tier)}${audit.is_special ? "（特殊题材）" : ""} → 当前 ${esc(audit.current_tier)}</span>
              <span>${audit.is_submission_blocked ? `<strong class="text-accent">提审阻断：${esc(audit.blocked_reasons.join("；"))}</strong>` : `<span class="text-positive">12 月 1 日新规就绪</span>`}</span>
            </div>
            ${audit.tier_escalation_warning ? `<p class="text-accent" style="margin:8px 0;"><strong>越线提级预警</strong>　${esc(audit.tier_escalation_message)}</p>` : ""}
            ${renderChecksPills(audit, true)}
            ${audit.review_notes ? `<div class="kpi-sub" style="margin-top:8px;">${esc(audit.review_notes)}</div>` : ""}
          </section>

          <div class="panel" style="padding:18px 20px;">
            <div style="display:flex;justify-content:space-between;align-items:baseline;gap:12px;">
              <span style="font-weight:600;font-size:13.5px;">单剧六大科目预算执行对比（万元）</span>
              <span class="mono text-muted" style="font-size:12px;">执行率 ${d.budget_utilization.toFixed(1)}% · 通告杀青 ${d.schedule_completed}/${d.schedule_total}</span>
            </div>
            <div class="progress-track"><div class="progress-fill ${d.is_over_budget ? "is-over" : ""}" style="width:${barW}%;"></div></div>
            <div id="dramaCostMiniChart" class="chart-box-mini" style="margin-top:12px;"></div>
          </div>
        </div>
      </section>

      <div class="two-col-grid">
        <section class="panel">
          <div class="panel-header"><h2 class="panel-title">分日拍摄通告（${d.schedule_total} 条）</h2><span class="panel-meta">杀青进度 ${d.schedule_progress.toFixed(1)}%</span></div>
          <form class="inline-add-form" id="addScheduleForm">
            <input class="input mono" type="number" name="shoot_day" min="1" max="60" value="${nextDay}" placeholder="日序" required />
            <input class="input mono" type="date" name="shoot_date" value="${todayIso()}" required />
            <input class="input" type="text" name="scene_range" placeholder="场次如 71-82场" required />
            <input class="input" type="text" name="location" placeholder="主要取景地" required />
            <input class="input" type="text" name="lead_crew" placeholder="现场统筹" required />
            <button class="btn btn-primary btn-sm" type="submit">新增通告</button>
          </form>
          ${d.schedules.length ? `<div class="ledger-table-wrap"><table class="ledger-table">
            <thead><tr><th>日序</th><th>日期 / 场次</th><th>取景地 / 统筹</th><th>状态切换</th><th></th></tr></thead>
            <tbody>${d.schedules.map((s) => `
              <tr>
                <td class="mono">D${String(s.shoot_day).padStart(2, "0")}</td>
                <td style="white-space:nowrap;"><div class="mono" style="font-size:12.5px;">${esc(s.shoot_date)}</div><div class="text-muted" style="font-size:12px;">${esc(s.scene_range)}</div></td>
                <td><div>${esc(s.location)}</div><div class="text-muted" style="font-size:12px;">${esc(s.lead_crew)}</div></td>
                <td><select class="select" data-sch-status="${s.id}" style="padding:4px 8px;font-size:12px;">${S.SCHEDULE_STATUSES.map((st) => `<option value="${st}" ${s.status === st ? "selected" : ""}>${st}</option>`).join("")}</select></td>
                <td><button type="button" class="btn btn-ghost btn-sm text-accent" data-del-sch="${s.id}">删</button></td>
              </tr>`).join("")}</tbody>
          </table></div>` : `<p class="text-muted">尚无拍摄通告。</p>`}
        </section>

        <section class="panel" id="budget-panel">
          <div class="panel-header"><h2 class="panel-title">制作成本流水（${d.budget_entries.length} 笔）</h2><span class="panel-meta">支持事前超支与越线实时预警</span></div>
          <form class="inline-add-form" id="addBudgetForm">
            <select class="select" name="category">${S.BUDGET_CATEGORIES.map((c) => `<option value="${c}">${c}</option>`).join("")}</select>
            <input class="input mono" type="number" step="0.01" min="0" name="planned_amount" placeholder="科目预算(万)" value="0" />
            <input class="input mono" type="number" step="0.01" min="0.01" name="actual_amount" placeholder="实支金额(万)" required />
            <input class="input mono" type="date" name="spent_date" value="${todayIso()}" required />
            <input class="input" type="text" name="handler" placeholder="经办人" required />
            <input class="input" type="text" name="voucher_note" placeholder="凭证号或备注（选填）" maxlength="300" />
            <div class="cost-preview" id="costPreview" role="status"></div>
            <button class="btn btn-primary btn-sm" type="submit">入账成本</button>
          </form>
          ${d.budget_entries.length ? `<div class="ledger-table-wrap"><table class="ledger-table">
            <thead><tr><th>科目 / 凭证</th><th class="num-right">预算(万)</th><th class="num-right">实支(万)</th><th>日期 / 经办</th><th></th></tr></thead>
            <tbody>${d.budget_entries.map((b) => `
              <tr>
                <td><div style="font-weight:600;">${esc(b.category)}</div><div class="text-muted" style="font-size:12px;">${esc(b.voucher_note)}</div></td>
                <td class="num-right">${Number(b.planned_amount).toFixed(2)}</td>
                <td class="num-right ${b.actual_amount > b.planned_amount && b.planned_amount > 0 ? "text-accent" : ""}">${Number(b.actual_amount).toFixed(2)}</td>
                <td style="white-space:nowrap;"><div class="mono" style="font-size:12px;">${esc(b.spent_date)}</div><div class="text-muted" style="font-size:12px;">${esc(b.handler)}</div></td>
                <td><button type="button" class="btn btn-ghost btn-sm text-accent" data-del-bud="${b.id}">删</button></td>
              </tr>`).join("")}</tbody>
          </table></div>` : `<p class="text-muted">尚无成本流水。</p>`}
        </section>
      </div>

      <section class="panel" style="margin-top:24px;" id="revenuePanel">
        <div class="panel-header">
          <h2 class="panel-title">分账回款流水（${d.revenue_entries.length} 笔）</h2>
          <a class="btn btn-secondary btn-sm" href="#/revenues">查看全库回款 →</a>
        </div>
        <div class="kpi-ledger" style="margin-bottom:18px;">
          <div class="kpi-cell"><div class="kpi-label">累计分账（万元）</div><div class="kpi-value">${d.revenue_actual.toFixed(2)}</div></div>
          <div class="kpi-cell"><div class="kpi-label">已到账（万元）</div><div class="kpi-value text-positive">${d.revenue_received.toFixed(2)}</div></div>
          <div class="kpi-cell"><div class="kpi-label">对账中（万元）</div><div class="kpi-value text-warning">${d.revenue_reconciling.toFixed(2)}</div></div>
          <div class="kpi-cell"><div class="kpi-label">回款率</div><div class="kpi-value">${d.revenue_collection_rate.toFixed(2)}%</div></div>
        </div>
        <form class="form-grid" id="addRevenueForm" style="grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:16px;">
          <input class="input mono" type="month" name="settlement_month" value="${currentMonthIso()}" required />
          <select class="select" name="channel_type">${S.REVENUE_CHANNELS.map((c) => `<option value="${c}">${c}</option>`).join("")}</select>
          <input class="input mono" type="number" step="0.01" min="0.01" name="amount" placeholder="金额（万元）*" required />
          <select class="select" name="status">${S.REVENUE_STATUSES.map((st) => `<option value="${st}">${st}</option>`).join("")}</select>
          <input class="input mono" type="date" name="settled_date" value="${todayIso()}" required />
          <input class="input" type="text" name="handler" placeholder="经办人 *" required />
          <input class="input" type="text" name="voucher_note" placeholder="结算单号或备注（选填）" />
          <button class="btn btn-primary btn-sm" type="submit">登记回款</button>
        </form>
        ${d.revenue_entries.length ? `<div class="ledger-table-wrap"><table class="ledger-table">
          <thead><tr><th>账期 / 日期</th><th>分账类型</th><th class="num-right">金额（万元）</th><th>凭证 / 经办人</th><th>回款状态</th><th>操作</th></tr></thead>
          <tbody>${d.revenue_entries.map((r) => `
            <tr>
              <td class="mono" style="white-space:nowrap;"><div>${esc(r.settlement_month)}</div><div class="text-muted" style="font-size:12px;">${esc(r.settled_date)}</div></td>
              <td>${esc(r.channel_type)}</td>
              <td class="num-right mono" style="font-weight:600;">${Number(r.amount).toFixed(2)}</td>
              <td><div>${esc(r.voucher_note || "分账结算单")}</div><div class="text-muted" style="font-size:12px;">${esc(r.handler)}</div></td>
              <td><button type="button" class="badge ${r.status === "已到账" ? "badge-positive" : "badge-warning"}" style="cursor:pointer;border:none;" data-toggle-rev="${r.id}" title="点击切换回款状态"><span class="badge-dot"></span>${esc(r.status)} ⇄</button></td>
              <td><button type="button" class="btn btn-ghost btn-sm text-accent" data-del-rev="${r.id}">撤销</button></td>
            </tr>`).join("")}</tbody>
        </table></div>` : `<p class="text-muted">尚无分账回款明细，登记首笔回款后将自动汇总分账总额并重算全站净 ROI。</p>`}
      </section>

      <section class="panel audit-history" style="margin-top:24px;">
        <div class="panel-header">
          <h2 class="panel-title">台账变更留痕（${d.audit_logs.length} 条）</h2>
          <a class="btn btn-secondary btn-sm" href="#/audit-logs">前往变更审计中心 →</a>
        </div>
        ${d.audit_logs.length ? `<ol class="audit-timeline">${d.audit_logs.slice(0, 20).map((l) => `
          <li>
            <time datetime="${esc(l.created_at)}Z">${esc(String(l.created_at).slice(0, 16).replace("T", " "))}</time>
            <span class="${l.action === "tier_escalated" ? "text-accent" : ""}">${esc(S.ENTITY_LABELS[l.entity_type] || l.entity_type)} / ${esc(S.ACTION_LABELS[l.action] || l.action)}</span>
            <b>${esc(l.actor)}</b>
            <span>${esc(l.summary)}</span>
          </li>`).join("")}</ol>` : `<p class="text-muted">本剧暂无变更记录。</p>`}
      </section>
      ${renderSettlementSheet(d, audit)}`;

    const bd = S.getDramaCostBreakdown(d);
    C.renderMiniCost("dramaCostMiniChart", bd);
    lastRenderCtx = { type: "detail", dramaId: d.id };

    // Stage 4 事前成本越线实时预警
    const budForm = document.getElementById("addBudgetForm");
    const costOut = document.getElementById("costPreview");
    const actualCent = Math.round(d.actual_cost * 100);
    const budgetCent = Math.round(d.budget_planned * 100);
    const curTier = tierShort(Math.max(actualCent, budgetCent), d.is_special);
    budForm.elements.actual_amount.addEventListener("input", () => {
      const inp = budForm.elements.actual_amount;
      const valid = inp.value && inp.validity.valid;
      const total = actualCent + Math.round(inp.valueAsNumber * 100);
      const next = tierShort(Math.max(total, budgetCent), d.is_special);
      const amtStr = (total / 100).toFixed(2);
      let msg = "";
      if (valid && next !== curTier) {
        const th = next === "一类" ? 300 : 100;
        msg = `越线预警：入账后累计实支 ${amtStr} 万将跨越 ${th} 万门槛，自动提级至「${next}」并触发提审复审`;
      } else if (valid && total > budgetCent) {
        msg = `预计累计实支 ${amtStr} 万（超支 +${(((total - budgetCent) * 100) / budgetCent).toFixed(1)}%）`;
      }
      costOut.classList.toggle("is-escalated", Boolean(valid && next !== curTier));
      costOut.textContent = msg;
    });

    document.getElementById("printSheetBtn").addEventListener("click", () => window.print());
    document.getElementById("gotoComplianceBtn").addEventListener("click", () => {
      Object.assign(complianceFilter, { q: d.drama_code, status: "", tier: "", warning: false, rectify: false, blocked: false, ai_only: false });
      window.location.hash = "#/compliance";
    });
    document.getElementById("deleteDramaBtn").addEventListener("click", () => {
      if (!confirm(`确认删除短剧《${d.title}》？历史变更快照将保留在变更审计中心。`)) return;
      S.deleteDrama(d.id);
      showFlash(`已删除短剧《${d.title}》，原剧号变更快照已留存在审计中心`);
      window.location.hash = "#/dramas";
    });
    document.getElementById("addScheduleForm").addEventListener("submit", (e) => {
      e.preventDefault();
      try {
        const fd = Object.fromEntries(new FormData(e.target).entries());
        S.createSchedule(d.id, fd);
        showFlash(`已登记 Day ${fd.shoot_day} 拍摄通告`);
        renderDramaDetail(root, d.id);
      } catch (err) { showFlash(err.message, "error"); }
    });
    budForm.addEventListener("submit", (e) => {
      e.preventDefault();
      try {
        const fd = Object.fromEntries(new FormData(e.target).entries());
        S.createBudgetEntry(d.id, fd);
        showFlash(`已入账「${fd.category}」实支 ${Number(fd.actual_amount).toFixed(2)} 万元，已同步重算看板与分级`);
        renderDramaDetail(root, d.id);
      } catch (err) { showFlash(err.message, "error"); }
    });
    document.getElementById("addRevenueForm").addEventListener("submit", (e) => {
      e.preventDefault();
      try {
        const fd = Object.fromEntries(new FormData(e.target).entries());
        S.createRevenueEntry(d.id, fd);
        showFlash(`已登记 ${fd.settlement_month}「${fd.channel_type}」${Number(fd.amount).toFixed(2)} 万元，已重算总分账与净 ROI`);
        renderDramaDetail(root, d.id);
      } catch (err) { showFlash(err.message, "error"); }
    });
    root.querySelectorAll("[data-sch-status]").forEach((sel) => sel.addEventListener("change", () => {
      S.updateScheduleStatus(sel.dataset.schStatus, sel.value);
      showFlash(`已更新通告状态为「${sel.value}」`);
      renderDramaDetail(root, d.id);
    }));
    root.querySelectorAll("[data-del-sch]").forEach((btn) => btn.addEventListener("click", () => {
      S.deleteSchedule(btn.dataset.delSch);
      showFlash("已删除拍摄通告");
      renderDramaDetail(root, d.id);
    }));
    root.querySelectorAll("[data-del-bud]").forEach((btn) => btn.addEventListener("click", () => {
      S.deleteBudgetEntry(btn.dataset.delBud);
      showFlash("已撤销该笔成本流水");
      renderDramaDetail(root, d.id);
    }));
    root.querySelectorAll("[data-toggle-rev]").forEach((btn) => btn.addEventListener("click", () => {
      const updated = S.toggleRevenueStatus(btn.dataset.toggleRev);
      showFlash(`回款状态已切换为「${updated.status}」`);
      renderDramaDetail(root, d.id);
    }));
    root.querySelectorAll("[data-del-rev]").forEach((btn) => btn.addEventListener("click", () => {
      S.deleteRevenueEntry(btn.dataset.delRev);
      showFlash("已撤销该笔回款并重新核算总分账与净 ROI");
      renderDramaDetail(root, d.id);
    }));
  }

  /* ---------------- 页面 4：立项/编辑（含立项监管分级预判） ---------------- */

  function renderDramaForm(root, editingId = null) {
    C.disposeAll();
    updateNavHighlight("dramas");
    const studios = S.listStudios();
    const editing = editingId ? S.getDrama(editingId) : null;
    const hasRevenueEntries = editing ? editing.revenue_entries.length > 0 : false;
    const init = editing || {
      drama_code: `HG-2026-${String(S.getAllDramas().length + 1).padStart(2, "0")}`,
      title: "", genre: "甜宠", channel: "女频", episodes: 80, min_episode_seconds: 90,
      has_ai_content: false, is_special: false, stage: "筹备立项",
      start_date: todayIso(), release_date: "", budget_planned: 55.0,
      hongguo_heat: 0, favorites_count: 0, revenue_actual: 0,
      studio_id: studios[0]?.id || 1, logline: "", cover_palette: "cinnabar",
    };

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">${editing ? `编辑短剧档案：${esc(editing.title)}` : "立项新建红果微短剧"}</h1>
          <p class="page-desc">录入剧目档案、时长与 AI 声明；输入预算实时预判监管分级，右侧同步预览 9:16 打板封面。</p>
        </div>
        <a class="btn btn-secondary btn-sm" href="${editing ? `#/dramas/${editing.id}` : "#/dramas"}">返回上一页</a>
      </div>
      <div class="form-workbench">
        <form id="dramaEditorForm" class="panel">
          <div class="form-grid">
            <div class="form-field"><label class="form-label">剧目编号（唯一） *</label><input class="input mono" name="drama_code" value="${esc(init.drama_code)}" required /></div>
            <div class="form-field"><label class="form-label">短剧名称 *</label><input class="input" name="title" value="${esc(init.title)}" placeholder="请输入红果微短剧名称" required /></div>
            <div class="form-field"><label class="form-label">题材赛道 *</label><select class="select" name="genre">${S.GENRES.map((g) => `<option value="${g}" ${init.genre === g ? "selected" : ""}>${g}</option>`).join("")}</select></div>
            <div class="form-field"><label class="form-label">受众频向 *</label><select class="select" name="channel">${S.CHANNELS.map((c) => `<option value="${c}" ${init.channel === c ? "selected" : ""}>${c}</option>`).join("")}</select></div>
            <div class="form-field"><label class="form-label">承制厂牌 *</label><select class="select" name="studio_id">${studios.map((st) => `<option value="${st.id}" ${Number(init.studio_id) === st.id ? "selected" : ""}>${esc(st.name)}（${st.tier}级）</option>`).join("")}</select></div>
            <div class="form-field"><label class="form-label">当前制片阶段 *</label><select class="select" name="stage">${S.STAGES.map((st) => `<option value="${st}" ${init.stage === st ? "selected" : ""}>${st}</option>`).join("")}</select></div>
            <div class="form-field"><label class="form-label">总集数（10~200 集） *</label><input class="input mono" type="number" min="10" max="200" name="episodes" value="${init.episodes}" required /></div>
            <div class="form-field"><label class="form-label">单集最短时长（秒，≥60 秒合规） *</label><input class="input mono" type="number" min="15" max="600" name="min_episode_seconds" value="${init.min_episode_seconds}" required /></div>
            <div class="form-field"><label class="form-label">核定总预算（万元） *</label><input class="input mono" type="number" step="0.01" min="1" name="budget_planned" value="${init.budget_planned}" required /></div>
            <div class="form-field"><label class="form-label">监管题材属性</label><select class="select" name="is_special"><option value="0" ${!init.is_special ? "selected" : ""}>一般题材（按 100/300 万分级）</option><option value="1" ${init.is_special ? "selected" : ""}>特殊题材（直接列入一类重点）</option></select><small role="status" id="tierPreview" class="form-hint"></small></div>
            <div class="form-field"><label class="form-label">AI 内容声明（12 月 1 日新规）</label><select class="select" name="has_ai_content"><option value="0" ${!init.has_ai_content ? "selected" : ""}>不含 AI 生成内容</option><option value="1" ${init.has_ai_content ? "selected" : ""}>包含 AI 生成内容（需附制作证明）</option></select></div>
            <div class="form-field"><label class="form-label">开机日期 *</label><input class="input mono" type="date" name="start_date" value="${esc(init.start_date)}" required /></div>
            <div class="form-field"><label class="form-label">红果上线日期</label><input class="input mono" type="date" name="release_date" value="${esc(init.release_date || "")}" /></div>
            <div class="form-field"><label class="form-label">红果峰值热度（万）</label><input class="input mono" type="number" min="0" name="hongguo_heat" value="${init.hongguo_heat}" /></div>
            <div class="form-field"><label class="form-label">追剧收藏数（万）</label><input class="input mono" type="number" min="0" name="favorites_count" value="${init.favorites_count}" /></div>
            <div class="form-field"><label class="form-label">累计分账收入（万元）${hasRevenueEntries ? "（由回款流水自动汇总）" : ""}</label><input class="input mono" type="number" step="0.01" min="0" name="revenue_actual" value="${init.revenue_actual}" ${hasRevenueEntries ? "readonly" : ""} /></div>
            <div class="form-field"><label class="form-label">打板封面色阶</label><select class="select" name="cover_palette">
              <option value="cinnabar" ${init.cover_palette === "cinnabar" ? "selected" : ""}>红果朱砂（Cinnabar）</option>
              <option value="ink" ${init.cover_palette === "ink" ? "selected" : ""}>审片黛墨（Ink）</option>
              <option value="amber" ${init.cover_palette === "amber" ? "selected" : ""}>年代琥珀（Amber）</option>
              <option value="jade" ${init.cover_palette === "jade" ? "selected" : ""}>青瓷松石（Jade）</option>
              <option value="ochre" ${init.cover_palette === "ochre" ? "selected" : ""}>暖陶赭石（Ochre）</option>
              <option value="slate" ${init.cover_palette === "slate" ? "selected" : ""}>暗石银灰（Slate）</option>
            </select></div>
            <div class="form-field is-full"><label class="form-label">一句话核心看点</label><textarea class="textarea" name="logline" rows="3">${esc(init.logline)}</textarea></div>
          </div>
          <div style="display:flex;justify-content:flex-end;gap:12px;margin-top:22px;padding-top:18px;border-top:1px solid var(--border-hairline);">
            <a class="btn btn-secondary" href="${editing ? `#/dramas/${editing.id}` : "#/dramas"}">取消</a>
            <button class="btn btn-primary" type="submit">${editing ? "保存档案修改" : "保存立项"}</button>
          </div>
        </form>
        <aside class="panel" style="position:sticky;top:84px;">
          <div class="panel-header" style="margin-bottom:14px;"><h2 class="panel-title" style="font-size:16px;">9:16 打板封面实时预览</h2><span class="panel-meta">随输入即时更新</span></div>
          <div id="liveCoverBox" style="border-radius:10px;overflow:hidden;border:1px solid var(--border-strong);box-shadow:var(--shadow-poster);"></div>
        </aside>
      </div>`;

    const form = document.getElementById("dramaEditorForm");
    const pvBox = document.getElementById("liveCoverBox");
    const tierEl = document.getElementById("tierPreview");
    const syncPv = () => {
      const fd = Object.fromEntries(new FormData(form).entries());
      const budInp = form.elements.budget_planned;
      if (tierEl) {
        tierEl.textContent = budInp.validity.valid
          ? `预计立项监管层级：${tierShort(Math.round(budInp.valueAsNumber * 100), fd.is_special === "1")}（一般题材以 100 万、300 万为分界）`
          : "请填写有效预算以预判立项层级。";
      }
      pvBox.innerHTML = renderSlateSvg({
        id: editing ? editing.id : 0,
        drama_code: (fd.drama_code || "HG-2026-XX").toUpperCase(),
        title: fd.title || "未命名红果微短剧",
        genre: fd.genre || "甜宠",
        channel: fd.channel || "女频",
        episodes: fd.episodes || 80,
        stage: fd.stage || "筹备立项",
        hongguo_heat: Number(fd.hongguo_heat || 0),
        cover_palette: fd.cover_palette || "cinnabar",
      });
    };
    form.addEventListener("input", syncPv);
    form.addEventListener("change", syncPv);
    syncPv();

    form.addEventListener("submit", (e) => {
      e.preventDefault();
      try {
        const fd = Object.fromEntries(new FormData(form).entries());
        const saved = editing ? S.updateDrama(editing.id, fd) : S.createDrama(fd);
        showFlash(editing ? `已更新档案：《${saved.title}》` : `已保存立项：《${saved.title}》`);
        window.location.hash = `#/dramas/${saved.id}`;
      } catch (err) { showFlash(err.message, "error"); }
    });
  }

  /* ---------------- 页面 8：合规审核工作台 ---------------- */

  function renderCompliance(root) {
    C.disposeAll();
    updateNavHighlight("compliance");
    const { items, summary, alerts, blocked_alerts } = S.listCompliance(complianceFilter);

    root.innerHTML = `
      <div class="page-header audit-heading">
        <div>
          <h1 class="page-title">合规审核</h1>
          <p class="page-desc">真人微短剧按核定预算与累计实支中的较高金额分级，特殊题材直接列入一类；同步校验 12 月 1 日时长与 AI 证明新规。</p>
        </div>
        <div class="action-row">
          <a class="btn btn-ghost btn-sm" href="#/audit-logs">变更审计中心</a>
          <a class="btn btn-ghost btn-sm" href="#/analytics">查看厂牌分布</a>
          <button type="button" class="btn btn-secondary btn-sm" id="exportCompCsv">导出合规 CSV</button>
        </div>
      </div>

      <section class="kpi-ledger audit-kpis">
        <div class="kpi-cell"><div class="kpi-label">合规通过率</div><div class="kpi-value">${summary.pass_rate.toFixed(1)}%</div><div class="kpi-sub">${summary.approved} 部通过 / 全库 ${summary.total} 部</div></div>
        <div class="kpi-cell"><div class="kpi-label">12 月 1 日新规提审就绪率</div><div class="kpi-value">${summary.ready_rate.toFixed(1)}%</div><div class="kpi-sub">不足 60 秒 ${summary.duration_failed} 部，AI 缺证 ${summary.ai_missing_proof} 部</div></div>
        <div class="kpi-cell"><div class="kpi-label">100 万越线提级预警</div><div class="kpi-value ${summary.escalated_100 ? "is-accent" : ""}">${summary.escalated_100}</div><div class="kpi-sub">三类立项 · 实支 ≥ 100 万</div></div>
        <div class="kpi-cell"><div class="kpi-label">4 项专项整治全检达标率</div><div class="kpi-value">${summary.all_checked_rate.toFixed(1)}%</div><div class="kpi-sub">${summary.all_checked} 部达标 · ${summary.total - summary.all_checked} 部未达标</div></div>
      </section>

      ${alerts.length || blocked_alerts.length ? `
      <aside class="audit-alert">
        <div>
          <strong>越线提级预警 · ${alerts.length} 部</strong>
          <div class="kpi-sub">全库 ${summary.ready} 部就绪，${summary.rectify} 部需整改，${summary.blocked} 部存在提审阻断。</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          ${alerts.slice(0, 1).map((r) => `<button type="button" class="btn btn-danger-outline btn-sm" data-open-audit="${r.drama_id}">${esc(r.drama_title)} · ${r.actual_cost.toFixed(2)} 万 →</button>`).join("")}
          <button type="button" class="btn btn-secondary btn-sm" id="quickBlockedBtn">查看提审阻断 ${summary.blocked} 部</button>
        </div>
      </aside>` : ""}

      <div class="panel-header">
        <h2 class="panel-title">合规台账 <span class="panel-meta">共 ${items.length} 部</span></h2>
        <span class="panel-meta">一般题材　不足 100 万平台自审 · 100 万起省局审核 · 300 万起重点提级</span>
      </div>

      <div class="filter-bar audit-filters">
        <input class="input filter-search" type="search" id="cQ" value="${esc(complianceFilter.q)}" placeholder="剧名、剧目编号、备案号或责任人" />
        <select class="select" id="cStatus"><option value="">全部审核状态</option>${S.AUDIT_STATUSES.map((st) => `<option value="${st}" ${complianceFilter.status === st ? "selected" : ""}>${st}</option>`).join("")}</select>
        <select class="select" id="cTier"><option value="">全部监管层级</option>${S.REGULATORY_TIERS.map((t) => `<option value="${t}" ${complianceFilter.tier === t ? "selected" : ""}>${t}</option>`).join("")}</select>
        <label><input type="checkbox" id="cWarn" ${complianceFilter.warning ? "checked" : ""}>仅看越线</label>
        <label><input type="checkbox" id="cRect" ${complianceFilter.rectify ? "checked" : ""}>仅看整改</label>
        <label><input type="checkbox" id="cBlock" ${complianceFilter.blocked ? "checked" : ""}>仅看提审阻断</label>
        <label><input type="checkbox" id="cAi" ${complianceFilter.ai_only ? "checked" : ""}>仅看 AI 剧</label>
        <button type="button" class="btn btn-ghost btn-sm" id="cReset">重置</button>
      </div>

      <div class="ledger-table-wrap"><table class="ledger-table audit-table">
        <thead><tr>
          <th>剧目 / 编号</th><th>备案号 / 责任人</th><th>立项分级 / 预算</th><th>当前分级 / 实支</th>
          <th>专项核验<span class="audit-key">低俗 · 长者 · 未成年 · 沉迷</span></th><th>单集 / AI 证明</th><th>审核状态</th><th>操作</th>
        </tr></thead>
        <tbody>
          ${items.length ? items.map((r) => `
            <tr>
              <td><a href="#/dramas/${r.drama_id}">${esc(r.drama_title)}</a><small class="mono">${esc(r.drama_code)}${r.is_special ? " · 特殊题材" : ""}</small></td>
              <td><span class="mono">${esc(r.filing_code)}</span><small>${esc(r.reviewer)}</small></td>
              <td>${esc(r.planned_tier)}<small class="mono">${r.budget_planned.toFixed(2)} 万</small></td>
              <td class="${r.tier_escalation_warning ? "text-accent" : ""}">${esc(r.current_tier)}<small class="mono">${r.actual_cost.toFixed(2)} 万${r.tier_escalation_warning ? ' <strong class="text-accent">↑ 提级</strong>' : ""}</small></td>
              <td>${renderChecksPills(r)}</td>
              <td><span class="${r.min_episode_seconds < 60 ? "text-accent" : ""}">${r.min_episode_seconds} 秒</span><small>${r.has_ai_content ? `AI 证明 ${r.ai_proof_done}/4` : "非 AI 豁免"}</small></td>
              <td><span class="badge ${auditBadgeClass(r.audit_status)}"><span class="badge-dot"></span>${esc(r.audit_status)}</span>${r.is_submission_blocked ? `<small class="text-accent">提审阻断</small>` : `<small class="text-positive">提审就绪</small>`}</td>
              <td><button type="button" class="btn btn-secondary btn-sm" data-open-audit="${r.drama_id}">编辑审核</button></td>
            </tr>`).join("") : `<tr><td colspan="8" style="text-align:center;padding:32px;" class="text-muted">暂无符合条件的剧目。</td></tr>`}
        </tbody>
      </table></div>

      <dialog class="modal-dialog audit-dialog" id="auditDialog">
        <form id="auditEditForm">
          <input type="hidden" name="drama_id" />
          <div class="panel-header">
            <h2 class="panel-title" id="auditTitle">编辑合规档案</h2>
            <button type="button" class="btn btn-ghost" id="closeAuditBtn" aria-label="关闭弹窗">✕</button>
          </div>
          <p class="text-accent" id="auditWarning"></p>
          <div class="form-grid">
            <label class="form-field is-full"><span class="form-label">备案号 / 平台上线编号</span><input class="input" name="filing_code" required maxlength="48" /></label>
            <label class="form-field"><span class="form-label">审核状态</span><select class="select" name="audit_status" required>${S.AUDIT_STATUSES.map((st) => `<option value="${st}">${st}</option>`).join("")}</select></label>
            <label class="form-field"><span class="form-label">审核责任人</span><input class="input" name="reviewer" maxlength="60" required /></label>
            <fieldset class="form-field is-full">
              <legend class="form-label">专项核验 · 勾选表示达标</legend>
              ${Object.entries(S.AUDIT_CHECKS).map(([k, label]) => `<label><input type="checkbox" name="${k}" value="1"> ${esc(label)}</label>`).join("")}
            </fieldset>
            <p id="aiExemptNote" class="form-field is-full kpi-sub">本剧未声明 AI 内容，无需提交 AI 证明</p>
            <fieldset id="aiProofBox" class="form-field is-full">
              <legend class="form-label">AI 制作证明 · 含 AI 生成内容时须全部核验</legend>
              ${Object.entries(S.AI_PROOFS).map(([k, label]) => `<label><input type="checkbox" name="${k}" value="1"> ${esc(label)}</label>`).join("")}
              <label class="form-field"><span class="form-label">AI 证明材料归档编号或说明</span><input class="input" name="ai_proof_ref" maxlength="80" /></label>
            </fieldset>
            <label class="form-field is-full"><span class="form-label">审查意见 / 整改要求</span><textarea class="textarea" rows="3" name="review_notes"></textarea></label>
          </div>
          <div class="audit-actions">
            <button type="button" class="btn btn-ghost" id="cancelAuditBtn">取消</button>
            <button type="submit" class="btn btn-primary">保存审核</button>
          </div>
        </form>
      </dialog>`;

    const sync = () => {
      complianceFilter.q = document.getElementById("cQ").value;
      complianceFilter.status = document.getElementById("cStatus").value;
      complianceFilter.tier = document.getElementById("cTier").value;
      complianceFilter.warning = document.getElementById("cWarn").checked;
      complianceFilter.rectify = document.getElementById("cRect").checked;
      complianceFilter.blocked = document.getElementById("cBlock").checked;
      complianceFilter.ai_only = document.getElementById("cAi").checked;
      renderCompliance(root);
    };
    ["cStatus", "cTier", "cWarn", "cRect", "cBlock", "cAi"].forEach((id) => document.getElementById(id).addEventListener("change", sync));
    document.getElementById("cQ").addEventListener("keydown", (e) => { if (e.key === "Enter") sync(); });
    document.getElementById("cQ").addEventListener("search", sync);
    document.getElementById("cReset").addEventListener("click", () => {
      Object.assign(complianceFilter, { q: "", status: "", tier: "", warning: false, rectify: false, blocked: false, ai_only: false });
      renderCompliance(root);
    });
    const qb = document.getElementById("quickBlockedBtn");
    if (qb) qb.addEventListener("click", () => {
      Object.assign(complianceFilter, { q: "", status: "", tier: "", warning: false, rectify: false, blocked: true, ai_only: false });
      renderCompliance(root);
    });
    document.getElementById("exportCompCsv").addEventListener("click", () => {
      S.exportComplianceCsv(items);
      showFlash(`已导出 ${items.length} 条合规审核台账 CSV`);
    });

    const dialog = document.getElementById("auditDialog");
    const form = document.getElementById("auditEditForm");
    const openAudit = (dramaId) => {
      const d = S.getDrama(dramaId);
      if (!d) return;
      const r = d.compliance;
      form.elements.drama_id.value = r.drama_id;
      form.elements.filing_code.value = r.filing_code;
      form.elements.audit_status.value = r.audit_status;
      form.elements.reviewer.value = r.reviewer;
      form.elements.review_notes.value = r.review_notes || "";
      form.elements.ai_proof_ref.value = r.ai_proof_ref || "";
      Object.keys(S.AUDIT_CHECKS).forEach((k) => { form.elements[k].checked = !!r[k]; });
      Object.keys(S.AI_PROOFS).forEach((k) => { form.elements[k].checked = !!r[k]; });
      document.getElementById("auditTitle").textContent = `${r.drama_title}（${r.drama_code}）`;
      document.getElementById("auditWarning").textContent = r.tier_escalation_warning ? r.tier_escalation_message : (r.is_submission_blocked ? `提审阻断：${r.blocked_reasons.join("；")}` : "");
      document.getElementById("aiExemptNote").hidden = !!r.has_ai_content;
      document.getElementById("aiProofBox").hidden = !r.has_ai_content;
      dialog.showModal();
    };
    root.querySelectorAll("[data-open-audit]").forEach((btn) => btn.addEventListener("click", () => openAudit(btn.dataset.openAudit)));
    document.getElementById("closeAuditBtn").addEventListener("click", () => dialog.close());
    document.getElementById("cancelAuditBtn").addEventListener("click", () => dialog.close());
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      try {
        const fd = Object.fromEntries(new FormData(form).entries());
        Object.keys(S.AUDIT_CHECKS).forEach((k) => { fd[k] = form.elements[k].checked ? "1" : "0"; });
        Object.keys(S.AI_PROOFS).forEach((k) => { fd[k] = form.elements[k].checked ? "1" : "0"; });
        const updated = S.updateCompliance(fd.drama_id, fd);
        dialog.close();
        showFlash(`已更新《${updated.drama_title}》合规档案，当前状态为「${updated.audit_status}」`);
        renderCompliance(root);
      } catch (err) { showFlash(err.message, "error"); }
    });
  }

  /* ---------------- 页面 10：变更审计中心（Stage 4） ---------------- */

  function renderAuditLogs(root) {
    C.disposeAll();
    updateNavHighlight("compliance");
    const summary = S.getAuditSummary();
    const res = S.listAuditLogs({ ...auditFilter, per_page: 20 });

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">变更审计中心</h1>
          <p class="page-desc">按剧号追溯每一次变更。剧目移除后，原剧号、剧名和经办记录仍以快照留存可查。</p>
        </div>
        <div class="action-row">
          <button type="button" class="btn btn-secondary btn-sm" id="exportAuditCsvBtn">导出审计 CSV</button>
        </div>
      </div>

      <div class="readiness-strip" aria-label="全库审计汇总">
        <strong>全库事件 ${summary.total} 条</strong>
        <span>高优先级越线 <b>${summary.priority}</b> 条</span>
        <span>已删剧目留存快照 <b>${summary.deleted}</b> 条</span>
        <span>覆盖实体 <b>${summary.entities}</b> 类</span>
      </div>

      <div class="filter-bar">
        <select class="select" id="alEntity"><option value="">全部对象</option>${Object.entries(S.ENTITY_LABELS).map(([k, v]) => `<option value="${k}" ${auditFilter.entity_type === k ? "selected" : ""}>${v}</option>`).join("")}</select>
        <select class="select" id="alAction"><option value="">全部动作</option>${Object.entries(S.ACTION_LABELS).map(([k, v]) => `<option value="${k}" ${auditFilter.action === k ? "selected" : ""}>${v}</option>`).join("")}</select>
        <input class="input filter-search" type="search" id="alQ" value="${esc(auditFilter.q)}" placeholder="剧号、剧名、经办人或摘要" />
        <button type="button" class="btn btn-ghost btn-sm" id="alReset">重置</button>
      </div>

      <section class="event-ledger">
        <div class="panel-header">
          <h2 class="panel-title">变更记录 <span class="panel-meta">共 ${res.total} 条</span></h2>
          <span class="panel-meta">时间倒序（UTC）　${res.page} / ${res.pages} 页</span>
        </div>
        ${res.data.length ? `<ol class="audit-timeline">${res.data.map((log) => `
          <li>
            <time datetime="${esc(log.created_at)}Z">${esc(String(log.created_at).slice(0, 16).replace("T", " "))}</time>
            <div>${esc(S.ENTITY_LABELS[log.entity_type] || log.entity_type)} / ${esc(S.ACTION_LABELS[log.action] || log.action)}<br><span class="text-muted">${esc(log.actor)}</span></div>
            <div>
              ${log.drama_id ? `<a href="#/dramas/${log.drama_id}">${esc(log.drama_title)}</a>` : log.drama_code ? esc(log.drama_title) : "厂牌档案"}
              <div class="mono text-muted">${esc(log.drama_code || "")}</div>
            </div>
            <div>
              ${log.action === "tier_escalated" ? `<strong class="badge badge-accent">【高优先级】越线提级</strong>` : ""}
              ${log.drama_code && !log.drama_id ? `<strong class="badge badge-warning">剧目已删 · 快照留存</strong>` : ""}
              <div>${esc(log.action === "tier_escalated" ? String(log.summary || "").replace("【高优先级】", "") : log.summary)}</div>
            </div>
          </li>`).join("")}</ol>` : `<p class="page-desc">未找到匹配的变更记录。</p>`}
      </section>

      ${res.pages > 1 ? `<nav class="pagination">${Array.from({ length: res.pages }, (_, i) => i + 1).map((p) => `<button type="button" class="page-pill ${p === res.page ? "is-active" : ""}" data-al-page="${p}">${p}</button>`).join("")}</nav>` : ""}`;

    const sync = () => {
      auditFilter.entity_type = document.getElementById("alEntity").value;
      auditFilter.action = document.getElementById("alAction").value;
      auditFilter.q = document.getElementById("alQ").value;
      auditFilter.page = 1;
      renderAuditLogs(root);
    };
    ["alEntity", "alAction"].forEach((id) => document.getElementById(id).addEventListener("change", sync));
    document.getElementById("alQ").addEventListener("keydown", (e) => { if (e.key === "Enter") sync(); });
    document.getElementById("alQ").addEventListener("search", sync);
    document.getElementById("alReset").addEventListener("click", () => {
      Object.assign(auditFilter, { entity_type: "", action: "", q: "", page: 1 });
      renderAuditLogs(root);
    });
    document.getElementById("exportAuditCsvBtn").addEventListener("click", () => {
      const allFiltered = S.listAuditLogs({ ...auditFilter, per_page: null }).data;
      S.exportAuditLogsCsv(allFiltered);
      showFlash(`已导出 ${allFiltered.length} 条审计记录 CSV（含公式注入防护）`);
    });
    root.querySelectorAll("[data-al-page]").forEach((btn) => btn.addEventListener("click", () => {
      auditFilter.page = Number(btn.dataset.alPage);
      renderAuditLogs(root);
    }));
  }

  /* ---------------- 页面 9：全局分账回款台账 ---------------- */

  function renderRevenues(root) {
    C.disposeAll();
    updateNavHighlight("revenues");
    const { items, summary, global_summary: gsum } = S.listRevenues(revenueFilter);
    const dramas = S.getAllDramas();

    root.innerHTML = `
      <div class="page-header revenue-heading">
        <div>
          <h1 class="page-title">分账回款</h1>
          <p class="page-desc">已到账与对账中款项均计入分账。点击流水状态可确认到账或转回对账，增删即时重算全站净 ROI。</p>
        </div>
        <div class="action-row">
          <a class="btn btn-ghost btn-sm" href="#/analytics">查看月度现金流</a>
          <button type="button" class="btn btn-secondary btn-sm" id="exportRevCsv">导出回款 CSV</button>
        </div>
      </div>

      <section class="kpi-ledger" style="margin-bottom:20px;">
        <div class="kpi-cell"><div class="kpi-label">全库累计分账（万元）</div><div class="kpi-value">${gsum.total_revenue.toFixed(2)}</div></div>
        <div class="kpi-cell"><div class="kpi-label">已到账（万元）</div><div class="kpi-value text-positive">${gsum.revenue_received.toFixed(2)}</div></div>
        <div class="kpi-cell"><div class="kpi-label">对账中（万元）</div><div class="kpi-value text-warning">${gsum.revenue_reconciling.toFixed(2)}</div></div>
        <div class="kpi-cell"><div class="kpi-label">全库回款笔数 / 综合净 ROI</div><div class="kpi-value">${gsum.count} <span class="text-muted" style="font-size:16px;">/ ${gsum.net_roi.toFixed(2)}x</span></div></div>
      </section>

      <section class="panel" style="margin-bottom:22px;">
        <div class="panel-header" style="margin-bottom:14px;"><h2 class="panel-title" style="font-size:17px;">快捷登记回款</h2><span class="panel-meta">登记后同步更新对应短剧总分账与看板</span></div>
        <form id="globalAddRev" class="form-grid" style="grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;">
          <select class="select" name="drama_id" required><option value="">选择回款所属短剧 *</option>${dramas.map((d) => `<option value="${d.id}">${esc(d.drama_code)} · ${esc(d.title)}</option>`).join("")}</select>
          <input class="input mono" type="month" name="settlement_month" value="${currentMonthIso()}" required />
          <select class="select" name="channel_type">${S.REVENUE_CHANNELS.map((c) => `<option value="${c}">${c}</option>`).join("")}</select>
          <input class="input mono" type="number" step="0.01" min="0.01" name="amount" placeholder="金额（万元）*" required />
          <select class="select" name="status">${S.REVENUE_STATUSES.map((st) => `<option value="${st}">${st}</option>`).join("")}</select>
          <input class="input mono" type="date" name="settled_date" value="${todayIso()}" required />
          <input class="input" type="text" name="handler" placeholder="经办人 *" required />
          <div style="display:flex;gap:8px;"><input class="input" type="text" name="voucher_note" placeholder="凭证备注" /><button class="btn btn-primary btn-sm" type="submit" style="white-space:nowrap;">登记回款</button></div>
        </form>
      </section>

      <div class="panel-header">
        <h2 class="panel-title">回款台账 <span class="panel-meta">共 ${summary.count} 笔</span></h2>
        <span class="panel-meta">当前合计 <strong class="mono">${summary.total_revenue.toFixed(2)}</strong> 万元</span>
      </div>

      <div class="filter-bar">
        <input class="input filter-search" type="search" id="rQ" value="${esc(revenueFilter.q)}" placeholder="剧名、编号、经办人或凭证号" />
        <select class="select" id="rStatus"><option value="">全部回款状态</option>${S.REVENUE_STATUSES.map((st) => `<option value="${st}" ${revenueFilter.status === st ? "selected" : ""}>${st}</option>`).join("")}</select>
        <select class="select" id="rChan"><option value="">全部分账类型</option>${S.REVENUE_CHANNELS.map((c) => `<option value="${c}" ${revenueFilter.channel_type === c ? "selected" : ""}>${c}</option>`).join("")}</select>
        <select class="select" id="rDrama"><option value="">全部剧目</option>${dramas.map((d) => `<option value="${d.id}" ${String(revenueFilter.drama_id) === String(d.id) ? "selected" : ""}>${esc(d.drama_code)} · ${esc(d.title)}</option>`).join("")}</select>
        <button type="button" class="btn btn-ghost btn-sm" id="rReset">重置</button>
      </div>

      <div class="ledger-table-wrap"><table class="ledger-table">
        <thead><tr><th>账期 / 日期</th><th>所属短剧</th><th>分账类型</th><th class="num-right">金额（万元）</th><th>凭证 / 经办人</th><th>回款状态</th><th>操作</th></tr></thead>
        <tbody>
          ${items.length ? items.map((r) => `
            <tr>
              <td class="mono" style="white-space:nowrap;"><div>${esc(r.settlement_month)}</div><div class="text-muted" style="font-size:12px;">${esc(r.settled_date)}</div></td>
              <td><a href="#/dramas/${r.drama_id}" style="font-weight:600;">${esc(r.drama_title)}</a><div class="mono text-muted" style="font-size:11.5px;">${esc(r.drama_code)}</div></td>
              <td>${esc(r.channel_type)}</td>
              <td class="num-right mono" style="font-weight:600;">${Number(r.amount).toFixed(2)}</td>
              <td><div>${esc(r.voucher_note || "分账结算单")}</div><div class="text-muted" style="font-size:12px;">${esc(r.handler)}</div></td>
              <td><button type="button" class="badge ${r.status === "已到账" ? "badge-positive" : "badge-warning"}" style="cursor:pointer;border:none;" data-g-rev-toggle="${r.id}"><span class="badge-dot"></span>${esc(r.status)} ⇄</button></td>
              <td><button type="button" class="btn btn-ghost btn-sm text-accent" data-g-rev-del="${r.id}">撤销</button></td>
            </tr>`).join("") : `<tr><td colspan="7" style="text-align:center;padding:32px;" class="text-muted">当前筛选条件下暂无回款记录。</td></tr>`}
        </tbody>
      </table></div>`;

    document.getElementById("globalAddRev").addEventListener("submit", (e) => {
      e.preventDefault();
      try {
        const fd = Object.fromEntries(new FormData(e.target).entries());
        S.createRevenueEntry(fd.drama_id, fd);
        showFlash(`已登记 ${fd.settlement_month}「${fd.channel_type}」${Number(fd.amount).toFixed(2)} 万元`);
        renderRevenues(root);
      } catch (err) { showFlash(err.message, "error"); }
    });
    const sync = () => {
      revenueFilter.q = document.getElementById("rQ").value;
      revenueFilter.status = document.getElementById("rStatus").value;
      revenueFilter.channel_type = document.getElementById("rChan").value;
      revenueFilter.drama_id = document.getElementById("rDrama").value;
      renderRevenues(root);
    };
    ["rStatus", "rChan", "rDrama"].forEach((id) => document.getElementById(id).addEventListener("change", sync));
    document.getElementById("rQ").addEventListener("keydown", (e) => { if (e.key === "Enter") sync(); });
    document.getElementById("rQ").addEventListener("search", sync);
    document.getElementById("rReset").addEventListener("click", () => {
      Object.assign(revenueFilter, { q: "", status: "", channel_type: "", drama_id: "" });
      renderRevenues(root);
    });
    document.getElementById("exportRevCsv").addEventListener("click", () => {
      S.exportRevenuesCsv(items);
      showFlash(`已导出 ${items.length} 笔回款流水 CSV`);
    });
    root.querySelectorAll("[data-g-rev-toggle]").forEach((btn) => btn.addEventListener("click", () => {
      const u = S.toggleRevenueStatus(btn.dataset.gRevToggle);
      showFlash(`回款状态已切换为「${u.status}」`);
      renderRevenues(root);
    }));
    root.querySelectorAll("[data-g-rev-del]").forEach((btn) => btn.addEventListener("click", () => {
      S.deleteRevenueEntry(btn.dataset.gRevDel);
      showFlash("已撤销该笔回款并同步重算总分账与净 ROI");
      renderRevenues(root);
    }));
  }

  /* ---------------- 页面 5：七图数据洞察（含 7 图 2× PNG 导出） ---------------- */

  function renderAnalytics(root) {
    updateNavHighlight("analytics");
    const data = S.getDashboardAnalytics(analyticsFilter);
    const sm = data.summary;
    const rd = data.readiness_summary;
    const sc = data.compliance_distribution.status_counts;

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">红果制片与分账数据洞察</h1>
          <p class="page-desc">七图联读制作投入、合规分级与回款现金流；每张图表均支持一键导出 2× 高清 PNG。</p>
        </div>
        <a class="btn btn-secondary btn-sm" href="#/revenues">查看回款台账</a>
      </div>

      <div class="filter-bar">
        <select class="select" id="aGenre"><option value="">全部题材赛道</option>${S.GENRES.map((g) => `<option value="${g}" ${analyticsFilter.genre === g ? "selected" : ""}>${g}</option>`).join("")}</select>
        <select class="select" id="aChannel"><option value="">全部受众频向</option>${S.CHANNELS.map((c) => `<option value="${c}" ${analyticsFilter.channel === c ? "selected" : ""}>${c}</option>`).join("")}</select>
        <select class="select" id="aStage"><option value="">全部制片阶段</option>${S.STAGES.map((s) => `<option value="${s}" ${analyticsFilter.stage === s ? "selected" : ""}>${s}</option>`).join("")}</select>
        <button type="button" class="btn btn-ghost btn-sm" id="aReset">恢复全库口径</button>
        <span class="badge badge-accent" style="margin-left:auto;">超支剧目 ${sm.over_budget_count} 部</span>
      </div>

      <section class="analytics-kpis">
        <div class="stat-tile"><div class="kpi-label">匹配剧目规模</div><div class="kpi-value">${sm.matched_count} 部</div></div>
        <div class="stat-tile"><div class="kpi-label">核定总预算</div><div class="kpi-value">${sm.total_planned.toFixed(1)} 万</div></div>
        <div class="stat-tile"><div class="kpi-label">累计实际支出</div><div class="kpi-value is-accent">${sm.total_actual.toFixed(1)} 万</div></div>
        <div class="stat-tile"><div class="kpi-label">红果累计分账</div><div class="kpi-value text-positive">${sm.total_revenue.toFixed(2)} 万</div></div>
        <div class="stat-tile"><div class="kpi-label">平均热度 / 净 ROI</div><div class="kpi-value" style="font-size:19px;">${sm.avg_heat.toLocaleString()} 万 <span class="text-muted">·</span> <span class="text-positive">${sm.avg_roi.toFixed(2)}x</span></div></div>
      </section>

      <div class="readiness-strip">
        <strong>12 月 1 日提审新规</strong>
        <span>单集 ≥ 60 秒 <b>${rd.duration_compliant}/${rd.total} 部</b></span>
        <span>含 AI ${rd.ai_count} 部，证明齐备 ${rd.ai_proof_complete} 部</span>
        <span>提审就绪率 <b>${rd.total ? rd.ready_rate.toFixed(1) + "%" : "—"}</b></span>
        <a href="#/compliance" id="jumpBlockedLink">排查全库阻断剧目</a>
      </div>

      <section class="charts-grid">
        <article class="chart-card span-7">
          <div class="panel-header"><h2 class="panel-title">剧目预算与实支</h2><span class="panel-meta">实支前十，点击柱体直达档案</span><button class="chart-export" type="button" data-export-chart="chartBudgetCompare">↓ 2× PNG</button></div>
          <p class="panel-meta budget-key">实际支出：<span class="text-accent">朱砂赤＝超支</span> · <span class="text-positive">青瓷绿＝控费达标</span></p>
          <div id="chartBudgetCompare" class="chart-box"></div>
        </article>
        <article class="chart-card span-5">
          <div class="panel-header"><h2 class="panel-title">六大制作费用科目构成</h2><span class="panel-meta">按实支计算</span><button class="chart-export" type="button" data-export-chart="chartCostDonut">↓ 2× PNG</button></div>
          <div id="chartCostDonut" class="chart-box"></div>
        </article>
        <article class="chart-card span-12">
          <div class="panel-header"><h2 class="panel-title">上线月分账收入与平均峰值热度</h2><span class="panel-meta">按上线月份汇总（含当月上线剧数）</span><button class="chart-export" type="button" data-export-chart="chartMonthlyTrend">↓ 2× PNG</button></div>
          <div id="chartMonthlyTrend" class="chart-box"></div>
        </article>
        <article class="chart-card span-7">
          <div class="panel-header"><h2 class="panel-title">制作投入 × 红果热度 × 净 ROI 气泡矩阵</h2><span class="panel-meta">虚线为样本均值四象限参考线，点击气泡下钻</span><button class="chart-export" type="button" data-export-chart="chartRoiScatter">↓ 2× PNG</button></div>
          <div id="chartRoiScatter" class="chart-box-tall"></div>
        </article>
        <article class="chart-card span-5">
          <div class="panel-header"><h2 class="panel-title">六大题材赛道五维能力画像</h2><span class="panel-meta">悬停聚焦单题材并查看真实业务均值</span><button class="chart-export" type="button" data-export-chart="chartGenreRadar">↓ 2× PNG</button></div>
          <div id="chartGenreRadar" class="chart-box-tall"></div>
        </article>
        <article class="chart-card span-12">
          <div class="panel-header"><h2 class="panel-title">承制厂牌平均净 ROI 与合规分级</h2><a class="btn btn-secondary btn-sm" href="#/compliance">合规审核 →</a><button class="chart-export" type="button" data-export-chart="chartCompliance">↓ 2× PNG</button></div>
          <div class="audit-meta">${S.AUDIT_STATUSES.map((st) => `<span>${st} ${sc[st] || 0} 部</span>`).join("")}</div>
          <p class="panel-meta">按有分账剧目的平均净 ROI 降序排列。条长表示剧数，越线剧单列，点击条形筛选该厂牌剧目。</p>
          <div id="chartCompliance" class="chart-box"></div>
        </article>
        <article class="chart-card span-12">
          <div class="panel-header"><h2 class="panel-title">月度结算账期现金流与四渠道分账结构</h2><span class="panel-meta">柱形为当月分账，折线为截至当月的累计回款率</span><button class="chart-export" type="button" data-export-chart="chartRevenueCashflow">↓ 2× PNG</button></div>
          <div id="chartRevenueCashflow" class="chart-box"></div>
        </article>
      </section>`;

    C.renderDashboard(data, (studioId) => {
      Object.assign(listState, { q: "", genre: "", channel: "", stage: "", studio_id: studioId, page: 1 });
      window.location.hash = "#/dramas";
    });
    lastRenderCtx = { type: "analytics" };

    root.querySelectorAll("[data-export-chart]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const title = btn.closest(".panel-header").querySelector("h2").textContent.trim();
        C.exportChartPng(btn.dataset.exportChart, title);
      });
    });

    const onFilter = () => {
      analyticsFilter.genre = document.getElementById("aGenre").value;
      analyticsFilter.channel = document.getElementById("aChannel").value;
      analyticsFilter.stage = document.getElementById("aStage").value;
      renderAnalytics(root);
    };
    ["aGenre", "aChannel", "aStage"].forEach((id) => document.getElementById(id).addEventListener("change", onFilter));
    document.getElementById("aReset").addEventListener("click", () => { Object.assign(analyticsFilter, { genre: "", channel: "", stage: "" }); renderAnalytics(root); });
    document.getElementById("jumpBlockedLink").addEventListener("click", () => {
      Object.assign(complianceFilter, { q: "", status: "", tier: "", warning: false, rectify: false, blocked: true, ai_only: false });
    });
  }

  /* ---------------- 页面 6：承制厂牌 ---------------- */

  function renderStudios(root) {
    C.disposeAll();
    updateNavHighlight("studios");
    const studios = S.listStudios();
    root.innerHTML = `
      <div class="page-header"><div><h1 class="page-title">承制厂牌与主创团队</h1><p class="page-desc">当前合作 <strong class="mono">${studios.length}</strong> 家承制厂牌，支持登记与安全移除（名下存在关联短剧时自动触发外键保护提示）。</p></div></div>
      <section class="panel" style="margin-bottom:24px;">
        <div class="panel-header" style="margin-bottom:14px;"><h2 class="panel-title" style="font-size:17px;">登记新承制厂牌</h2></div>
        <form id="addStudioForm" class="form-grid" style="grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;">
          <input class="input" name="name" placeholder="厂牌名称 *" required />
          <input class="input" name="producer" placeholder="总制片人 *" required />
          <input class="input" name="lead_director" placeholder="核心导演 *" required />
          <input class="input" name="city" placeholder="制作驻地 *" required />
          <select class="select" name="tier">${S.TIERS.map((t) => `<option value="${t}">${t} 级核心厂牌</option>`).join("")}</select>
          <input class="input" name="contact" placeholder="脱敏联络方式 *" required />
          <input class="input" name="notes" placeholder="擅长题材与备注" />
          <button class="btn btn-primary btn-sm" type="submit">登记厂牌</button>
        </form>
      </section>
      <section class="studio-grid">
        ${studios.map((st) => `
          <article class="panel" style="display:flex;flex-direction:column;gap:14px;">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;">
              <div>
                <div style="display:flex;align-items:center;gap:8px;"><h2 class="panel-title" style="font-size:18px;">${esc(st.name)}</h2><span class="badge ${st.tier === "S" ? "badge-accent" : st.tier === "A" ? "badge-positive" : "badge-neutral"}">${st.tier} 级</span></div>
                <div class="text-muted" style="font-size:13px;margin-top:4px;">${esc(st.city)} · 总制片 ${esc(st.producer)} · 核心导演 ${esc(st.lead_director)}</div>
              </div>
              <button type="button" class="btn btn-danger-outline btn-sm" data-del-studio="${st.id}">移除</button>
            </div>
            <p style="margin:0;font-size:13.5px;color:var(--text-secondary);">${esc(st.notes || "暂无补充备注。")}</p>
            <div class="kpi-ledger" style="grid-template-columns:repeat(4,minmax(0,1fr));">
              <div class="kpi-cell" style="padding:12px 10px 10px 0;"><div class="kpi-label">承制剧数</div><div class="kpi-value" style="font-size:18px;">${st.drama_count} 部</div></div>
              <div class="kpi-cell" style="padding:12px 10px 10px 12px;"><div class="kpi-label">核定总预算</div><div class="kpi-value" style="font-size:18px;">${st.total_planned_budget.toFixed(0)}万</div></div>
              <div class="kpi-cell" style="padding:12px 10px 10px 12px;"><div class="kpi-label">累计分账</div><div class="kpi-value text-positive" style="font-size:18px;">${st.total_revenue.toFixed(0)}万</div></div>
              <div class="kpi-cell" style="padding:12px 0 10px 12px;"><div class="kpi-label">上线均 ROI</div><div class="kpi-value is-accent" style="font-size:18px;">${st.avg_roi ? st.avg_roi.toFixed(2) + "x" : "--"}</div></div>
            </div>
            <div style="display:flex;justify-content:space-between;font-size:12.5px;color:var(--text-muted);"><span class="mono">${esc(st.contact)}</span><button type="button" class="btn btn-ghost btn-sm text-accent" data-filter-studio="${st.id}">筛选该厂牌剧目</button></div>
          </article>`).join("")}
      </section>`;

    document.getElementById("addStudioForm").addEventListener("submit", (e) => {
      e.preventDefault();
      try {
        const fd = Object.fromEntries(new FormData(e.target).entries());
        const rec = S.createStudio(fd);
        showFlash(`已登记承制厂牌「${rec.name}」`);
        renderStudios(root);
      } catch (err) { showFlash(err.message, "error"); }
    });
    root.querySelectorAll("[data-del-studio]").forEach((btn) => btn.addEventListener("click", () => {
      try {
        const name = S.deleteStudio(btn.dataset.delStudio);
        showFlash(`已移除承制厂牌「${name}」`);
        renderStudios(root);
      } catch (err) { showFlash(err.message, "error"); }
    }));
    root.querySelectorAll("[data-filter-studio]").forEach((btn) => btn.addEventListener("click", () => {
      Object.assign(listState, { q: "", genre: "", channel: "", stage: "", studio_id: btn.dataset.filterStudio, page: 1 });
      window.location.hash = "#/dramas";
    }));
  }

  /* ---------------- 页面 7：片场通告 ---------------- */

  function renderSchedules(root) {
    C.disposeAll();
    updateNavHighlight("schedules");
    const all = S.listSchedules();
    const counts = Object.fromEntries(S.SCHEDULE_STATUSES.map((st) => [st, all.filter((x) => x.status === st).length]));
    const filtered = S.listSchedules(scheduleFilter);
    const dramas = S.getAllDramas();

    root.innerHTML = `
      <div class="page-header"><div><h1 class="page-title">全局片场通告与排期调度</h1><p class="page-desc">跨剧目统览全部拍摄通告，支持按状态筛选、快捷发布与行内流转状态。</p></div></div>
      <section class="analytics-kpis" style="grid-template-columns:repeat(4,minmax(0,1fr));margin-bottom:22px;">
        <div class="stat-tile"><div class="kpi-label">已杀青通告</div><div class="kpi-value text-positive">${counts["已杀青"]}</div></div>
        <div class="stat-tile"><div class="kpi-label">片场拍摄中</div><div class="kpi-value text-warning">${counts["拍摄中"]}</div></div>
        <div class="stat-tile"><div class="kpi-label">待拍摄排期</div><div class="kpi-value">${counts["待拍摄"]}</div></div>
        <div class="stat-tile"><div class="kpi-label">延期风险通告</div><div class="kpi-value is-accent">${counts["延期"]}</div></div>
      </section>
      <section class="panel" style="margin-bottom:22px;">
        <div class="panel-header" style="margin-bottom:14px;"><h2 class="panel-title" style="font-size:17px;">发布片场拍摄通告</h2></div>
        <form id="globalAddSch" class="form-grid" style="grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;">
          <select class="select" name="drama_id" required><option value="">选择所属短剧 *</option>${dramas.map((d) => `<option value="${d.id}">${esc(d.drama_code)} · ${esc(d.title)}</option>`).join("")}</select>
          <input class="input mono" type="number" name="shoot_day" min="1" max="60" placeholder="拍摄日序（如 1）*" required />
          <input class="input mono" type="date" name="shoot_date" value="${todayIso()}" required />
          <input class="input" name="scene_range" placeholder="场次范围（如 01-16场）*" required />
          <input class="input" name="location" placeholder="主要取景地 *" required />
          <input class="input" name="lead_crew" placeholder="现场统筹 *" required />
          <select class="select" name="status">${S.SCHEDULE_STATUSES.map((st) => `<option value="${st}">${st}</option>`).join("")}</select>
          <button class="btn btn-primary btn-sm" type="submit">发布通告</button>
        </form>
      </section>
      <div class="filter-bar">
        <select class="select" id="sStatus"><option value="">全部通告状态</option>${S.SCHEDULE_STATUSES.map((st) => `<option value="${st}" ${scheduleFilter.status === st ? "selected" : ""}>${st}</option>`).join("")}</select>
        <select class="select" id="sDrama"><option value="">全部关联短剧</option>${dramas.map((d) => `<option value="${d.id}" ${String(scheduleFilter.drama_id) === String(d.id) ? "selected" : ""}>${esc(d.drama_code)} · ${esc(d.title)}</option>`).join("")}</select>
        <button type="button" class="btn btn-ghost btn-sm" id="sReset">查看全部</button>
        <span class="mono text-muted" style="margin-left:auto;font-size:12.5px;">共显示 ${filtered.length} 条通告</span>
      </div>
      <div class="ledger-table-wrap"><table class="ledger-table">
        <thead><tr><th>日期 / 日序</th><th>所属短剧</th><th>场次范围</th><th>主要取景地</th><th>统筹与备注</th><th>状态切换</th><th>操作</th></tr></thead>
        <tbody>${filtered.map((s) => `
          <tr>
            <td class="mono" style="white-space:nowrap;"><div>${esc(s.shoot_date)}</div><div class="text-muted" style="font-size:11.5px;">DAY ${String(s.shoot_day).padStart(2, "0")}</div></td>
            <td><a href="#/dramas/${s.drama_id}" style="font-weight:600;">${esc(s.drama ? s.drama.title : "")}</a><div class="mono text-muted" style="font-size:11.5px;">${esc(s.drama ? s.drama.drama_code : "")}</div></td>
            <td class="mono">${esc(s.scene_range)}</td>
            <td>${esc(s.location)}</td>
            <td><div>${esc(s.lead_crew)}</div>${s.notes ? `<div class="text-muted" style="font-size:12px;">${esc(s.notes)}</div>` : ""}</td>
            <td><select class="select" data-g-status="${s.id}" style="padding:4px 8px;font-size:12px;">${S.SCHEDULE_STATUSES.map((st) => `<option value="${st}" ${s.status === st ? "selected" : ""}>${st}</option>`).join("")}</select></td>
            <td><button type="button" class="btn btn-ghost btn-sm text-accent" data-g-del="${s.id}">删除</button></td>
          </tr>`).join("")}</tbody>
      </table></div>`;

    document.getElementById("globalAddSch").addEventListener("submit", (e) => {
      e.preventDefault();
      try {
        const fd = Object.fromEntries(new FormData(e.target).entries());
        S.createSchedule(fd.drama_id, fd);
        showFlash(`已发布 Day ${fd.shoot_day} 通告`);
        renderSchedules(root);
      } catch (err) { showFlash(err.message, "error"); }
    });
    const onF = () => {
      scheduleFilter.status = document.getElementById("sStatus").value;
      scheduleFilter.drama_id = document.getElementById("sDrama").value;
      renderSchedules(root);
    };
    document.getElementById("sStatus").addEventListener("change", onF);
    document.getElementById("sDrama").addEventListener("change", onF);
    document.getElementById("sReset").addEventListener("click", () => { Object.assign(scheduleFilter, { status: "", drama_id: "" }); renderSchedules(root); });
    root.querySelectorAll("[data-g-status]").forEach((sel) => sel.addEventListener("change", () => { S.updateScheduleStatus(sel.dataset.gStatus, sel.value); showFlash(`已更新通告状态为「${sel.value}」`); renderSchedules(root); }));
    root.querySelectorAll("[data-g-del]").forEach((btn) => btn.addEventListener("click", () => { S.deleteSchedule(btn.dataset.gDel); showFlash("已删除通告"); renderSchedules(root); }));
  }

  function route() {
    const root = document.getElementById("appRoot");
    if (!root) return;
    lastRenderCtx = null;
    const hash = (window.location.hash || "#/").replace(/^#/, "");
    window.scrollTo(0, 0);

    if (hash === "/" || hash === "") return renderHome(root);
    if (hash === "/dramas") return renderDramas(root);
    if (hash === "/dramas/new") return renderDramaForm(root, null);
    const editMatch = hash.match(/^\/dramas\/(\d+)\/edit$/);
    if (editMatch) return renderDramaForm(root, Number(editMatch[1]));
    const detailMatch = hash.match(/^\/dramas\/(\d+)$/);
    if (detailMatch) return renderDramaDetail(root, Number(detailMatch[1]));
    if (hash === "/compliance") return renderCompliance(root);
    if (hash === "/audit-logs") return renderAuditLogs(root);
    if (hash === "/revenues") return renderRevenues(root);
    if (hash === "/analytics") return renderAnalytics(root);
    if (hash === "/studios") return renderStudios(root);
    if (hash === "/schedules") return renderSchedules(root);
    renderHome(root);
  }

  window.addEventListener("frameledger:themechange", () => {
    if (!lastRenderCtx) return;
    if (lastRenderCtx.type === "analytics") {
      C.renderDashboard(S.getDashboardAnalytics(analyticsFilter), (studioId) => {
        Object.assign(listState, { q: "", genre: "", channel: "", stage: "", studio_id: studioId, page: 1 });
        window.location.hash = "#/dramas";
      });
    } else if (lastRenderCtx.type === "detail") {
      const d = S.getDrama(lastRenderCtx.dramaId);
      if (d) C.renderMiniCost("dramaCostMiniChart", S.getDramaCostBreakdown(d));
    }
  });

  document.addEventListener("DOMContentLoaded", async () => {
    bindNavHoverOnce();
    const resetBtn = document.getElementById("resetDemoBtn");
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        S.resetDemo();
        showFlash("已重置为 7 表 418 条标准演示数据集");
        route();
      });
    }
    await S.init();
    window.addEventListener("hashchange", route);
    route();
  });
})();
