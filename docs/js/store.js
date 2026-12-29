/**
 * FrameLedger v3.0.0（Stage 4）浏览器端关系型数据引擎
 * 与 Flask/SQLite 7 表 418 条、10 页、7 图及审计留痕快照口径 100% 同步。
 */
(function () {
  const STORAGE_KEY = "frameledger-oss-db-v3";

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
  const REGULATORY_TIERS = ["三类-平台自审", "二类-省局审核", "一类-重点提级"];
  const AUDIT_STATUSES = ["待自检", "平台初审", "省局复审", "审定通过", "需整改"];
  const AUDIT_CHECKS = {
    check_anti_vulgar: "反低俗霸总与拜金炫富",
    check_elder_friendly: "中老年正向价值",
    check_minor_safe: "未成年人保护",
    check_no_addiction: "无诱导沉迷营销",
  };
  const AI_PROOFS = {
    ai_proof_console: "AI 工具操作台录屏/截图",
    ai_proof_assets: "资产列表与剧集列表",
    ai_proof_prompts: "分集与分镜提示词",
    ai_proof_clips: "少量分镜片段播放",
  };
  const ENTITY_LABELS = {
    drama: "剧目",
    studio: "厂牌",
    schedule: "通告",
    budget: "成本",
    compliance: "合规",
    revenue: "回款",
  };
  const ACTION_LABELS = {
    create: "新增",
    update: "更新",
    delete: "移除",
    status_change: "状态变更",
    tier_escalated: "越线提级",
  };
  const REVENUE_CHANNELS = ["IAA广告分账", "保底买断", "阶梯激励", "版权二轮"];
  const REVENUE_STATUSES = ["已到账", "对账中"];
  const COVER_PALETTES = {
    cinnabar: { bg: "#241312", accent: "#C83226", sub: "#E6B8A2", grid: "rgba(244,241,234,0.10)" },
    ink: { bg: "#14171D", accent: "#4F6D8C", sub: "#CBD5E1", grid: "rgba(244,241,234,0.09)" },
    amber: { bg: "#231B12", accent: "#C47A2C", sub: "#EDD8B8", grid: "rgba(244,241,234,0.10)" },
    jade: { bg: "#121E1B", accent: "#2E7D67", sub: "#B9DFD3", grid: "rgba(244,241,234,0.09)" },
    ochre: { bg: "#221914", accent: "#A65E38", sub: "#E6CDBB", grid: "rgba(244,241,234,0.09)" },
    slate: { bg: "#191A1F", accent: "#767268", sub: "#D6D2C9", grid: "rgba(244,241,234,0.09)" },
  };

  let state = {
    studios: [],
    dramas: [],
    shoot_schedules: [],
    budget_entries: [],
    compliance_audits: [],
    revenue_entries: [],
    audit_logs: [],
  };
  let seedCache = null;

  function round2(n) {
    return Math.round((Number(n) || 0) * 100) / 100;
  }

  function round1(n) {
    return Math.round((Number(n) || 0) * 10) / 10;
  }

  function nowIso() {
    return new Date().toISOString().slice(0, 19).replace("T", " ");
  }

  function toBool(v) {
    return v === true || v === 1 || v === "1" || v === "true" || v === "on";
  }

  function computeRegulatoryTier(amountWan, isSpecial) {
    if (toBool(isSpecial) || Number(amountWan) >= 300) return REGULATORY_TIERS[2];
    return Number(amountWan) >= 100 ? REGULATORY_TIERS[1] : REGULATORY_TIERS[0];
  }

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (_e) {}
  }

  function nextId(list) {
    return list.reduce((m, x) => Math.max(m, Number(x.id) || 0), 0) + 1;
  }

  function appendLog(drama, entity_type, action, actor, summary) {
    if (!state.audit_logs) state.audit_logs = [];
    state.audit_logs.push({
      id: nextId(state.audit_logs),
      drama_id: drama ? drama.id : null,
      drama_code: drama ? drama.drama_code : "",
      drama_title: drama ? drama.title : "",
      entity_type,
      action,
      actor: actor || "制片组",
      summary,
      created_at: nowIso(),
    });
  }

  async function init() {
    const resp = await fetch("./data/seed.json");
    seedCache = await resp.json();
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (
          parsed &&
          Array.isArray(parsed.dramas) &&
          Array.isArray(parsed.studios) &&
          Array.isArray(parsed.compliance_audits) &&
          Array.isArray(parsed.revenue_entries)
        ) {
          state = parsed;
          if (!Array.isArray(state.audit_logs)) state.audit_logs = [];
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

  function ensureComplianceRecord(drama) {
    let audit = state.compliance_audits.find((c) => c.drama_id === drama.id);
    if (!audit) {
      audit = {
        id: nextId(state.compliance_audits),
        drama_id: drama.id,
        filing_code: "待申领",
        planned_tier: computeRegulatoryTier(drama.budget_planned, drama.is_special),
        audit_status: "待自检",
        check_anti_vulgar: 1,
        check_elder_friendly: 1,
        check_minor_safe: 1,
        check_no_addiction: 1,
        ai_proof_console: 0,
        ai_proof_assets: 0,
        ai_proof_prompts: 0,
        ai_proof_clips: 0,
        ai_proof_ref: "",
        reviewer: "待指派",
        review_notes: "",
        updated_at: nowIso(),
      };
      state.compliance_audits.push(audit);
    }
    return audit;
  }

  function enrichAudit(rawDrama, actualCost, rawAudit) {
    const is_special = toBool(rawDrama.is_special);
    const has_ai_content = toBool(rawDrama.has_ai_content);
    const min_episode_seconds = Number(rawDrama.min_episode_seconds || 60);
    const planned_tier = computeRegulatoryTier(rawDrama.budget_planned, is_special);
    const actual_tier = computeRegulatoryTier(actualCost, is_special);
    const current_tier = computeRegulatoryTier(Math.max(Number(rawDrama.budget_planned), actualCost), is_special);
    const tier_escalation_warning = current_tier !== planned_tier;
    const threshold = current_tier === REGULATORY_TIERS[2] ? 300 : 100;
    const tier_escalation_message = tier_escalation_warning
      ? `实际支出 ${actualCost.toFixed(2)} 万元，已达到 ${threshold} 万元门槛。须由${planned_tier}提级至${current_tier}，并同步顺延排期。`
      : "";

    const proofKeys = Object.keys(AI_PROOFS);
    const proofDone = proofKeys.filter((k) => toBool(rawAudit[k])).length;
    const duration_ok = min_episode_seconds >= 60;
    const ai_proof_complete = !has_ai_content || proofDone === proofKeys.length;
    const blocked_reasons = [];
    if (!duration_ok) blocked_reasons.push(`单集 ${min_episode_seconds} 秒（不足 60 秒）`);
    if (!ai_proof_complete) blocked_reasons.push(`AI 制作证明未齐（${proofDone}/4）`);
    const is_submission_blocked = blocked_reasons.length > 0;

    return {
      ...rawAudit,
      drama_id: rawDrama.id,
      drama_title: rawDrama.title,
      drama_code: rawDrama.drama_code,
      budget_planned: round2(rawDrama.budget_planned),
      actual_cost: actualCost,
      is_special,
      has_ai_content,
      min_episode_seconds,
      planned_tier,
      actual_tier,
      current_tier,
      tier_escalation_warning,
      tier_escalation_message,
      check_anti_vulgar: toBool(rawAudit.check_anti_vulgar),
      check_elder_friendly: toBool(rawAudit.check_elder_friendly),
      check_minor_safe: toBool(rawAudit.check_minor_safe),
      check_no_addiction: toBool(rawAudit.check_no_addiction),
      ai_proof_console: toBool(rawAudit.ai_proof_console),
      ai_proof_assets: toBool(rawAudit.ai_proof_assets),
      ai_proof_prompts: toBool(rawAudit.ai_proof_prompts),
      ai_proof_clips: toBool(rawAudit.ai_proof_clips),
      ai_proof_done: proofDone,
      duration_ok,
      ai_proof_complete,
      is_submission_blocked,
      blocked_reasons,
    };
  }

  function enrichDrama(raw) {
    const studio = state.studios.find((s) => s.id === raw.studio_id) || null;
    const schedules = state.shoot_schedules
      .filter((s) => s.drama_id === raw.id)
      .sort((a, b) => a.shoot_day - b.shoot_day);
    const budget_entries = state.budget_entries
      .filter((b) => b.drama_id === raw.id)
      .sort((a, b) => String(b.spent_date).localeCompare(String(a.spent_date)) || b.id - a.id);
    const revenue_entries = state.revenue_entries
      .filter((r) => r.drama_id === raw.id)
      .sort((a, b) => String(b.settlement_month).localeCompare(String(a.settlement_month)) || String(b.settled_date).localeCompare(String(a.settled_date)) || b.id - a.id);
    const audit_logs = (state.audit_logs || [])
      .filter((l) => l.drama_id === raw.id)
      .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)) || b.id - a.id);

    const planned = round2(raw.budget_planned);
    const actual_cost = round2(budget_entries.reduce((acc, e) => acc + Number(e.actual_amount || 0), 0));
    const budget_variance = round2(actual_cost - planned);
    const revenue = round2(raw.revenue_actual);
    const revenue_received = round2(revenue_entries.filter((e) => e.status === "已到账").reduce((a, e) => a + Number(e.amount || 0), 0));
    const revenue_reconciling = round2(revenue_entries.filter((e) => e.status === "对账中").reduce((a, e) => a + Number(e.amount || 0), 0));
    const revenue_collection_rate = revenue > 0 && revenue_entries.length ? round2((revenue_received / revenue) * 100) : 0;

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

    const rawAudit = ensureComplianceRecord(raw);
    const compliance = enrichAudit(raw, actual_cost, rawAudit);

    return {
      ...raw,
      is_special: toBool(raw.is_special),
      has_ai_content: toBool(raw.has_ai_content),
      min_episode_seconds: Number(raw.min_episode_seconds || 60),
      budget_planned: planned,
      budget_variance,
      revenue_actual: revenue,
      revenue_received,
      revenue_reconciling,
      revenue_collection_rate,
      studio,
      studio_name: studio ? studio.name : "",
      schedules,
      budget_entries,
      revenue_entries,
      audit_logs,
      compliance,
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
      planned_tier: compliance.planned_tier,
      current_tier: compliance.current_tier,
      tier_escalation_warning: compliance.tier_escalation_warning,
      tier_escalation_message: compliance.tier_escalation_message,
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
    const minSec = parseInt(data.min_episode_seconds || 60, 10);
    if (!Number.isInteger(minSec) || minSec < 15 || minSec > 600) {
      throw new Error("单集最短时长须为 15 至 600 秒之间的整数");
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
      min_episode_seconds: minSec,
      has_ai_content: toBool(data.has_ai_content) ? 1 : 0,
      is_special: toBool(data.is_special) ? 1 : 0,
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
    const record = { id: nextId(state.dramas), ...cleaned, created_at: nowIso(), updated_at: nowIso() };
    state.dramas.push(record);
    ensureComplianceRecord(record);
    appendLog(record, "drama", "create", "制片组", `新建剧目立项，核定预算 ${record.budget_planned.toFixed(2)} 万元`);
    saveState();
    return enrichDrama(record);
  }

  function updateDrama(id, data) {
    const idx = state.dramas.findIndex((d) => d.id === Number(id));
    if (idx < 0) throw new Error("未找到对应短剧档案");
    const hasRev = state.revenue_entries.some((r) => r.drama_id === Number(id));
    const cleaned = validateDrama(data, Number(id));
    if (hasRev) {
      cleaned.revenue_actual = state.dramas[idx].revenue_actual;
    }
    state.dramas[idx] = { ...state.dramas[idx], ...cleaned, updated_at: nowIso() };
    const audit = ensureComplianceRecord(state.dramas[idx]);
    audit.planned_tier = computeRegulatoryTier(cleaned.budget_planned, cleaned.is_special);
    appendLog(state.dramas[idx], "drama", "update", "制片组", `更新档案，阶段 ${cleaned.stage}，预算 ${cleaned.budget_planned.toFixed(2)} 万元`);
    saveState();
    return enrichDrama(state.dramas[idx]);
  }

  function deleteDrama(id) {
    const numId = Number(id);
    const target = state.dramas.find((d) => d.id === numId);
    if (!target) throw new Error("未找到对应短剧档案");
    // Stage 4：删剧后保留审计日志快照（将 drama_id 置空，保留原 drama_code / drama_title）
    appendLog(target, "drama", "delete", "制片组", `移除短剧《${target.title}》及关联通告、成本、合规与回款明细`);
    (state.audit_logs || []).forEach((l) => {
      if (l.drama_id === numId) l.drama_id = null;
    });
    state.dramas = state.dramas.filter((d) => d.id !== numId);
    state.shoot_schedules = state.shoot_schedules.filter((s) => s.drama_id !== numId);
    state.budget_entries = state.budget_entries.filter((b) => b.drama_id !== numId);
    state.compliance_audits = state.compliance_audits.filter((c) => c.drama_id !== numId);
    state.revenue_entries = state.revenue_entries.filter((r) => r.drama_id !== numId);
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
    appendLog(null, "studio", "create", rec.producer || "制片组", `登记承制厂牌「${rec.name}」（${rec.tier} 级）`);
    saveState();
    return rec;
  }

  function deleteStudio(id) {
    const target = state.studios.find((s) => s.id === Number(id));
    if (!target) throw new Error("未找到对应厂牌");
    const linked = state.dramas.filter((d) => d.studio_id === Number(id)).length;
    if (linked > 0) {
      throw new Error(`厂牌「${target.name}」名下仍有 ${linked} 部关联短剧，请先转移或删除相关剧目后再移除`);
    }
    state.studios = state.studios.filter((s) => s.id !== Number(id));
    appendLog(null, "studio", "delete", "制片组", `移除承制厂牌「${target.name}」`);
    saveState();
    return target.name;
  }

  function listSchedules({ status = "", drama_id = "" } = {}) {
    const dramaMap = Object.fromEntries(state.dramas.map((d) => [d.id, d]));
    let items = state.shoot_schedules.map((s) => ({ ...s, drama: dramaMap[s.drama_id] || null }));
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
    const drama = state.dramas.find((d) => d.id === Number(dramaId));
    appendLog(drama, "schedule", "create", rec.lead_crew, `登记第 ${rec.shoot_day} 日通告 ${rec.scene_range}（${rec.location}）`);
    saveState();
    return rec;
  }

  function updateScheduleStatus(id, status) {
    const s = state.shoot_schedules.find((x) => x.id === Number(id));
    if (!s) throw new Error("未找到通告");
    const prev = s.status;
    s.status = SCHEDULE_STATUSES.includes(status) ? status : s.status;
    const drama = state.dramas.find((d) => d.id === s.drama_id);
    appendLog(drama, "schedule", "status_change", s.lead_crew, `第 ${s.shoot_day} 日通告 ${s.scene_range}，${prev} → ${s.status}`);
    saveState();
    return s;
  }

  function deleteSchedule(id) {
    const s = state.shoot_schedules.find((x) => x.id === Number(id));
    state.shoot_schedules = state.shoot_schedules.filter((x) => x.id !== Number(id));
    if (s) {
      const drama = state.dramas.find((d) => d.id === s.drama_id);
      appendLog(drama, "schedule", "delete", s.lead_crew, `删除第 ${s.shoot_day} 日通告 ${s.scene_range}`);
    }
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
      voucher_note: (data.voucher_note || "").trim() || "常规制作核算单",
    };
    if (!rec.spent_date || !rec.handler) throw new Error("请填写日期与经办人");
    const drama = state.dramas.find((d) => d.id === Number(dramaId));
    const beforeCost = round2(state.budget_entries.filter((b) => b.drama_id === Number(dramaId)).reduce((a, x) => a + Number(x.actual_amount || 0), 0));
    const oldTier = drama ? computeRegulatoryTier(Math.max(drama.budget_planned, beforeCost), drama.is_special) : "";
    state.budget_entries.push(rec);
    const afterCost = round2(beforeCost + actual);
    const newTier = drama ? computeRegulatoryTier(Math.max(drama.budget_planned, afterCost), drama.is_special) : "";
    appendLog(drama, "budget", "create", rec.handler, `入账${rec.category} ${actual.toFixed(2)} 万元，累计实支 ${beforeCost.toFixed(2)} → ${afterCost.toFixed(2)} 万元`);
    if (drama && oldTier !== newTier) {
      appendLog(drama, "compliance", "tier_escalated", rec.handler, `【高优先级】实支 ${afterCost.toFixed(2)} 万元，越线提级，${oldTier} → ${newTier}，请安排复审`);
    }
    saveState();
    return rec;
  }

  function deleteBudgetEntry(id) {
    const target = state.budget_entries.find((x) => x.id === Number(id));
    state.budget_entries = state.budget_entries.filter((x) => x.id !== Number(id));
    if (target) {
      const drama = state.dramas.find((d) => d.id === target.drama_id);
      appendLog(drama, "budget", "delete", target.handler, `撤销${target.category} ${Number(target.actual_amount).toFixed(2)} 万元`);
    }
    saveState();
  }

  /* ---------------- 变更审计中心（Stage 4） ---------------- */

  function getAuditSummary() {
    const logs = state.audit_logs || [];
    return {
      total: logs.length,
      priority: logs.filter((l) => l.action === "tier_escalated").length,
      deleted: logs.filter((l) => !l.drama_id && l.drama_code).length,
      entities: new Set(logs.map((l) => l.entity_type)).size,
    };
  }

  function listAuditLogs({ entity_type = "", action = "", q = "", page = 1, per_page = 20 } = {}) {
    const kw = q.trim().toLowerCase();
    let items = [...(state.audit_logs || [])].sort(
      (a, b) => String(b.created_at).localeCompare(String(a.created_at)) || b.id - a.id
    );
    if (entity_type) items = items.filter((l) => l.entity_type === entity_type);
    if (action) items = items.filter((l) => l.action === action);
    if (kw) {
      items = items.filter(
        (l) =>
          (l.drama_code || "").toLowerCase().includes(kw) ||
          (l.drama_title || "").toLowerCase().includes(kw) ||
          (l.actor || "").toLowerCase().includes(kw) ||
          (l.summary || "").toLowerCase().includes(kw)
      );
    }
    const total = items.length;
    if (!per_page) return { total, page: 1, pages: 1, data: items };
    const pages = Math.max(1, Math.ceil(total / per_page));
    const safePage = Math.max(1, Math.min(page, pages));
    return { total, page: safePage, pages, data: items.slice((safePage - 1) * per_page, safePage * per_page) };
  }

  /* ---------------- 合规审核 ---------------- */

  function listCompliance({ q = "", status = "", tier = "", warning = false, rectify = false, blocked = false, ai_only = false } = {}) {
    const rows = getAllDramas().map((d) => d.compliance);
    const alerts = rows.filter((r) => r.tier_escalation_warning);
    const blocked_alerts = rows.filter((r) => r.is_submission_blocked);
    const total = rows.length;
    const approved = rows.filter((r) => r.audit_status === "审定通过").length;
    const rectifyCount = rows.filter((r) => r.audit_status === "需整改").length;
    const allChecked = rows.filter((r) => Object.keys(AUDIT_CHECKS).every((k) => r[k])).length;
    const durationFailed = rows.filter((r) => !r.duration_ok).length;
    const aiMissingProof = rows.filter((r) => r.has_ai_content && !r.ai_proof_complete).length;
    const readyCount = rows.filter((r) => !r.is_submission_blocked).length;

    const summary = {
      total,
      approved,
      pending: total - approved,
      rectify: rectifyCount,
      pass_rate: total ? round1((approved * 100) / total) : 0,
      escalated: alerts.length,
      escalated_100: alerts.filter((r) => r.planned_tier === REGULATORY_TIERS[0]).length,
      all_checked: allChecked,
      all_checked_rate: total ? round1((allChecked * 100) / total) : 0,
      duration_failed: durationFailed,
      ai_missing_proof: aiMissingProof,
      ready: readyCount,
      blocked: blocked_alerts.length,
      ready_rate: total ? round1((readyCount * 100) / total) : 0,
    };

    const kw = q.trim().toLowerCase();
    const items = rows.filter(
      (r) =>
        (!status || r.audit_status === status) &&
        (!tier || r.current_tier === tier) &&
        (!warning || r.tier_escalation_warning) &&
        (!rectify || r.audit_status === "需整改") &&
        (!blocked || r.is_submission_blocked) &&
        (!ai_only || r.has_ai_content) &&
        (!kw ||
          r.drama_title.toLowerCase().includes(kw) ||
          r.drama_code.toLowerCase().includes(kw) ||
          r.filing_code.toLowerCase().includes(kw) ||
          r.reviewer.toLowerCase().includes(kw))
    );
    items.sort((a, b) => Number(b.tier_escalation_warning) - Number(a.tier_escalation_warning) || Number(b.is_submission_blocked) - Number(a.is_submission_blocked) || Number(b.audit_status === "需整改") - Number(a.audit_status === "需整改"));
    return { items, summary, alerts, blocked_alerts };
  }

  function updateCompliance(dramaId, data) {
    const rawDrama = state.dramas.find((d) => d.id === Number(dramaId));
    if (!rawDrama) throw new Error("未找到对应剧目");
    const filing_code = (data.filing_code || "").trim();
    const reviewer = (data.reviewer || "").trim();
    const audit_status = (data.audit_status || "").trim();
    if (!filing_code || filing_code.length > 48) throw new Error("备案号须为 1 至 48 个字符，未备案请填待申领");
    if (!reviewer || reviewer.length > 60) throw new Error("审核责任人须为 1 至 60 个字符");
    if (!AUDIT_STATUSES.includes(audit_status)) throw new Error("审核状态无效");

    const audit = ensureComplianceRecord(rawDrama);
    audit.filing_code = filing_code;
    audit.reviewer = reviewer;
    audit.audit_status = audit_status;
    audit.review_notes = (data.review_notes || "").trim();
    Object.keys(AUDIT_CHECKS).forEach((k) => {
      audit[k] = toBool(data[k]) ? 1 : 0;
    });
    if (toBool(rawDrama.has_ai_content)) {
      Object.keys(AI_PROOFS).forEach((k) => {
        audit[k] = toBool(data[k]) ? 1 : 0;
      });
      audit.ai_proof_ref = (data.ai_proof_ref || "").trim();
    }
    audit.updated_at = nowIso();
    appendLog(rawDrama, "compliance", "update", reviewer, `更新合规状态为「${audit_status}」，备案号 ${filing_code}`);
    saveState();
    return enrichDrama(rawDrama).compliance;
  }

  /* ---------------- 分账回款 ---------------- */

  function syncDramaRevenue(dramaId) {
    const drama = state.dramas.find((d) => d.id === Number(dramaId));
    if (!drama) return;
    const entries = state.revenue_entries.filter((r) => r.drama_id === Number(dramaId));
    drama.revenue_actual = round2(entries.reduce((a, e) => a + Number(e.amount || 0), 0));
    drama.updated_at = nowIso();
  }

  function listRevenues({ q = "", status = "", channel_type = "", drama_id = "" } = {}) {
    const dramaMap = Object.fromEntries(state.dramas.map((d) => [d.id, d]));
    const allItems = state.revenue_entries
      .map((e) => {
        const d = dramaMap[e.drama_id];
        return {
          ...e,
          amount: round2(e.amount),
          drama_title: d ? d.title : "",
          drama_code: d ? d.drama_code : "",
        };
      })
      .sort((a, b) => String(b.settlement_month).localeCompare(String(a.settlement_month)) || String(b.settled_date).localeCompare(String(a.settled_date)) || b.id - a.id);

    const kw = q.trim().toLowerCase();
    const items = allItems.filter(
      (r) =>
        (!status || r.status === status) &&
        (!channel_type || r.channel_type === channel_type) &&
        (!drama_id || String(r.drama_id) === String(drama_id)) &&
        (!kw ||
          r.drama_title.toLowerCase().includes(kw) ||
          r.drama_code.toLowerCase().includes(kw) ||
          r.handler.toLowerCase().includes(kw) ||
          (r.voucher_note || "").toLowerCase().includes(kw))
    );

    const sumOf = (arr) => {
      const total = round2(arr.reduce((a, x) => a + x.amount, 0));
      const received = round2(arr.filter((x) => x.status === "已到账").reduce((a, x) => a + x.amount, 0));
      const reconciling = round2(arr.filter((x) => x.status === "对账中").reduce((a, x) => a + x.amount, 0));
      return { count: arr.length, total_revenue: total, revenue_received: received, revenue_reconciling: reconciling };
    };

    const allDramas = getAllDramas();
    const entryDramaIds = new Set(state.revenue_entries.map((e) => e.drama_id));
    const manual_revenue = round2(allDramas.filter((d) => !entryDramaIds.has(d.id) && d.revenue_actual > 0).reduce((a, d) => a + d.revenue_actual, 0));
    const monetized = allDramas.filter((d) => d.revenue_actual > 0);
    const avgRoi = monetized.length ? round2(monetized.reduce((a, d) => a + d.net_roi, 0) / monetized.length) : 0;
    const gBase = sumOf(allItems);

    return {
      items,
      summary: sumOf(items),
      global_summary: {
        ...gBase,
        total_revenue: round2(gBase.total_revenue + manual_revenue),
        manual_revenue,
        net_roi: avgRoi,
      },
    };
  }

  function createRevenueEntry(dramaId, data) {
    const drama = state.dramas.find((d) => d.id === Number(dramaId));
    if (!drama) throw new Error("请选择所属短剧");
    const month = (data.settlement_month || "").trim();
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(month)) throw new Error("结算账期格式须为 YYYY-MM");
    const channel_type = (data.channel_type || "").trim();
    if (!REVENUE_CHANNELS.includes(channel_type)) throw new Error("分账类型无效");
    const amount = round2(data.amount);
    if (!(amount >= 0.01 && amount <= 50000)) throw new Error("回款金额须介于 0.01 至 50000 万元之间");
    const status = REVENUE_STATUSES.includes(data.status) ? data.status : "已到账";
    const settled_date = (data.settled_date || "").trim();
    if (!settled_date) throw new Error("请填写入账/对账日期");
    const handler = (data.handler || "").trim();
    if (!handler) throw new Error("请填写经办人姓名");

    const rec = {
      id: nextId(state.revenue_entries),
      drama_id: Number(dramaId),
      settlement_month: month,
      channel_type,
      amount,
      status,
      settled_date,
      handler,
      voucher_note: (data.voucher_note || "").trim(),
    };
    state.revenue_entries.push(rec);
    syncDramaRevenue(dramaId);
    appendLog(drama, "revenue", "create", handler, `登记 ${month}「${channel_type}」${amount.toFixed(2)} 万元（${status}）`);
    saveState();
    return rec;
  }

  function toggleRevenueStatus(entryId) {
    const rec = state.revenue_entries.find((e) => e.id === Number(entryId));
    if (!rec) throw new Error("未找到回款记录");
    const prev = rec.status;
    rec.status = rec.status === "已到账" ? "对账中" : "已到账";
    const drama = state.dramas.find((d) => d.id === rec.drama_id);
    appendLog(drama, "revenue", "status_change", rec.handler, `回款 ${rec.settlement_month} ${Number(rec.amount).toFixed(2)} 万，${prev} → ${rec.status}`);
    saveState();
    return rec;
  }

  function deleteRevenueEntry(entryId) {
    const target = state.revenue_entries.find((e) => e.id === Number(entryId));
    if (!target) throw new Error("未找到回款记录");
    state.revenue_entries = state.revenue_entries.filter((e) => e.id !== Number(entryId));
    syncDramaRevenue(target.drama_id);
    const drama = state.dramas.find((d) => d.id === target.drama_id);
    appendLog(drama, "revenue", "delete", target.handler, `撤销 ${target.settlement_month}「${target.channel_type}」${Number(target.amount).toFixed(2)} 万元`);
    saveState();
    return target.drama_id;
  }

  /* ---------------- 首页 & 7 图数据洞察聚合 ---------------- */

  function getHomeSummary() {
    const all = getAllDramas();
    const activeSet = new Set(["筹备立项", "开机拍摄", "后期剪辑", "投流测试", "红果热播"]);
    const total_planned = round2(all.reduce((a, d) => a + d.budget_planned, 0));
    const total_actual = round2(all.reduce((a, d) => a + d.actual_cost, 0));
    const over_budget_count = all.filter((d) => d.is_over_budget).length;
    const released = all.filter((d) => d.hongguo_heat > 0);
    const monetized = all.filter((d) => d.revenue_actual > 0);
    const reconciling_amount = round2(state.revenue_entries.filter((e) => e.status === "对账中").reduce((a, e) => a + Number(e.amount || 0), 0));
    const delayed_schedule_count = state.shoot_schedules.filter((s) => s.status === "延期").length;

    const featuredCandidates = all.filter((d) => d.stage === "红果热播" || d.stage === "已收官");
    const pool = featuredCandidates.length ? featuredCandidates : all;
    const featured_drama =
      [...pool].sort((a, b) => b.hongguo_heat * 0.65 + b.net_roi * 900 - (a.hongguo_heat * 0.65 + a.net_roi * 900))[0] || null;

    const scrub_series = [...monetized].sort((a, b) => b.hongguo_heat - a.hongguo_heat).slice(0, 14);
    const order = { 开机拍摄: 1, 红果热播: 2, 投流测试: 3, 后期剪辑: 4, 已收官: 5, 筹备立项: 6 };
    const spotlight = [...all]
      .sort((a, b) => (order[a.stage] || 9) - (order[b.stage] || 9) || b.hongguo_heat - a.hongguo_heat)
      .slice(0, 6);

    return {
      kpis: {
        total_dramas: all.length,
        blocked_count: all.filter((d) => d.compliance.is_submission_blocked).length,
        escalated_count: all.filter((d) => d.tier_escalation_warning).length,
        reconciling_amount,
        delayed_schedule_count,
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
      release_count: months.map((m) => mMap[m].length),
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
      const avgCtrl =
        items.reduce((a, x) => a + Math.max(35, Math.min(100, 100 - Math.max(0, x.overrun_rate) * 2.4)), 0) / items.length;
      const totSch = items.reduce((a, x) => a + x.schedule_total, 0);
      const delSch = items.reduce((a, x) => a + x.schedule_delayed, 0);
      const ontime = totSch > 0 ? round1(((totSch - delSch) / totSch) * 100) : 0.0;
      radar_series.push({
        name: g,
        count: items.length,
        raw_metrics: {
          avg_heat: round2(avgH),
          avg_roi: round2(avgR),
          avg_ctrl: round2(avgCtrl),
          ontime_rate: ontime,
          schedule_total: totSch,
          avg_fav: round2(avgF),
          heated_count: gh.length,
          monetized_count: gm.length,
        },
        value: [
          round1(Math.min(100, (avgH / 8000) * 100)),
          round1(Math.min(100, (avgR / 5) * 100)),
          round1(avgCtrl),
          ontime,
          round1(Math.min(100, (avgF / 360) * 100)),
        ],
      });
    });

    const status_counts = Object.fromEntries(AUDIT_STATUSES.map((s) => [s, 0]));
    const tierMap = { "三类-平台自审": "三类自审", "二类-省局审核": "二类省局", "一类-重点提级": "一类重点" };
    const distribution = { 三类自审: 0, 二类省局: 0, 一类重点: 0, 越线提级: 0 };
    const byStudio = {};
    dramas.forEach((d) => {
      status_counts[d.compliance.audit_status] = (status_counts[d.compliance.audit_status] || 0) + 1;
      const key = d.studio_id;
      if (!byStudio[key]) byStudio[key] = { studio_id: d.studio_id, name: d.studio_name, list: [] };
      byStudio[key].list.push(d);
    });
    const studios = Object.values(byStudio).map(({ studio_id, name, list }) => {
      const counts = { 三类自审: 0, 二类省局: 0, 一类重点: 0, 越线提级: 0 };
      list.forEach((d) => {
        const label = d.tier_escalation_warning ? "越线提级" : tierMap[d.current_tier] || "三类自审";
        counts[label] += 1;
        distribution[label] += 1;
      });
      const rois = list.filter((d) => d.revenue_actual > 0).map((d) => d.net_roi);
      return {
        studio_id,
        name,
        count: list.length,
        monetized_count: rois.length,
        avg_roi: rois.length ? round2(rois.reduce((a, x) => a + x, 0) / rois.length) : 0,
        distribution: counts,
      };
    });
    studios.sort((a, b) => b.avg_roi - a.avg_roi || b.count - a.count || a.name.localeCompare(b.name));

    const cfMap = {};
    dramas.forEach((d) => {
      d.revenue_entries.forEach((e) => {
        const m = e.settlement_month;
        if (!cfMap[m]) {
          cfMap[m] = {
            channels: Object.fromEntries(REVENUE_CHANNELS.map((c) => [c, 0])),
            received: 0,
            reconciling: 0,
          };
        }
        const amt = Number(e.amount || 0);
        if (cfMap[m].channels[e.channel_type] !== undefined) cfMap[m].channels[e.channel_type] += amt;
        if (e.status === "已到账") cfMap[m].received += amt;
        else cfMap[m].reconciling += amt;
      });
    });
    const cfMonths = Object.keys(cfMap).sort();
    let cumRev = 0;
    let cumRec = 0;
    const revenue_cashflow = {
      months: cfMonths,
      channels: Object.fromEntries(REVENUE_CHANNELS.map((c) => [c, cfMonths.map((m) => round2(cfMap[m].channels[c]))])),
      received: cfMonths.map((m) => round2(cfMap[m].received)),
      reconciling: cfMonths.map((m) => round2(cfMap[m].reconciling)),
      cumulative_collection_rate: cfMonths.map((m) => {
        cumRev += cfMap[m].received + cfMap[m].reconciling;
        cumRec += cfMap[m].received;
        return cumRev > 0 ? round2((cumRec / cumRev) * 100) : 0;
      }),
    };

    const totalD = dramas.length;
    const duration_compliant = dramas.filter((d) => d.compliance.duration_ok).length;
    const ai_dramas = dramas.filter((d) => d.has_ai_content);
    const ai_proof_complete = ai_dramas.filter((d) => d.compliance.ai_proof_complete).length;
    const readyD = dramas.filter((d) => !d.compliance.is_submission_blocked).length;

    return {
      summary: {
        matched_count: totalD,
        total_planned,
        total_actual,
        total_revenue,
        over_budget_count: dramas.filter((d) => d.is_over_budget).length,
        avg_heat: heated.length ? Math.round(heated.reduce((a, d) => a + d.hongguo_heat, 0) / heated.length) : 0,
        avg_roi: monetized.length ? round2(monetized.reduce((a, d) => a + d.net_roi, 0) / monetized.length) : 0,
      },
      readiness_summary: {
        total: totalD,
        duration_compliant,
        ai_count: ai_dramas.length,
        ai_proof_complete,
        ready_rate: totalD ? round1((readyD * 100) / totalD) : 0,
      },
      budget_vs_actual,
      monthly_trend,
      cost_structure,
      roi_scatter,
      compliance_distribution: { status_counts, distribution, studios },
      revenue_cashflow,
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

  function csvSafeCell(v) {
    if (typeof v === "string" && /^[=+\-@\t\r\n]/.test(v.replace(/^ +/, ""))) {
      return "'" + v;
    }
    return v;
  }

  function downloadCsv(filename, header, rows) {
    const esc = (v) => `"${String(csvSafeCell(v) ?? "").replace(/"/g, '""')}"`;
    const body = [header.join(","), ...rows.map((r) => r.map(esc).join(","))].join("\n");
    const blob = new Blob(["\ufeff" + body], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  function exportCsv(dramas) {
    downloadCsv(
      "frameledger_hongguo_dramas.csv",
      ["剧目编号", "短剧名称", "题材赛道", "频向", "总集数", "单集最短时长(秒)", "含AI内容", "制片阶段", "承制厂牌", "核定预算(万)", "实际支出(万)", "超支率(%)", "红果热度(万)", "累计分账(万)", "净ROI", "当前监管层级", "审核状态"],
      dramas.map((d) => [d.drama_code, d.title, d.genre, d.channel, d.episodes, d.min_episode_seconds, d.has_ai_content ? "是" : "否", d.stage, d.studio_name, d.budget_planned.toFixed(2), d.actual_cost.toFixed(2), d.overrun_rate.toFixed(1), d.hongguo_heat, d.revenue_actual.toFixed(2), d.net_roi.toFixed(2), d.current_tier, d.compliance.audit_status])
    );
  }

  function exportComplianceCsv(rows) {
    downloadCsv(
      "frameledger_compliance_audits.csv",
      ["剧目编号", "短剧名称", "备案号", "审核责任人", "立项分级", "当前分级", "越线提级", "单集最短时长(秒)", "含AI内容", "AI证明进度", "提审阻断", "审核状态", "审核意见"],
      rows.map((r) => [r.drama_code, r.drama_title, r.filing_code, r.reviewer, r.planned_tier, r.current_tier, r.tier_escalation_warning ? "是" : "否", r.min_episode_seconds, r.has_ai_content ? "是" : "否", r.has_ai_content ? `${r.ai_proof_done}/4` : "豁免", r.is_submission_blocked ? r.blocked_reasons.join("；") : "就绪", r.audit_status, r.review_notes])
    );
  }

  function exportRevenuesCsv(rows) {
    downloadCsv(
      "frameledger_revenue_entries.csv",
      ["结算账期", "入账日期", "剧目编号", "短剧名称", "分账类型", "金额(万)", "回款状态", "经办人", "凭证备注"],
      rows.map((r) => [r.settlement_month, r.settled_date, r.drama_code, r.drama_title, r.channel_type, r.amount.toFixed(2), r.status, r.handler, r.voucher_note])
    );
  }

  function exportAuditLogsCsv(rows) {
    downloadCsv(
      "frameledger_audit_logs.csv",
      ["事件编号", "变更时间（UTC）", "对象", "动作", "剧目编号", "剧名", "经办人", "变更摘要", "档案状态"],
      rows.map((r) => [r.id, r.created_at, ENTITY_LABELS[r.entity_type] || r.entity_type, ACTION_LABELS[r.action] || r.action, r.drama_code, r.drama_title, r.actor, r.summary, r.drama_id ? "在库" : r.drama_code ? "剧目已删 · 快照留存" : ""])
    );
  }

  window.FLStore = {
    GENRES,
    CHANNELS,
    STAGES,
    TIERS,
    SCHEDULE_STATUSES,
    BUDGET_CATEGORIES,
    REGULATORY_TIERS,
    AUDIT_STATUSES,
    AUDIT_CHECKS,
    AI_PROOFS,
    ENTITY_LABELS,
    ACTION_LABELS,
    REVENUE_CHANNELS,
    REVENUE_STATUSES,
    COVER_PALETTES,
    computeRegulatoryTier,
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
    deleteStudio,
    listSchedules,
    createSchedule,
    updateScheduleStatus,
    deleteSchedule,
    createBudgetEntry,
    deleteBudgetEntry,
    getAuditSummary,
    listAuditLogs,
    listCompliance,
    updateCompliance,
    listRevenues,
    createRevenueEntry,
    toggleRevenueStatus,
    deleteRevenueEntry,
    getHomeSummary,
    getDashboardAnalytics,
    getDramaCostBreakdown,
    exportCsv,
    exportComplianceCsv,
    exportRevenuesCsv,
    exportAuditLogsCsv,
  };
})();
