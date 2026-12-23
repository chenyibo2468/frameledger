/**
 * FrameLedger 浏览器端关系型数据引擎（与 Flask/SQLite 后端口径 100% 同步）
 * 首次加载 data/seed.json（296 条真实记录），后续所有 CRUD 操作持久化至 localStorage。
 */
(function () {
  const STORAGE_KEY = "frameledger-oss-db-v1";

  const GENRES = ["甜宠", "都市逆袭", "古装权谋", "悬疑反转", "年代轻喜", "职场现实"];
  const CHANNELS = ["女频", "男频", "全龄"];
  const STAGES = ["筹备立项", "开机拍摄", "后期剪辑", "投流测试", "红果热播", "已收官"];
  const TIERS = ["S", "A", "B"];
  const SCHEDULE_STATUSES = ["待拍摄", "拍摄中", "已杀青", "延期"];
  const BUDGET_CATEGORIES = [
    "剧本版权",
    "主演片酬",
    "服化道置景",
    "摄影灯光器材",
    "后期剪辑特效",
    "宣发投流素材",
  ];
  const COVER_PALETTES = {
    cinnabar: { bg: "#241312", accent: "#C83226", sub: "#E6B8A2", grid: "rgba(244,241,234,0.10)" },
    ink: { bg: "#14171D", accent: "#4F6D8C", sub: "#CBD5E1", grid: "rgba(244,241,234,0.09)" },
    amber: { bg: "#231B12", accent: "#C47A2C", sub: "#EDD8B8", grid: "rgba(244,241,234,0.10)" },
    jade: { bg: "#121E1B", accent: "#2E7D67", sub: "#B9DFD3", grid: "rgba(244,241,234,0.09)" },
    ochre: { bg: "#221914", accent: "#A65E38", sub: "#E6CDBB", grid: "rgba(244,241,234,0.10)" },
    slate: { bg: "#191A1F", accent: "#767268", sub: "#D6D2C9", grid: "rgba(244,241,234,0.09)" },
  };

  let state = { studios: [], dramas: [], shoot_schedules: [], budget_entries: [] };
  let seedCache = null;

  function round2(n) {
    return Math.round((Number(n) || 0) * 100) / 100;
  }

  function round1(n) {
    return Math.round((Number(n) || 0) * 10) / 10;
  }

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (_e) {}
  }

  async function init() {
    const resp = await fetch("./data/seed.json");
    seedCache = await resp.json();
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.dramas) && Array.isArray(parsed.studios)) {
          state = parsed;
          return;
        }
      }
    } catch (_e) {}
    state = JSON.parse(JSON.stringify(seedCache));
    saveState();
  }

  function resetDemo() {
    if (!seedCache) return;
    state = JSON.parse(JSON.stringify(seedCache));
    saveState();
  }

  function nextId(list) {
    return list.reduce((m, x) => Math.max(m, Number(x.id) || 0), 0) + 1;
  }

  function enrichDrama(raw) {
    const studio = state.studios.find((s) => s.id === raw.studio_id) || null;
    const schedules = state.shoot_schedules
      .filter((s) => s.drama_id === raw.id)
      .sort((a, b) => a.shoot_day - b.shoot_day);
    const budget_entries = state.budget_entries
      .filter((b) => b.drama_id === raw.id)
      .sort((a, b) => String(b.spent_date).localeCompare(String(a.spent_date)));

    const planned = round2(raw.budget_planned);
    const actual_cost = round2(budget_entries.reduce((acc, e) => acc + Number(e.actual_amount || 0), 0));
    const revenue = round2(raw.revenue_actual);
    const budget_utilization = planned > 0 ? round1((actual_cost / planned) * 100) : 0;
    const overrun_rate = planned > 0 ? round1(((actual_cost - planned) / planned) * 100) : 0;
    const is_over_budget = actual_cost > planned;
    const basis = actual_cost > 0 ? actual_cost : planned;
    const net_roi = basis > 0 && revenue > 0 ? round2(revenue / basis) : 0;
    const net_profit = round2(revenue - actual_cost);
    const schedule_total = schedules.length;
    const schedule_completed = schedules.filter((s) => s.status === "已杀青").length;
    const schedule_delayed = schedules.filter((s) => s.status === "延期").length;
    const schedule_progress = schedule_total > 0 ? round1((schedule_completed / schedule_total) * 100) : 0;

    return {
      ...raw,
      budget_planned: planned,
      revenue_actual: revenue,
      studio,
      studio_name: studio ? studio.name : "",
      schedules,
      budget_entries,
      actual_cost,
      budget_utilization,
      overrun_rate,
      is_over_budget,
      net_roi,
      net_profit,
      schedule_total,
      schedule_completed,
      schedule_delayed,
      schedule_progress,
    };
  }

  function getAllDramas() {
    return state.dramas.map(enrichDrama);
  }

  function getDrama(id) {
    const raw = state.dramas.find((d) => d.id === Number(id));
    return raw ? enrichDrama(raw) : null;
  }

  function listDramas({ q = "", genre = "", channel = "", stage = "", studio_id = "", sort = "heat_desc" } = {}) {
    let items = getAllDramas();
    const kw = q.trim().toLowerCase();
    if (kw) {
      items = items.filter(
        (d) =>
          d.title.toLowerCase().includes(kw) ||
          d.drama_code.toLowerCase().includes(kw) ||
          (d.logline || "").toLowerCase().includes(kw) ||
          (d.studio_name || "").toLowerCase().includes(kw)
      );
    }
    if (genre) items = items.filter((d) => d.genre === genre);
    if (channel) items = items.filter((d) => d.channel === channel);
    if (stage) items = items.filter((d) => d.stage === stage);
    if (studio_id) items = items.filter((d) => String(d.studio_id) === String(studio_id));

    const sorters = {
      heat_desc: (a, b) => b.hongguo_heat - a.hongguo_heat || b.revenue_actual - a.revenue_actual,
      roi_desc: (a, b) => b.net_roi - a.net_roi || b.revenue_actual - a.revenue_actual,
      budget_desc: (a, b) => b.budget_planned - a.budget_planned,
      overrun_desc: (a, b) => b.overrun_rate - a.overrun_rate,
      date_desc: (a, b) => String(b.start_date).localeCompare(String(a.start_date)) || b.id - a.id,
      code_asc: (a, b) => String(a.drama_code).localeCompare(String(b.drama_code)),
    };
    items.sort(sorters[sort] || sorters.heat_desc);
    return items;
  }

  function validateDrama(data, editingId = null) {
    const code = (data.drama_code || "").trim().toUpperCase();
    if (code.length < 3 || code.length > 32) throw new Error("剧目编号长度须为 3~32 位");
    if (state.dramas.some((d) => d.drama_code.toUpperCase() === code && d.id !== editingId)) {
      throw new Error(`剧目编号「${code}」已存在，请更换唯一编号`);
    }
    const title = (data.title || "").trim();
    if (!title) throw new Error("请填写短剧名称");
    const episodes = parseInt(data.episodes, 10);
    if (!Number.isInteger(episodes) || episodes < 10 || episodes > 200) {
      throw new Error("总集数须为 10 至 200 之间的整数");
    }
    const budget = round2(data.budget_planned);
    if (!(budget > 0)) throw new Error("核定预算必须大于 0 万元");
    const start_date = (data.start_date || "").trim();
    if (!start_date) throw new Error("请填写开机日期");
    const release_date = (data.release_date || "").trim() || null;
    if (release_date && release_date < start_date) {
      throw new Error("红果上线日期不能早于开机日期");
    }
    return {
      drama_code: code,
      title,
      genre: GENRES.includes(data.genre) ? data.genre : "甜宠",
      channel: CHANNELS.includes(data.channel) ? data.channel : "女频",
      episodes,
      stage: STAGES.includes(data.stage) ? data.stage : "筹备立项",
      start_date,
      release_date,
      budget_planned: budget,
      hongguo_heat: Math.max(0, parseInt(data.hongguo_heat || 0, 10) || 0),
      favorites_count: Math.max(0, parseInt(data.favorites_count || 0, 10) || 0),
      revenue_actual: Math.max(0, round2(data.revenue_actual || 0)),
      studio_id: parseInt(data.studio_id, 10),
      logline: (data.logline || "").trim(),
      cover_palette: COVER_PALETTES[data.cover_palette] ? data.cover_palette : "cinnabar",
    };
  }

  function createDrama(data) {
    const cleaned = validateDrama(data);
    const record = { id: nextId(state.dramas), ...cleaned };
    state.dramas.push(record);
    saveState();
    return enrichDrama(record);
  }

  function updateDrama(id, data) {
    const idx = state.dramas.findIndex((d) => d.id === Number(id));
    if (idx < 0) throw new Error("未找到对应短剧档案");
    const cleaned = validateDrama(data, Number(id));
    state.dramas[idx] = { ...state.dramas[idx], ...cleaned };
    saveState();
    return enrichDrama(state.dramas[idx]);
  }

  function deleteDrama(id) {
    const target = state.dramas.find((d) => d.id === Number(id));
    if (!target) throw new Error("未找到对应短剧档案");
    state.dramas = state.dramas.filter((d) => d.id !== Number(id));
    state.shoot_schedules = state.shoot_schedules.filter((s) => s.drama_id !== Number(id));
    state.budget_entries = state.budget_entries.filter((b) => b.drama_id !== Number(id));
    saveState();
    return target.title;
  }

  function listStudios() {
    const dramas = getAllDramas();
    const tierRank = { S: 3, A: 2, B: 1 };
    return state.studios
      .map((s) => {
        const mine = dramas.filter((d) => d.studio_id === s.id);
        const rel = mine.filter((d) => d.revenue_actual > 0);
        return {
          ...s,
          drama_count: mine.length,
          total_planned_budget: round2(mine.reduce((a, x) => a + x.budget_planned, 0)),
          total_revenue: round2(mine.reduce((a, x) => a + x.revenue_actual, 0)),
          avg_roi: rel.length ? round2(rel.reduce((a, x) => a + x.net_roi, 0) / rel.length) : 0,
        };
      })
      .sort((a, b) => (tierRank[b.tier] || 0) - (tierRank[a.tier] || 0) || a.id - b.id);
  }

  function createStudio(data) {
    const name = (data.name || "").trim();
    if (!name) throw new Error("请填写厂牌名称");
    if (state.studios.some((s) => s.name === name)) throw new Error(`承制厂牌「${name}」已存在`);
    const rec = {
      id: nextId(state.studios),
      name,
      producer: (data.producer || "").trim(),
      lead_director: (data.lead_director || "").trim(),
      city: (data.city || "").trim(),
      tier: TIERS.includes(data.tier) ? data.tier : "A",
      contact: (data.contact || "").trim(),
      notes: (data.notes || "").trim(),
    };
    state.studios.push(rec);
    saveState();
    return rec;
  }

  function updateStudio(id, data) {
    const idx = state.studios.findIndex((s) => s.id === Number(id));
    if (idx < 0) throw new Error("未找到对应厂牌");
    const name = (data.name || "").trim();
    if (state.studios.some((s) => s.name === name && s.id !== Number(id))) {
      throw new Error(`承制厂牌「${name}」已存在`);
    }
    state.studios[idx] = {
      ...state.studios[idx],
      name,
      producer: (data.producer || "").trim(),
      lead_director: (data.lead_director || "").trim(),
      city: (data.city || "").trim(),
      tier: TIERS.includes(data.tier) ? data.tier : "A",
      contact: (data.contact || "").trim(),
      notes: (data.notes || "").trim(),
    };
    saveState();
    return state.studios[idx];
  }

  function deleteStudio(id) {
    const target = state.studios.find((s) => s.id === Number(id));
    if (!target) throw new Error("未找到对应厂牌");
    const linked = state.dramas.filter((d) => d.studio_id === Number(id)).length;
    if (linked > 0) {
      throw new Error(`厂牌「${target.name}」名下仍有 ${linked} 部关联短剧，请先转移或删除相关剧目后再移除`);
    }
    state.studios = state.studios.filter((s) => s.id !== Number(id));
    saveState();
    return target.name;
  }

  function listSchedules({ status = "", drama_id = "" } = {}) {
    const dramaMap = Object.fromEntries(state.dramas.map((d) => [d.id, d]));
    let items = state.shoot_schedules.map((s) => ({
      ...s,
      drama: dramaMap[s.drama_id] || null,
    }));
    if (status) items = items.filter((s) => s.status === status);
    if (drama_id) items = items.filter((s) => String(s.drama_id) === String(drama_id));
    items.sort((a, b) => String(b.shoot_date).localeCompare(String(a.shoot_date)) || b.id - a.id);
    return items;
  }

  function createSchedule(dramaId, data) {
    const rec = {
      id: nextId(state.shoot_schedules),
      drama_id: Number(dramaId),
      shoot_day: Math.max(1, parseInt(data.shoot_day || 1, 10)),
      shoot_date: (data.shoot_date || "").trim(),
      scene_range: (data.scene_range || "").trim(),
      location: (data.location || "").trim(),
      lead_crew: (data.lead_crew || "").trim(),
      status: SCHEDULE_STATUSES.includes(data.status) ? data.status : "待拍摄",
      notes: (data.notes || "").trim(),
    };
    if (!rec.shoot_date || !rec.scene_range || !rec.location || !rec.lead_crew) {
      throw new Error("请完整填写日期、场次、取景地与统筹信息");
    }
    state.shoot_schedules.push(rec);
    saveState();
    return rec;
  }

  function updateScheduleStatus(id, status) {
    const s = state.shoot_schedules.find((x) => x.id === Number(id));
    if (!s) throw new Error("未找到通告");
    s.status = SCHEDULE_STATUSES.includes(status) ? status : s.status;
    saveState();
    return s;
  }

  function deleteSchedule(id) {
    state.shoot_schedules = state.shoot_schedules.filter((x) => x.id !== Number(id));
    saveState();
  }

  function createBudgetEntry(dramaId, data) {
    const actual = round2(data.actual_amount);
    if (!(actual > 0)) throw new Error("实支金额必须大于 0 万元");
    const rec = {
      id: nextId(state.budget_entries),
      drama_id: Number(dramaId),
      category: BUDGET_CATEGORIES.includes(data.category) ? data.category : BUDGET_CATEGORIES[0],
      planned_amount: Math.max(0, round2(data.planned_amount || 0)),
      actual_amount: actual,
      spent_date: (data.spent_date || "").trim(),
      handler: (data.handler || "").trim(),
      voucher_note: (data.voucher_note || "").trim() || "在线成本核算单",
    };
    if (!rec.spent_date || !rec.handler) throw new Error("请填写日期与经办人");
    state.budget_entries.push(rec);
    saveState();
    return rec;
  }

  function deleteBudgetEntry(id) {
    state.budget_entries = state.budget_entries.filter((x) => x.id !== Number(id));
    saveState();
  }

  function getHomeSummary() {
    const all = getAllDramas();
    const activeSet = new Set(["筹备立项", "开机拍摄", "后期剪辑", "投流测试", "红果热播"]);
    const total_planned = round2(all.reduce((a, d) => a + d.budget_planned, 0));
    const total_actual = round2(all.reduce((a, d) => a + d.actual_cost, 0));
    const over_budget_count = all.filter((d) => d.is_over_budget).length;
    const released = all.filter((d) => d.hongguo_heat > 0);
    const monetized = all.filter((d) => d.revenue_actual > 0);

    const featuredCandidates = all.filter((d) => d.stage === "红果热播" || d.stage === "已收官");
    const pool = featuredCandidates.length ? featuredCandidates : all;
    const featured_drama = [...pool].sort(
      (a, b) => (b.hongguo_heat * 0.65 + b.net_roi * 900) - (a.hongguo_heat * 0.65 + a.net_roi * 900)
    )[0] || null;

    const scrub_series = [...monetized].sort((a, b) => b.hongguo_heat - a.hongguo_heat).slice(0, 14);
    const order = { 开机拍摄: 1, 红果热播: 2, 投流测试: 3, 后期剪辑: 4, 已收官: 5, 筹备立项: 6 };
    const spotlight = [...all]
      .sort((a, b) => (order[a.stage] || 9) - (order[b.stage] || 9) || b.hongguo_heat - a.hongguo_heat)
      .slice(0, 6);

    return {
      kpis: {
        total_dramas: all.length,
        active_count: all.filter((d) => activeSet.has(d.stage)).length,
        shooting_count: all.filter((d) => d.stage === "开机拍摄").length,
        total_planned,
        total_actual,
        exec_rate: total_planned > 0 ? round1((total_actual / total_planned) * 100) : 0,
        over_budget_count,
        peak_heat: released.length ? Math.max(...released.map((d) => d.hongguo_heat)) : 0,
        avg_heat: released.length ? Math.round(released.reduce((a, d) => a + d.hongguo_heat, 0) / released.length) : 0,
        total_revenue: round2(monetized.reduce((a, d) => a + d.revenue_actual, 0)),
        avg_roi: monetized.length ? round2(monetized.reduce((a, d) => a + d.net_roi, 0) / monetized.length) : 0,
      },
      featured_drama,
      scrub_series,
      spotlight,
    };
  }

  function getDashboardAnalytics({ genre = "", channel = "", stage = "" } = {}) {
    const dramas = listDramas({ genre, channel, stage, sort: "date_desc" });
    const total_planned = round2(dramas.reduce((a, d) => a + d.budget_planned, 0));
    const total_actual = round2(dramas.reduce((a, d) => a + d.actual_cost, 0));
    const total_revenue = round2(dramas.reduce((a, d) => a + d.revenue_actual, 0));
    const heated = dramas.filter((d) => d.hongguo_heat > 0);
    const monetized = dramas.filter((d) => d.revenue_actual > 0);

    const top10 = [...dramas].sort((a, b) => b.actual_cost - a.actual_cost || b.budget_planned - a.budget_planned).slice(0, 10);
    const budget_vs_actual = {
      ids: top10.map((d) => d.id),
      full_titles: top10.map((d) => d.title),
      planned: top10.map((d) => d.budget_planned),
      actual: top10.map((d) => d.actual_cost),
      overrun_rates: top10.map((d) => d.overrun_rate),
      is_over: top10.map((d) => d.is_over_budget),
    };

    const mMap = {};
    dramas.forEach((d) => {
      if (d.release_date) {
        const mk = String(d.release_date).slice(0, 7);
        if (!mMap[mk]) mMap[mk] = [];
        mMap[mk].push(d);
      }
    });
    const months = Object.keys(mMap).sort();
    const monthly_trend = {
      months,
      avg_heat: months.map((m) => Math.round(mMap[m].reduce((a, x) => a + x.hongguo_heat, 0) / mMap[m].length)),
      total_revenue: months.map((m) => round2(mMap[m].reduce((a, x) => a + x.revenue_actual, 0))),
    };

    const catTotals = Object.fromEntries(BUDGET_CATEGORIES.map((c) => [c, 0]));
    dramas.forEach((d) => {
      d.budget_entries.forEach((e) => {
        if (catTotals[e.category] !== undefined) catTotals[e.category] += Number(e.actual_amount || 0);
      });
    });
    const cost_structure = BUDGET_CATEGORIES.filter((c) => catTotals[c] > 0).map((c) => ({
      name: c,
      value: round2(catTotals[c]),
    }));

    const roi_scatter = heated.map((d) => ({
      id: d.id,
      code: d.drama_code,
      title: d.title,
      genre: d.genre,
      stage: d.stage,
      actual_cost: d.actual_cost > 0 ? d.actual_cost : d.budget_planned,
      heat: d.hongguo_heat,
      roi: d.net_roi,
      revenue: d.revenue_actual,
    }));

    const radar_series = [];
    GENRES.forEach((g) => {
      const items = dramas.filter((d) => d.genre === g);
      if (!items.length) return;
      const gh = items.filter((x) => x.hongguo_heat > 0);
      const gm = items.filter((x) => x.revenue_actual > 0);
      const avgH = gh.length ? gh.reduce((a, x) => a + x.hongguo_heat, 0) / gh.length : 0;
      const avgR = gm.length ? gm.reduce((a, x) => a + x.net_roi, 0) / gm.length : 0;
      const avgF = gh.length ? gh.reduce((a, x) => a + x.favorites_count, 0) / gh.length : 0;
      const avgCtrl = items.reduce((a, x) => a + Math.max(35, Math.min(100, 100 - Math.max(0, x.overrun_rate) * 2.4)), 0) / items.length;
      const totSch = items.reduce((a, x) => a + x.schedule_total, 0);
      const delSch = items.reduce((a, x) => a + x.schedule_delayed, 0);
      const ontime = totSch > 0 ? round1(((totSch - delSch) / totSch) * 100) : 85;
      radar_series.push({
        name: g,
        count: items.length,
        value: [
          round1(Math.min(100, (avgH / 8000) * 100)),
          round1(Math.min(100, (avgR / 5) * 100)),
          round1(avgCtrl),
          ontime,
          round1(Math.min(100, (avgF / 360) * 100)),
        ],
      });
    });

    return {
      summary: {
        matched_count: dramas.length,
        total_planned,
        total_actual,
        total_revenue,
        over_budget_count: dramas.filter((d) => d.is_over_budget).length,
        avg_heat: heated.length ? Math.round(heated.reduce((a, d) => a + d.hongguo_heat, 0) / heated.length) : 0,
        avg_roi: monetized.length ? round2(monetized.reduce((a, d) => a + d.net_roi, 0) / monetized.length) : 0,
      },
      budget_vs_actual,
      monthly_trend,
      cost_structure,
      roi_scatter,
      genre_radar: {
        indicators: [
          { name: "红果热度", max: 100 },
          { name: "分账 ROI", max: 100 },
          { name: "成本控管", max: 100 },
          { name: "通告准点", max: 100 },
          { name: "追剧转化", max: 100 },
        ],
        series: radar_series,
      },
    };
  }

  function getDramaCostBreakdown(drama) {
    const pMap = Object.fromEntries(BUDGET_CATEGORIES.map((c) => [c, 0]));
    const aMap = Object.fromEntries(BUDGET_CATEGORIES.map((c) => [c, 0]));
    drama.budget_entries.forEach((e) => {
      if (pMap[e.category] !== undefined) {
        pMap[e.category] += Number(e.planned_amount || 0);
        aMap[e.category] += Number(e.actual_amount || 0);
      }
    });
    return {
      categories: BUDGET_CATEGORIES,
      planned: BUDGET_CATEGORIES.map((c) => round2(pMap[c])),
      actual: BUDGET_CATEGORIES.map((c) => round2(aMap[c])),
    };
  }

  function exportCsv(dramas) {
    const header = ["剧目编号", "短剧名称", "题材赛道", "频向", "总集数", "制片阶段", "承制厂牌", "开机日期", "上线日期", "核定预算(万)", "实际支出(万)", "超支率(%)", "红果热度(万)", "累计分账(万)", "净ROI"];
    const esc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const rows = dramas.map((d) =>
      [d.drama_code, d.title, d.genre, d.channel, d.episodes, d.stage, d.studio_name, d.start_date, d.release_date || "", d.budget_planned.toFixed(2), d.actual_cost.toFixed(2), d.overrun_rate.toFixed(1), d.hongguo_heat, d.revenue_actual.toFixed(2), d.net_roi.toFixed(2)]
        .map(esc)
        .join(",")
    );
    const blob = new Blob(["\ufeff" + [header.join(","), ...rows].join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "frameledger_hongguo_dramas.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  window.FLStore = {
    GENRES,
    CHANNELS,
    STAGES,
    TIERS,
    SCHEDULE_STATUSES,
    BUDGET_CATEGORIES,
    COVER_PALETTES,
    init,
    resetDemo,
    getAllDramas,
    getDrama,
    listDramas,
    createDrama,
    updateDrama,
    deleteDrama,
    listStudios,
    createStudio,
    updateStudio,
    deleteStudio,
    listSchedules,
    createSchedule,
    updateScheduleStatus,
    deleteSchedule,
    createBudgetEntry,
    deleteBudgetEntry,
    getHomeSummary,
    getDashboardAnalytics,
    getDramaCostBreakdown,
    exportCsv,
  };
})();
