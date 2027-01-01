/**
 * 红果全网搜剧与制片流水精算工作台交互引擎。
 * 负责多源异步检索、卡片点选展开精算台、假设参数防抖实时重算，以及一键原子写入 7 张业务表。
 */
(function () {
  const form = document.getElementById("discoverSearchForm");
  if (!form) return;

  const queryInput = document.getElementById("discoverQueryInput");
  const searchBtn = document.getElementById("discoverSearchBtn");
  const statusText = document.getElementById("discoverStatusText");
  const localPanel = document.getElementById("localMatchesPanel");
  const resultsSec = document.getElementById("searchResultsSection");
  const resultsGrid = document.getElementById("searchResultsGrid");
  const resultsHeading = document.getElementById("searchResultsHeading");
  const resultsSub = document.getElementById("searchResultsSub");
  const showcaseSec = document.getElementById("showcaseSection");
  const workbench = document.getElementById("estimatorWorkbench");
  const importNotice = document.getElementById("importResultNotice");

  const estPosterWrap = document.getElementById("estPosterWrap");
  const estSourceBadge = document.getElementById("estSourceBadge");
  const estTitle = document.getElementById("estTitle");
  const estTags = document.getElementById("estTags");
  const estLogline = document.getElementById("estLogline");
  const estFacts = document.getElementById("estFacts");
  const estStage = document.getElementById("estStage");
  const estMinSec = document.getElementById("estMinSec");
  const estHeat = document.getElementById("estHeat");
  const estBudget = document.getElementById("estBudget");
  const estHasAi = document.getElementById("estHasAi");
  const estIsSpecial = document.getElementById("estIsSpecial");
  const estStudioId = document.getElementById("estStudioId");
  const estCreateStudioWrap = document.getElementById("estCreateStudioWrap");
  const estCreateStudio = document.getElementById("estCreateStudio");
  const estHintCompany = document.getElementById("estHintCompany");
  const estImportBtn = document.getElementById("estImportBtn");
  const estExistingLink = document.getElementById("estExistingLink");

  let activeCandidate = null;
  let activeTier = "standard";
  let estimateTimer = null;

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtMoney(v) {
    return Number(v || 0).toFixed(2);
  }

  function renderPosterCardHtml(item, isSelected) {
    const imgHtml = item.cover_url
      ? `<img src="${esc(item.cover_url)}" alt="${esc(item.title)} 海报" loading="lazy" decoding="async" />`
      : `<div class="hg-poster-fallback"><span>${esc(item.genre || "微短剧")}</span><strong>${esc(item.title)}</strong></div>`;
    const badgeRight = item.in_ledger
      ? `<span class="poster-chip is-origin">已在台账</span>`
      : item.has_ai_content
        ? `<span class="poster-chip is-origin">AI 精品</span>`
        : `<span class="poster-chip mono">${esc(item.episodes || 80)}集</span>`;
    return `
      <button type="button" class="hg-poster-card ${isSelected ? "is-selected" : ""}">
        <div class="hg-poster-media">
          ${imgHtml}
          <div class="slate-poster-scrim" aria-hidden="true"></div>
          <div class="slate-poster-top">
            <span class="poster-chip mono">${esc(item.hongguo_heat || 0)}W 热度</span>
            ${badgeRight}
          </div>
          <div class="hg-poster-bottom">
            <div class="hg-poster-genre">${esc(item.genre)} · ${esc(item.channel)}</div>
            <div class="hg-poster-title">${esc(item.title)}</div>
          </div>
        </div>
        <div class="hg-card-foot">
          <span class="text-muted">${esc(item.match_reason || item.source_platform || "公开档案")}</span>
          <span class="text-accent mono">${isSelected ? "精算中" : "推演 →"}</span>
        </div>
      </button>
    `;
  }

  function renderLocalMatches(matches) {
    if (!matches || !matches.length) {
      localPanel.hidden = true;
      localPanel.innerHTML = "";
      return;
    }
    const links = matches
      .map(
        (m) =>
          `<a class="btn btn-secondary btn-sm" href="/dramas/${m.id}">${esc(m.drama_code)} · ${esc(m.title)}（${esc(m.stage)}） →</a>`
      )
      .join("");
    localPanel.innerHTML = `
      <div>
        <strong>本地台账已收录 ${matches.length} 部相近剧目</strong>
        <span class="panel-meta" style="margin-left:8px;">可直接核对已有实盘档案，或继续在下方推演红果公开新剧。</span>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">${links}</div>
    `;
    localPanel.hidden = false;
  }

  function renderSearchResults(payload) {
    const q = payload.query || "";
    const results = payload.results || [];
    renderLocalMatches(payload.local_matches || []);

    resultsHeading.textContent =
      results.length === 1
        ? `已精准定位《${results[0].title}》并展开全周期流水精算`
        : `「${q}」红果全网检索结果（${results.length} 部）`;
    resultsSub.textContent = payload.network_used
      ? "已联动红果公开片库、豆瓣与百科完成实时融合，并安全缓存高清海报至本地同源路径。"
      : `命中内置 ${payload.catalog_size || 68} 部红果真实热门快照，离线环境同样毫秒响应。`;
    statusText.textContent = payload.network_used
      ? `联网融合检索完成 · 命中 ${results.length} 部`
      : `离线红果快照命中 ${results.length} 部`;

    resultsGrid.innerHTML = "";
    // 命中单部剧时直接收起冗余选择网格，让下方双栏精算工作台直顶第一屏黄金位
    resultsGrid.hidden = results.length <= 1;
    if (results.length > 1) {
      results.forEach((item, idx) => {
        const wrap = document.createElement("div");
        wrap.innerHTML = renderPosterCardHtml(item, idx === 0);
        const btn = wrap.firstElementChild;
        btn.addEventListener("click", () => {
          resultsGrid.querySelectorAll(".hg-poster-card").forEach((el) => el.classList.remove("is-selected"));
          btn.classList.add("is-selected");
          openCandidate(item, true);
        });
        resultsGrid.appendChild(btn);
      });
    }

    resultsSec.hidden = false;
    showcaseSec.hidden = true;
    if (results.length > 0) {
      openCandidate(results[0], false);
    }
  }

  function openCandidate(item, scrollToBox) {
    activeCandidate = Object.assign({}, item);
    activeTier = "standard";
    importNotice.style.display = "none";

    document.querySelectorAll("#estTierGroup .spec-btn").forEach((b) => {
      b.classList.toggle("is-active", b.dataset.tier === activeTier);
    });

    estSourceBadge.textContent = item.source_platform || "公开档案";
    estTitle.textContent = item.title || "未命名短剧";
    estLogline.textContent = item.logline || "暂无剧情简介，入库后可在单剧档案页补充。";
    estTags.innerHTML = [item.genre, item.channel, `${item.episodes || 80} 集`, ...(item.tags || []).slice(0, 3)]
      .filter(Boolean)
      .map((t) => `<span class="badge badge-neutral">${esc(t)}</span>`)
      .join("");

    const facts = [
      ["红果评分", item.rating ? `${Number(item.rating).toFixed(1)} 分` : "8.8 分"],
      ["首播 / 档期", item.release_date || "近期上线"],
      ["出品厂牌线索", item.producer_hint || "待绑定厂牌"],
      ["导演 / 主演", [item.director, item.cast].filter(Boolean).join(" · ") || "公开词条未详列"],
    ];
    estFacts.innerHTML = facts
      .map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`)
      .join("");

    if (item.cover_url) {
      estPosterWrap.innerHTML = `
        <div class="slate-poster-frame">
          <img class="slate-poster-img" src="${esc(item.cover_url)}" alt="${esc(item.title)} 真实海报" />
          <div class="slate-poster-scrim" aria-hidden="true"></div>
          <div class="slate-poster-top">
            <span class="poster-chip is-origin">真实官方海报</span>
            <span class="poster-chip mono">${esc(item.episodes || 80)}集</span>
          </div>
          <div class="slate-poster-caption">
            <div class="poster-caption-meta">${esc(item.genre)} · ${esc(item.channel)}</div>
            <div class="poster-caption-title">${esc(item.title)}</div>
          </div>
        </div>
      `;
    } else {
      estPosterWrap.innerHTML = `
        <div class="hg-poster-fallback is-tall">
          <span class="mono">${esc(item.genre || "微短剧")} · ${esc(item.episodes || 80)} 集</span>
          <strong>${esc(item.title)}</strong>
          <small>未匹配到公开海报，入库后自动使用 9:16 艺术打板，亦支持手工上传海报</small>
        </div>
      `;
    }

    estStage.value = item.release_date ? "红果热播" : "投流测试";
    estMinSec.value = 75;
    estHeat.value = item.hongguo_heat || 5800;
    estBudget.value = "";
    estHasAi.checked = Boolean(item.has_ai_content);
    estIsSpecial.checked = false;
    estStudioId.value = "auto";

    const hint = (item.producer_hint || "").trim();
    const genericHints = ["红果官方直采厂牌", "红果 AI 精品厂牌", "红果头部合作厂牌", "红果官网剧场实采厂牌"];
    if (hint && !genericHints.includes(hint)) {
      estHintCompany.textContent = hint;
      estCreateStudio.checked = true;
      estCreateStudioWrap.hidden = false;
    } else {
      estCreateStudio.checked = false;
      estCreateStudioWrap.hidden = true;
    }

    if (item.in_ledger && item.ledger_drama_id) {
      estExistingLink.href = `/dramas/${item.ledger_drama_id}`;
      estExistingLink.textContent = `台账已收录（${item.ledger_drama_code || "查看档案"}） · 查看单剧档案 →`;
      estExistingLink.style.display = "inline-flex";
      estImportBtn.disabled = true;
      estImportBtn.textContent = "该剧已在本地台账中";
    } else {
      estExistingLink.style.display = "none";
      estImportBtn.disabled = false;
      estImportBtn.textContent = "一键导入至帧序台账（写入 7 张业务表）";
    }

    workbench.hidden = false;
    if (scrollToBox) {
      workbench.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    requestEstimate();
  }

  function buildEstimatePayload() {
    return {
      series_id: activeCandidate.series_id || "",
      title: activeCandidate.title,
      genre: activeCandidate.genre,
      channel: activeCandidate.channel,
      stage: estStage.value,
      episodes: activeCandidate.episodes || 80,
      min_episode_seconds: Number(estMinSec.value || 75),
      has_ai_content: estHasAi.checked,
      is_special: estIsSpecial.checked,
      release_date: activeCandidate.release_date || "",
      hongguo_heat: activeCandidate.hongguo_heat || 5800,
      custom_heat: estHeat.value !== "" ? Number(estHeat.value) : "",
      custom_budget: estBudget.value !== "" ? Number(estBudget.value) : "",
      favorites_count: activeCandidate.favorites_count || 200,
      logline: activeCandidate.logline || "",
      producer_hint: activeCandidate.producer_hint || "",
      director: activeCandidate.director || "",
      cast: activeCandidate.cast || "",
      rating: activeCandidate.rating || 8.8,
      source_platform: activeCandidate.source_platform || "红果公开档案",
      cover_path: activeCandidate.cover_path || "",
      cover_palette: activeCandidate.cover_palette || "cinnabar",
      production_tier: activeTier,
      studio_id: estStudioId.value,
      create_studio_from_hint: estStudioId.value === "auto" && estCreateStudio.checked,
    };
  }

  function renderEstimate(data) {
    const s = data.summary;
    const reg = data.regulatory;
    const bm = data.benchmark;

    document.getElementById("estKpiBudget").innerHTML = `${fmtMoney(s.actual_cost)} <span class="kpi-unit">/ ${fmtMoney(s.budget_planned)}万</span>`;
    document.getElementById("estKpiBudgetSub").innerHTML = s.is_over_budget
      ? `<span class="text-accent">预计偏差 +${s.overrun_rate.toFixed(1)}%</span>`
      : `<span class="text-positive">预算可控（${s.overrun_rate >= 0 ? "+" : ""}${s.overrun_rate.toFixed(1)}%）</span>`;

    document.getElementById("estKpiRevenue").textContent = `${fmtMoney(s.revenue_actual)} 万`;
    document.getElementById("estKpiRevenueSub").textContent = `已到账 ${fmtMoney(s.revenue_received)} 万 · 对账中 ${fmtMoney(s.revenue_reconciling)} 万`;

    document.getElementById("estKpiRoi").textContent = `${s.revenue_multiple.toFixed(2)}x`;
    document.getElementById("estKpiProfitSub").textContent = `净投资回报率 ROI ${s.true_roi_pct == null ? "—" : s.true_roi_pct.toFixed(1) + "%"} · 预计净利 ${s.net_profit >= 0 ? "+" : ""}${fmtMoney(s.net_profit)} 万元`;

    document.getElementById("estKpiBreakeven").textContent = `${Number(s.breakeven_heat).toLocaleString()}W`;
    document.getElementById("estKpiPerEpSub").textContent = `单集成本 ${fmtMoney(s.cost_per_episode)} 万 · 单集分账 ${fmtMoney(s.revenue_per_episode)} 万`;

    const regBadge = document.getElementById("estRegBadge");
    regBadge.textContent = reg.submission_ready ? "提审就绪" : "提审阻断";
    regBadge.classList.toggle("blocked", !reg.submission_ready);

    document.getElementById("estRegMeta").innerHTML = `
      <span>立项分级：<strong>${esc(reg.planned_tier)}</strong></span>
      <span>当前推演分级：<strong class="${reg.is_tier_escalated ? "text-accent" : ""}">${esc(reg.current_tier)}</strong></span>
      <span>预判审核态：<strong>${esc(reg.audit_status)}</strong></span>
      <span>单集最短：<strong>${esc(data.meta.min_episode_seconds)} 秒</strong></span>
    `;

    const blockersEl = document.getElementById("estRegBlockers");
    if (reg.submission_blockers && reg.submission_blockers.length) {
      blockersEl.innerHTML = `<strong>提审预警与阻断项</strong><ul>${reg.submission_blockers.map((b) => `<li>${esc(b)}</li>`).join("")}</ul>`;
      blockersEl.hidden = false;
    } else {
      blockersEl.hidden = true;
      blockersEl.innerHTML = "";
    }

    document.getElementById("estMethodology").textContent = data.methodology_note || "";
    document.getElementById("estBenchmarkMeta").textContent = `参考${bm.scope}（${bm.sample_count} 部 · 均预算 ${fmtMoney(bm.avg_budget)} 万 · 已变现 ${bm.monetized_count} 部 · 平均分账收入倍数 ${bm.avg_revenue_multiple.toFixed(2)}x · 平均 ROI ${bm.avg_true_roi_pct == null ? "—" : bm.avg_true_roi_pct.toFixed(1) + "%"}）`;

    const bRows = document.getElementById("estBudgetRows");
    bRows.innerHTML = (data.budget_entries || [])
      .map(
        (b) => `
      <tr>
        <td><strong>${esc(b.category)}</strong></td>
        <td class="num-right mono">${fmtMoney(b.planned_amount)}</td>
        <td class="num-right mono ${b.actual_amount > b.planned_amount ? "text-accent" : ""}">${fmtMoney(b.actual_amount)}</td>
        <td class="num-right mono">
          <div class="est-share-cell">
            <span>${Number(b.share_pct).toFixed(1)}%</span>
            <span class="est-share-track"><span style="width:${Math.min(100, b.share_pct * 2.5)}%"></span></span>
          </div>
        </td>
        <td><span class="mono">${esc(b.spent_date)}</span> <span class="text-muted">${esc(b.voucher_note)}</span></td>
      </tr>`
      )
      .join("");
    document.getElementById("estBudgetFoot").innerHTML = `
      <tr>
        <th>成本流水合计（逐项平账）</th>
        <th class="num-right mono">${fmtMoney(s.budget_planned)}</th>
        <th class="num-right mono">${fmtMoney(s.actual_cost)}</th>
        <th class="num-right mono">100.0%</th>
        <th class="text-muted">差额 0.00 万元</th>
      </tr>`;

    const rRows = document.getElementById("estRevenueRows");
    if (!data.revenue_entries || !data.revenue_entries.length) {
      rRows.innerHTML = `<tr><td colspan="5" class="text-muted">当前所选制片阶段尚未进入红果上线分账期，无月度回款流水。</td></tr>`;
      document.getElementById("estRevenueFoot").innerHTML = "";
    } else {
      rRows.innerHTML = data.revenue_entries
        .map(
          (r) => `
        <tr>
          <td class="mono">${esc(r.settlement_month)}</td>
          <td><strong>${esc(r.channel_type)}</strong></td>
          <td class="num-right mono">${fmtMoney(r.amount)}</td>
          <td><span class="badge ${r.status === "已到账" ? "badge-positive" : "badge-warning"}"><span class="badge-dot"></span>${esc(r.status)}</span></td>
          <td><span class="mono">${esc(r.settled_date)}</span> <span class="text-muted">${esc(r.voucher_note)}</span></td>
        </tr>`
        )
        .join("");
      document.getElementById("estRevenueFoot").innerHTML = `
        <tr>
          <th colspan="2">分账回款合计（回款率 ${s.collection_rate.toFixed(1)}%）</th>
          <th class="num-right mono text-positive">${fmtMoney(s.revenue_actual)}</th>
          <th colspan="2" class="text-muted">已到账 ${fmtMoney(s.revenue_received)} 万 / 对账中 ${fmtMoney(s.revenue_reconciling)} 万</th>
        </tr>`;
    }

    document.getElementById("estScheduleRows").innerHTML = (data.schedules || [])
      .map(
        (sc) => `
      <tr>
        <td class="mono">D${String(sc.shoot_day).padStart(2, "0")}</td>
        <td class="mono">${esc(sc.shoot_date)}</td>
        <td class="mono">${esc(sc.scene_range)}</td>
        <td>${esc(sc.location)}</td>
        <td>${esc(sc.lead_crew)} · <span class="badge badge-neutral">${esc(sc.status)}</span></td>
      </tr>`
      )
      .join("");
  }

  async function requestEstimate() {
    if (!activeCandidate) return;
    try {
      const resp = await fetch("/api/hongguo/estimate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(buildEstimatePayload()),
      });
      const json = await resp.json();
      if (json.ok && json.data) {
        renderEstimate(json.data);
      }
    } catch (_e) {
      statusText.textContent = "精算服务暂未响应，请稍后重试";
    }
  }

  function scheduleEstimate() {
    clearTimeout(estimateTimer);
    estimateTimer = setTimeout(requestEstimate, 160);
  }

  async function runSearch(keyword) {
    const kw = (keyword || "").trim();
    if (!kw) {
      resultsSec.hidden = true;
      localPanel.hidden = true;
      showcaseSec.hidden = false;
      return;
    }
    searchBtn.disabled = true;
    searchBtn.textContent = "正在全网检索…";
    statusText.textContent = `正在检索「${kw}」（离线快照 + 红果/豆瓣/百科实时融合）…`;
    try {
      const url = `/api/hongguo/search?q=${encodeURIComponent(kw)}`;
      const resp = await fetch(url);
      const json = await resp.json();
      if (json.ok && json.data) {
        const nextUrl = new URL(window.location.href);
        nextUrl.searchParams.set("q", kw);
        window.history.replaceState({}, "", nextUrl.toString());
        renderSearchResults(json.data);
      } else {
        statusText.textContent = json.error || "检索失败，请重试";
      }
    } catch (_e) {
      statusText.textContent = "网络连接异常，请检查本机服务状态";
    } finally {
      searchBtn.disabled = false;
      searchBtn.textContent = "全网检索并推演";
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    runSearch(queryInput.value);
  });

  document.querySelectorAll("[data-quick-query]").forEach((btn) => {
    btn.addEventListener("click", () => {
      queryInput.value = btn.dataset.quickQuery;
      runSearch(queryInput.value);
    });
  });

  document.querySelectorAll("[data-hg-item]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const item = JSON.parse(btn.dataset.hgItem);
      openCandidate(item, true);
    });
  });

  document.getElementById("clearSearchBtn").addEventListener("click", () => {
    queryInput.value = "";
    resultsSec.hidden = true;
    localPanel.hidden = true;
    workbench.hidden = true;
    showcaseSec.hidden = false;
    window.history.replaceState({}, "", "/discover");
  });

  document.getElementById("closeEstimatorBtn").addEventListener("click", () => {
    workbench.hidden = true;
  });

  document.querySelectorAll("#estTierGroup .spec-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeTier = btn.dataset.tier;
      document.querySelectorAll("#estTierGroup .spec-btn").forEach((b) => b.classList.toggle("is-active", b === btn));
      estBudget.value = "";
      requestEstimate();
    });
  });

  [estStage, estMinSec, estHeat, estBudget, estHasAi, estIsSpecial, estStudioId].forEach((el) => {
    el.addEventListener("input", scheduleEstimate);
    el.addEventListener("change", requestEstimate);
  });

  estImportBtn.addEventListener("click", async () => {
    if (!activeCandidate || estImportBtn.disabled) return;
    const candidate = activeCandidate;
    estImportBtn.disabled = true;
    estImportBtn.textContent = "正在原子写入 7 张业务表…";
    importNotice.style.display = "none";
    try {
      const resp = await fetch("/api/hongguo/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(buildEstimatePayload()),
      });
      const json = await resp.json();
      if (activeCandidate !== candidate) return;
      if (resp.ok && json.ok && json.data) {
        const d = json.data;
        activeCandidate.in_ledger = true;
        activeCandidate.ledger_drama_id = d.id;
        activeCandidate.ledger_drama_code = d.drama_code;
        estImportBtn.textContent = `已入库（${d.drama_code}）`;
        estExistingLink.href = `/dramas/${d.id}`;
        estExistingLink.textContent = `查看《${d.title}》单剧完整档案 →`;
        estExistingLink.style.display = "inline-flex";
        importNotice.className = "flash-item flash-success";
        importNotice.innerHTML = `
          <span>已将《${esc(d.title)}》（${esc(d.drama_code)}）连同真实海报、${d.budget_entries.length} 笔成本流水、${d.revenue_entries.length} 笔分账回款、${d.schedules.length} 条通告与合规备案写入 SQLite，全站七图看板已同步更新。</span>
          <span style="display:flex;gap:8px;flex-shrink:0;">
            <a class="btn btn-primary btn-sm" href="/dramas/${d.id}">打开单剧档案</a>
            <a class="btn btn-secondary btn-sm" href="/analytics">查看七图联动</a>
          </span>
        `;
        importNotice.style.display = "flex";
      } else {
        estImportBtn.disabled = false;
        estImportBtn.textContent = "一键导入至帧序台账（写入 7 张业务表）";
        importNotice.className = "flash-item flash-error";
        importNotice.innerHTML = `<span>${esc(json.error || "导入失败，请检查参数后重试")}</span>`;
        if (resp.status === 400 && json.field === "stage") {
          const retry = document.getElementById("importRetry").content.firstElementChild.cloneNode(true);
          retry.addEventListener("click", () => {
            estStage.value = "后期剪辑";
            requestEstimate();
            estImportBtn.click();
          }, { once: true });
          importNotice.append(retry);
        }
        importNotice.style.display = "flex";
      }
      importNotice.focus();
    } catch (_e) {
      if (activeCandidate !== candidate) return;
      estImportBtn.disabled = false;
      estImportBtn.textContent = "一键导入至帧序台账（写入 7 张业务表）";
      importNotice.className = "flash-item flash-error";
      importNotice.innerHTML = `<span>导入请求异常，请确认本机服务运行正常。</span>`;
      importNotice.style.display = "flex";
    }
  });

  const syncBtn = document.getElementById("hongguoSyncBtn");
  const syncPanel = document.getElementById("hongguoSyncResult");
  if (syncBtn && syncPanel) {
    syncBtn.addEventListener("click", async () => {
      syncBtn.disabled = true;
      syncBtn.textContent = "正在比对公开剧场…";
      syncPanel.hidden = false;
      syncPanel.innerHTML = `<div class="panel-meta">正在扫描红果公开剧场与本地 81 部精选片库快照…</div>`;
      try {
        const resp = await fetch("/api/hongguo/sync", { method: "POST" });
        const json = await resp.json();
        if (!resp.ok || !json.ok) throw new Error(json.error || "同步失败");
        const d = json.data;
        const newChips = (d.new_items || [])
          .map(
            (x) =>
              `<button type="button" class="discover-chip" data-sync-pick="${esc(x.title)}">+ ${esc(x.title)}（${esc(x.genre)} · ${x.hongguo_heat}W）</button>`
          )
          .join("");
        const moverRows = (d.heat_movers || [])
          .map(
            (m) =>
              `<span class="mono" style="font-size:12px;">《${esc(m.title)}》 ${m.old_heat}W → <b>${m.new_heat}W</b> (${m.delta >= 0 ? "+" : ""}${m.delta}W)</span>`
          )
          .join(" · ");
        syncPanel.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
            <strong>${esc(d.message)}</strong>
            <span class="mono text-muted" style="font-size:12px;">本地库 ${d.catalog_size} 部（含本地海报 ${d.local_poster_count} 张）· 实时扫描 ${d.fetched_count} 部</span>
          </div>
          ${newChips ? `<div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;"><span class="panel-meta">片库外新剧（点击即推演）：</span>${newChips}</div>` : ""}
          ${moverRows ? `<div style="margin-top:8px;" class="text-muted">热度显著波动：${moverRows}</div>` : ""}
        `;
        syncPanel.querySelectorAll("[data-sync-pick]").forEach((b) =>
          b.addEventListener("click", () => {
            queryInput.value = b.dataset.syncPick;
            runSearch(b.dataset.syncPick);
          })
        );
      } catch (err) {
        syncPanel.innerHTML = `<span class="text-accent">${esc(err.message || "剧场同步请求失败")}</span>`;
      } finally {
        syncBtn.disabled = false;
        syncBtn.textContent = "增量同步剧场 Diff";
      }
    });
  }

  const initialNode = document.getElementById("initialDiscoverData");
  if (initialNode) {
    try {
      const payload = JSON.parse(initialNode.textContent || "{}");
      if (payload && payload.query) {
        renderSearchResults(payload);
      }
    } catch (_e) {}
  }
})();
