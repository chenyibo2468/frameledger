/**
 * /analytics 数据洞察看板：实时拉取 /api/analytics/overview 并驱动 7 种 ECharts 5 动态图表。
 * 支持多维筛选、双主题即时换肤重绘、2× PNG 导出与点击柱体/气泡直达剧目详情页。
 */
(function () {
  const charts = {};
  let latestPayload = null;
  let requestNumber = 0;
  let compactLayout;
  let snapshot = "";
  let pending;

  function downloadChart(button) {
    const chart = echarts.getInstanceByDom(document.getElementById(button.dataset.exportChart));
    if (!chart || button.disabled) return;
    const read = name => getComputedStyle(document.documentElement).getPropertyValue("--" + name).trim();
    const name = button.closest(".panel-header").querySelector("h2").textContent.trim();
    const date = new Date().toLocaleDateString("sv-SE");
    const link = document.createElement("a");
    link.download = name + "-" + date + ".png";
    link.href = chart.getDataURL({ type: "png", pixelRatio: 2, backgroundColor: read("bg-surface") });
    link.click();
  }

  function getThemePalette() {
    const tokens = getComputedStyle(document.documentElement);
    const read = name => tokens.getPropertyValue("--" + name).trim();
    return {
      textPrimary: read("text-primary"), textSecondary: read("text-secondary"),
      splitLine: read("border-hairline"), subtle: read("bg-subtle"),
      tooltipBg: read("bg-elevated"), tooltipBorder: read("border-strong"),
      accent: read("accent"), positive: read("sem-positive"), neutralBar: read("chart-bar"),
      series: ["accent", "sem-positive", "sem-warning", "chart-slate", "chart-clay", "chart-last"].map(read),
    };
  }

  function ensureChart(key, elId) {
    const dom = document.getElementById(elId);
    if (!dom || typeof echarts === "undefined") return null;
    if (!charts[key]) {
      charts[key] = echarts.init(dom, {
        animation: !matchMedia("(prefers-reduced-motion: reduce)").matches,
        animationDuration: 360,
        animationEasing: "cubicOut",
      });
    }
    return charts[key];
  }

  function updateSummaryKPIs(summary) {
    const amount = (value, digits) => value.toLocaleString("zh-CN", {
      minimumFractionDigits: digits, maximumFractionDigits: digits,
    }) + " 万";
    const map = {
      kpiMatched: `${summary.matched_count} 部`,
      kpiPlanned: amount(summary.total_planned, 1),
      kpiActual: amount(summary.total_actual, 1),
      kpiRevenue: amount(summary.total_revenue, 2),
      kpiAvgHeat: amount(summary.avg_heat, 0),
      kpiAvgRoi: `${summary.avg_roi.toFixed(2)}x`,
      kpiOverCount: `超支剧目 ${summary.over_budget_count} 部`,
    };
    Object.entries(map).forEach(([id, text]) => {
      const el = document.getElementById(id);
      if (el) el.textContent = text;
    });
  }

  function tooltipStyle(p) {
    return {
      confine: true,
      extraCssText: "max-width: min(286px, 74vw);white-space:normal;overflow-wrap:anywhere",
      backgroundColor: p.tooltipBg,
      borderColor: p.tooltipBorder,
      borderWidth: 1,
      textStyle: { color: p.textPrimary, fontSize: 12.5 },
    };
  }

  function renderAllCharts(data) {
    const p = getThemePalette();
    Object.values(charts).forEach(chart => chart.dispatchAction({ type: "hideTip" }));
    const commonTooltip = tooltipStyle(p);

    const cBudget = ensureChart("budget", "chartBudgetCompare");
    if (cBudget) {
      const b = data.budget_vs_actual;
      cBudget.setOption({
        tooltip: {
          ...commonTooltip, trigger: "axis", axisPointer: { type: "shadow" },
          formatter(params) {
            if (!params || !params.length) return "";
            const idx = params[0].dataIndex;
            const full = b.full_titles[idx] || params[0].name;
            const rate = b.overrun_rates[idx];
            const badge = rate > 0 ? `超支 +${rate}%` : `结余 ${Math.abs(rate)}%`;
            return (
              `<div style="font-weight:600;margin-bottom:4px;">${echarts.format.encodeHTML(full)}</div>` +
              `核定预算：<b>${b.planned[idx]} 万</b><br/>实际支出：<b>${b.actual[idx]} 万</b><br/>` +
              `控管结果：<span style="color:${rate > 0 ? p.accent : p.positive};font-weight:600;">${badge}</span><br/>` +
              `<span style="font-size:11px;opacity:.72;">点击柱体直达剧目档案</span>`
            );
          },
        },
        legend: { top: 0, right: 8, textStyle: { color: p.textSecondary, fontSize: 12 } },
        grid: { left: 42, right: 14, top: 48, bottom: 76 },
        xAxis: {
          type: "category",
          data: b.full_titles.map((t) => (t.length <= 6 ? t : t.slice(0, 6) + "…")),
          axisLine: { lineStyle: { color: p.splitLine } },
          axisLabel: { color: p.textSecondary, fontSize: 11.5, rotate: 38, hideOverlap: true },
        },
        yAxis: {
          type: "value", name: "万元", nameTextStyle: { color: p.textSecondary, fontSize: 11.5 },
          splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } },
          axisLabel: { color: p.textSecondary, fontSize: 11.5 },
        },
        series: [
          { name: "核定预算", type: "bar", barMaxWidth: 18, itemStyle: { color: p.neutralBar, borderRadius: [4, 4, 0, 0] }, data: b.planned },
          {
            name: "实际支出", type: "bar", barMaxWidth: 18,
            itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
              { offset: 0, color: p.accent }, { offset: 0.5, color: p.accent },
              { offset: 0.5, color: p.positive }, { offset: 1, color: p.positive },
            ]) },
            data: b.actual.map((val, idx) => ({
              value: val, dramaId: b.ids[idx],
              itemStyle: { color: b.is_over[idx] ? p.accent : p.positive, borderRadius: [4, 4, 0, 0] },
            })),
          },
        ],
      }, true);
      cBudget.off("click");
      cBudget.on("click", (params) => { const id = b.ids[params.dataIndex]; if (id) window.location.href = `/dramas/${id}`; });
    }

    const cTrend = ensureChart("trend", "chartMonthlyTrend");
    if (cTrend) {
      const m = data.monthly_trend;
      cTrend.setOption({
        tooltip: {
          ...commonTooltip, trigger: "axis",
          formatter(items) {
            if (!items.length) return "";
            const i = items[0].dataIndex;
            return [
              "<b>" + m.months[i] + " 上线</b>",
              "上线剧数：" + m.release_count[i] + " 部",
              "当月上线剧累计分账：" + m.total_revenue[i].toFixed(2) + " 万元",
              "平均红果峰值热度：" + m.avg_heat[i].toLocaleString() + " 万",
            ].join("<br>");
          },
        },
        legend: { top: 2, left: "center", itemGap: 10, textStyle: { color: p.textSecondary, fontSize: 12 } },
        grid: { left: 56, right: 62, top: 68, bottom: 32 },
        xAxis: { type: "category", data: m.months, boundaryGap: false, axisLine: { lineStyle: { color: p.splitLine } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
        yAxis: [
          { type: "value", name: "分账(万)", nameTextStyle: { color: p.textSecondary, fontSize: 11.5 }, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
          { type: "value", name: "热度(万)", nameTextStyle: { color: p.textSecondary, fontSize: 11.5 }, splitLine: { show: false }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
        ],
        series: [
          {
            name: "月度分账", type: "line", smooth: true, symbol: "circle", symbolSize: 7,
            lineStyle: { width: 2.5, color: p.accent }, itemStyle: { color: p.accent },
            areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: p.accent + "38" }, { offset: 1, color: p.accent + "03" }]) },
            data: m.total_revenue,
          },
          { name: "平均热度", type: "line", yAxisIndex: 1, smooth: true, symbol: "circle", symbolSize: 7, lineStyle: { width: 2.2, type: "dashed", color: p.positive }, itemStyle: { color: p.positive }, data: m.avg_heat },
        ],
      }, true);
    }

    const cDonut = ensureChart("donut", "chartCostDonut");
    if (cDonut) {
      const totalCost = data.cost_structure.reduce((acc, item) => acc + item.value, 0);
      cDonut.setOption({
        tooltip: { ...commonTooltip, trigger: "item", formatter: "{b}<br/>实支金额：<b>{c} 万</b>（{d}%）" },
        legend: { bottom: 0, itemGap: 10, textStyle: { color: p.textSecondary, fontSize: 11 } },
        color: p.series,
        title: { text: `${totalCost.toFixed(1)}万`, subtext: "总实支成本", left: "center", top: "35%", textStyle: { color: p.textPrimary, fontSize: 18, fontWeight: 700 }, subtextStyle: { color: p.textSecondary, fontSize: 11 } },
        series: [{
          name: "制作科目", type: "pie", radius: ["41%", "58%"], center: ["50%", "42%"], avoidLabelOverlap: true,
          itemStyle: { borderRadius: 5, borderColor: p.tooltipBg, borderWidth: 2 }, labelLine: { length: 10, length2: 10 },
          label: {
            color: p.textSecondary, fontSize: 11, lineHeight: 15,
            formatter(params) {
              const shortMap = { 剧本版权: "剧本", 主演片酬: "片酬", 服化道置景: "服化道", 摄影灯光器材: "摄影", 后期剪辑特效: "后期特效", 宣发投流素材: "宣发投流" };
              return `${shortMap[params.name] || params.name}\n${params.percent}%`;
            },
          },
          data: data.cost_structure,
        }],
      }, true);
    }

    const cScatter = ensureChart("scatter", "chartRoiScatter");
    if (cScatter) {
      const byGenre = {};
      data.roi_scatter.forEach((item) => {
        if (!byGenre[item.genre]) byGenre[item.genre] = [];
        byGenre[item.genre].push({ value: [item.actual_cost, item.heat, item.roi], meta: item });
      });
      const genreKeys = Object.keys(byGenre);
      const sample = data.roi_scatter;
      const mean = key => sample.reduce((sum, d) => sum + d[key], 0) / sample.length;
      const avgCost = sample.length ? mean("actual_cost") : 0;
      const avgHeat = sample.length ? mean("heat") : 0;
      const reference = {
        type: "scatter", silent: true, data: [], tooltip: { show: false },
        markLine: {
          silent: true, symbol: "none", precision: 2, animation: false,
          lineStyle: { type: "dashed", width: 1, color: p.textSecondary, opacity: 0.72 },
          label: { color: p.textSecondary, fontSize: 10, formatter: "{b}", backgroundColor: p.tooltipBg, padding: 3 },
          data: sample.length ? [
            { name: "平均投入 " + avgCost.toFixed(2), xAxis: avgCost, label: { position: "insideEndTop" } },
            { name: "平均热度 " + Math.round(avgHeat), yAxis: avgHeat, label: { position: "insideEndTop" } },
          ] : [],
        },
      };
      cScatter.setOption({
        color: p.series,
        tooltip: {
          ...commonTooltip, trigger: "item",
          formatter(params) {
            if (!params.data || !params.data.meta) return "";
            const m = params.data.meta;
            return (
              `<div style="font-weight:600;margin-bottom:4px;">${echarts.format.encodeHTML(m.title)}（${echarts.format.encodeHTML(m.code)}）</div>` +
              `题材赛道：${m.genre} · ${m.stage}<br/>实际投入：<b>${m.actual_cost} 万</b><br/>` +
              `红果峰值热度：<b>${m.heat} 万</b><br/>累计分账：<b>${m.revenue} 万</b> · 净 ROI：<b style="color:${p.accent};">${m.roi}x</b><br/>` +
              `<span style="font-size:11px;opacity:.72;">点击气泡进入详情档案</span>`
            );
          },
        },
        legend: { top: 0, right: 8, textStyle: { color: p.textSecondary, fontSize: 11.5 } },
        grid: { left: 54, right: 24, top: 84, bottom: 42 },
        xAxis: {
          type: "value",
          min: ({ min, max }) => sample.length ? Math.max(0, Math.floor(min - Math.max(3, (max - min) * 0.12))) : 0,
          max: ({ min, max }) => sample.length ? Math.ceil(max + Math.max(3, (max - min) * 0.12)) : 1,
          name: "实际投入(万)", nameLocation: "middle", nameGap: 26, nameTextStyle: { color: p.textSecondary, fontSize: 12 },
          splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 },
        },
        yAxis: {
          type: "value", name: "红果热度(万)", max: ({ max }) => sample.length ? Math.ceil(max * 1.13 / 100) * 100 : 1,
          nameTextStyle: { color: p.textSecondary, fontSize: 12 }, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 },
        },
        series: genreKeys.map((g) => ({
          name: g, type: "scatter", data: byGenre[g],
          symbolSize: (val) => Math.max(14, Math.min(46, 10 + (val[2] || 0) * 7.5)),
          itemStyle: { opacity: 0.84, borderWidth: 1.5, borderColor: p.tooltipBg },
        })).concat(reference),
      }, true);
      cScatter.off("click");
      cScatter.on("click", (params) => { const id = params.data && params.data.meta && params.data.meta.id; if (id) window.location.href = `/dramas/${id}`; });
    }

    const cRadar = ensureChart("radar", "chartGenreRadar");
    if (cRadar) {
      const r = data.genre_radar;
      cRadar.setOption({
        color: p.series,
        tooltip: {
          ...commonTooltip, trigger: "item",
          formatter({ data: s }) {
            const m = s.raw_metrics;
            const raw = [
              m.heated_count ? m.avg_heat + " 万" : "暂无热度样本",
              m.monetized_count ? m.avg_roi.toFixed(2) + " 倍" : "暂无分账样本",
              "平均控费分 " + m.avg_ctrl.toFixed(2),
              m.schedule_total ? m.ontime_rate + "% / " + m.schedule_total + " 条" : "暂无通告样本",
              m.heated_count ? m.avg_fav + " 万收藏" : "暂无热度样本",
            ];
            return [
              "<b>" + s.name + "</b>　得分 / 业务均值",
              ...r.indicators.map((axis, i) => axis.name + "　" + s.value[i].toFixed(1) + " 分 / " + raw[i]),
              "有热度 " + m.heated_count + " 部 · 有分账 " + m.monetized_count + " 部",
            ].join("<br>");
          },
        },
        legend: { bottom: 0, textStyle: { color: p.textSecondary, fontSize: 11.5 } },
        radar: {
          center: ["50%", "40%"], radius: "53%", indicator: r.indicators,
          axisName: { color: p.textSecondary, fontSize: 12 },
          splitLine: { lineStyle: { color: p.splitLine } }, splitArea: { areaStyle: { color: ["transparent", p.subtle] } }, axisLine: { lineStyle: { color: p.splitLine } },
        },
        series: r.series.map(s => {
          const name = s.name + "(" + s.count + "部)";
          return {
            name, type: "radar", symbolSize: 5, lineStyle: { width: 2 }, areaStyle: { opacity: 0.08 },
            emphasis: { focus: "series", lineStyle: { width: 3.2 }, areaStyle: { opacity: 0.24 } },
            blur: { lineStyle: { opacity: 0.14 }, areaStyle: { opacity: 0.02 } },
            data: [{ ...s, name }],
          };
        }),
      }, true);
    }

    renderCompliance(data, p, commonTooltip);
    renderCashflow(data.revenue_cashflow, p, commonTooltip);
    const samples = {
      chartBudgetCompare: data.budget_vs_actual.ids, chartCostDonut: data.cost_structure,
      chartMonthlyTrend: data.monthly_trend.months, chartRoiScatter: data.roi_scatter,
      chartGenreRadar: data.genre_radar.series, chartCompliance: data.compliance_distribution.studios,
      chartRevenueCashflow: data.revenue_cashflow.months,
    };
    document.querySelectorAll("[data-export-chart]").forEach(button => {
      button.disabled = !samples[button.dataset.exportChart].length;
    });
  }

  function renderCompliance(data, p, commonTooltip) {
    const chart = ensureChart("compliance", "chartCompliance");
    if (chart) {
      const { studios, status_counts, distribution } = data.compliance_distribution;
      document.getElementById("auditCounts").replaceChildren(
        ...["待自检", "平台初审", "省局复审", "审定通过", "需整改"].map(status => {
          const span = document.createElement("span");
          span.textContent = status + " " + status_counts[status] + " 部";
          return span;
        })
      );
      const compact = chart.getWidth() < 490;
      compactLayout = compact;
      chart.off("click");
      chart.on("click", "series.bar", ({dataIndex}) => {
        const id = studios[dataIndex]?.studio_id;
        if (id) location.assign("/dramas?studio_id=" + id);
      });
      const labels = studios.map(s => {
        const lines = s.name.match(compact ? /[\s\S]{1,8}/gu : /[\s\S]{1,16}/gu);
        const roi = s.monetized_count ? s.avg_roi.toFixed(2) + "x" : "暂无分账";
        return lines.join("\n") + (compact ? "\n" : "    ") + roi;
      });
      const maxLines = Math.max(1, ...labels.map(l => l.split("\n").length));
      const top = compact ? 76 : 42;
      const height = top + 42 + Math.max(100, studios.length * Math.max(34, maxLines * 16 + 10));
      chart.getDom().style.height = height + "px";
      chart.resize();
      if (!studios.length) {
        chart.setOption({ title: { text: "当前筛选下暂无剧目", left: "center", top: "middle", textStyle: { color: p.textSecondary, fontSize: 14 } } }, true);
        return;
      }
      const groups = ["三类自审", "二类省局", "一类重点", "越线提级"];
      chart.setOption({
        color: [p.neutralBar, p.textSecondary, p.textPrimary, p.accent],
        tooltip: { ...commonTooltip, trigger: "axis", confine: true, axisPointer: { type: "shadow" },
          formatter(params) {
            const s = studios[params[0].dataIndex];
            return echarts.format.encodeHTML(s.name) + " · " + s.count + " 部<br/>" +
              params.map(v => v.marker + v.seriesName + " " + v.value + " 部").join("<br/>") +
              "<br/>有分账 " + s.monetized_count + " 部<br/>点击查看该厂牌剧目";
          }
        },
        legend: { top: 0, itemWidth: 12, itemHeight: 9, itemGap: 12, selectedMode: false, textStyle: { color: p.textSecondary, fontSize: 12 }, formatter: name => name + " " + distribution[name] },
        grid: { left: 0, right: 12, top, bottom: 8, containLabel: true },
        xAxis: { type: "value", minInterval: 1, splitNumber: compact ? 2 : 5, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary, hideOverlap: true } },
        yAxis: { type: "category", inverse: true, data: labels, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: p.textPrimary, fontSize: 12, interval: 0, margin: 12, lineHeight: 16 } },
        series: groups.map(name => ({ name, type: "bar", stack: "tiers", barMaxWidth: 16, data: studios.map(s => s.distribution[name]) })),
      }, true);
    }
  }

  function renderCashflow(flow, p, tooltip) {
    const empty = flow.months.length === 0;
    document.getElementById("cashflowEmpty").hidden = !empty;
    document.getElementById("chartRevenueCashflow").hidden = empty;
    if (empty) return;
    const chart = ensureChart("cashflow", "chartRevenueCashflow");
    const names = ["IAA广告分账", "保底买断", "阶梯激励", "版权二轮"];
    const colors = [p.series[3], p.neutralBar, p.positive, p.series[4]];
    const axisLabel = { color: p.textSecondary, fontSize: 11, hideOverlap: true };
    chart.resize();
    chart.setOption({
      legend: { top: 0, itemWidth: 13, itemHeight: 9, itemGap: 12, selectedMode: false, textStyle: axisLabel },
      grid: { top: 78, left: 46, right: 46, bottom: 36 },
      tooltip: { ...tooltip, trigger: "axis", axisPointer: { type: "shadow" },
        formatter(items) {
          const i = items[0].dataIndex;
          const money = n => n.toFixed(2) + " 万元";
          return ["<b>" + flow.months[i] + " 结算</b>",
            ...items.filter(v => v.seriesType === "bar").map(v => v.marker + v.seriesName + "　" + money(v.value)),
            "已到账　" + money(flow.received[i]), "对账中　" + money(flow.reconciling[i]),
            "累计回款率　<b>" + flow.cumulative_collection_rate[i].toFixed(2) + "%</b>"
          ].join("<br>");
        }
      },
      xAxis: { type: "category", data: flow.months, axisLabel, axisTick: { show: false }, axisLine: { lineStyle: { color: p.splitLine } } },
      yAxis: [
        { type: "value", name: "万元", nameTextStyle: axisLabel, axisLabel, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } } },
        { type: "value", min: 0, max: 100, axisLabel: { ...axisLabel, formatter: "{value}%" }, splitLine: { show: false } }
      ],
      series: [
        ...names.map((name, i) => ({ name, type: "bar", stack: "分账", barMaxWidth: 48, itemStyle: { color: colors[i] }, data: flow.channels[name] })),
        { name: "累计回款率", type: "line", yAxisIndex: 1, smooth: 0.25, symbol: "circle", symbolSize: 6, itemStyle: { color: p.accent }, data: flow.cumulative_collection_rate }
      ]
    }, true);
  }

  const filters = { genre: "filterGenre", channel: "filterChannel", stage: "filterStage" };
  async function fetchAndRender() {
    const params = new URLSearchParams();
    for (const [name, id] of Object.entries(filters)) {
      const value = document.getElementById(id).value;
      if (value) params.set(name, value);
    }
    const url = new URL(location.href);
    url.search = params.toString();
    if (url.href !== location.href) history.replaceState(history.state, "", url);
    const status = document.getElementById("analyticsSyncStatus");
    const requestId = ++requestNumber;
    pending?.abort();
    pending = new AbortController();
    try {
      const response = await fetch("/api/analytics/overview?" + params, { signal: pending.signal });
      const json = await response.json();
      if (requestId !== requestNumber) return;
      if (!json.ok) throw new Error(json.error);
      const next = JSON.stringify(json.data);
      if (next !== snapshot) {
        latestPayload = json.data;
        updateSummaryKPIs(latestPayload.summary);
        const s = latestPayload.readiness_summary;
        document.getElementById("durationPass").textContent = s.duration_compliant + "/" + s.total + " 部";
        document.getElementById("aiProofCount").textContent = "含 AI " + s.ai_count + " 部，证明齐备 " + s.ai_proof_complete + " 部";
        document.getElementById("readyRate").textContent = s.total ? s.ready_rate.toFixed(1) + "%" : "—";
        renderAllCharts(latestPayload);
        if (!snapshot && location.hash === "#cashflowPanel") {
          document.getElementById("cashflowPanel").scrollIntoView({ behavior: "instant" });
        }
        snapshot = next;
      }
      status.textContent = "已同步 " + new Date().toLocaleTimeString("zh-CN", { hour12: false });
    } catch (err) {
      if (requestId === requestNumber) status.textContent = "同步失败，请刷新重试";
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-export-chart]").forEach(btn => {
      btn.addEventListener("click", () => downloadChart(btn));
    });
    const params = new URLSearchParams(location.search);
    for (const [name, id] of Object.entries(filters)) {
      const select = document.getElementById(id);
      select.value = params.get(name) || "";
      if (select.selectedIndex < 0) select.selectedIndex = 0;
      select.addEventListener("change", fetchAndRender);
    }
    document.getElementById("filterResetBtn").addEventListener("click", () => {
      Object.values(filters).forEach(id => document.getElementById(id).selectedIndex = 0);
      fetchAndRender();
    });
    window.addEventListener("frameledger:themechange", () => {
      if (latestPayload) renderAllCharts(latestPayload);
    });
    let resizeTimer;
    window.addEventListener("resize", () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => {
        Object.values(charts).forEach(chart => {
          if (!chart.getDom().hidden) chart.resize();
        });
        if (charts.compliance && (charts.compliance.getWidth() < 490) !== compactLayout) {
          const p = getThemePalette();
          renderCompliance(latestPayload, p, tooltipStyle(p));
        }
      }, 150);
    });
    let lastFocus = 0;
    window.addEventListener("focus", () => {
      if (Date.now() - lastFocus < 1500) return;
      lastFocus = Date.now();
      fetchAndRender();
    });
    fetchAndRender();
  });
})();
