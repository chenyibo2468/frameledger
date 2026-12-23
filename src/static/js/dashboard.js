/**
 * /analytics 数据洞察看板：实时拉取 /api/analytics/overview 并驱动 5 种 ECharts 5 动态图表。
 * 支持多维筛选、双主题即时换肤重绘与点击柱体/气泡直达剧目详情页。
 */
(function () {
  const charts = {};
  let latestPayload = null;

  function getThemePalette() {
    const isDark =
      (document.documentElement.getAttribute("data-theme") || "light") === "dark";
    if (isDark) {
      return {
        textPrimary: "#EEECE6",
        textSecondary: "#A59F95",
        splitLine: "rgba(244, 241, 234, 0.10)",
        tooltipBg: "#1C1F24",
        tooltipBorder: "rgba(244, 241, 234, 0.18)",
        accent: "#E04A3F",
        positive: "#4BA38B",
        warning: "#D9913B",
        slate: "#7D95B3",
        neutralBar: "#474A52",
        series: ["#E04A3F", "#4BA38B", "#D9913B", "#7D95B3", "#B5836B", "#9A8EB8"],
      };
    }
    return {
      textPrimary: "#1B1917",
      textSecondary: "#5C574F",
      splitLine: "#E2DCD1",
      tooltipBg: "#FFFDF9",
      tooltipBorder: "#C5BEB1",
      accent: "#C83226",
      positive: "#2E6F5E",
      warning: "#B4691E",
      slate: "#4E6882",
      neutralBar: "#B8B0A2",
      series: ["#C83226", "#2E6F5E", "#B4691E", "#4E6882", "#8E5A3C", "#6E6A63"],
    };
  }

  function ensureChart(key, elId) {
    const dom = document.getElementById(elId);
    if (!dom || typeof echarts === "undefined") return null;
    if (!charts[key]) {
      charts[key] = echarts.init(dom);
    }
    return charts[key];
  }

  function updateSummaryKPIs(summary) {
    const map = {
      kpiMatched: `${summary.matched_count} 部`,
      kpiPlanned: `${summary.total_planned.toFixed(1)} 万`,
      kpiActual: `${summary.total_actual.toFixed(1)} 万`,
      kpiRevenue: `${summary.total_revenue.toFixed(1)} 万`,
      kpiAvgHeat: `${summary.avg_heat.toLocaleString()} 万`,
      kpiAvgRoi: `${summary.avg_roi.toFixed(2)}x`,
      kpiOverCount: `超支剧目 ${summary.over_budget_count} 部`,
    };
    Object.entries(map).forEach(([id, text]) => {
      const el = document.getElementById(id);
      if (el) el.textContent = text;
    });
  }

  function renderAllCharts(data) {
    const p = getThemePalette();
    const commonTooltip = {
      backgroundColor: p.tooltipBg,
      borderColor: p.tooltipBorder,
      borderWidth: 1,
      textStyle: { color: p.textPrimary, fontSize: 12.5 },
    };

    /* 1. 分组对比柱状图：核定预算 vs 实际支出（超支项自动标红果朱砂赤） */
    const cBudget = ensureChart("budget", "chartBudgetCompare");
    if (cBudget) {
      const b = data.budget_vs_actual;
      cBudget.setOption(
        {
          tooltip: {
            ...commonTooltip,
            trigger: "axis",
            axisPointer: { type: "shadow" },
            formatter(params) {
              if (!params || !params.length) return "";
              const idx = params[0].dataIndex;
              const full = b.full_titles[idx] || params[0].name;
              const rate = b.overrun_rates[idx];
              const badge = rate > 0 ? `超支 +${rate}%` : `结余 ${rate}%`;
              return (
                `<div style="font-weight:600;margin-bottom:4px;">${full}</div>` +
                `核定预算：<b>${b.planned[idx]} 万</b><br/>` +
                `实际支出：<b>${b.actual[idx]} 万</b><br/>` +
                `控管结果：<span style="color:${rate > 0 ? p.accent : p.positive};font-weight:600;">${badge}</span><br/>` +
                `<span style="font-size:11px;opacity:.72;">点击柱体直达剧目档案</span>`
              );
            },
          },
          legend: {
            top: 0,
            right: 8,
            textStyle: { color: p.textSecondary, fontSize: 12 },
          },
          grid: { left: 68, right: 18, top: 40, bottom: 60 },
          xAxis: {
            type: "category",
            data: b.full_titles.map((t) => (t.length <= 6 ? t : t.slice(0, 6) + "…")),
            axisLine: { lineStyle: { color: p.splitLine } },
            axisLabel: { color: p.textSecondary, fontSize: 11.5, rotate: 24, interval: 0 },
          },
          yAxis: {
            type: "value",
            name: "万元",
            nameTextStyle: { color: p.textSecondary, fontSize: 11.5 },
            splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } },
            axisLabel: { color: p.textSecondary, fontSize: 11.5 },
          },
          series: [
            {
              name: "核定预算",
              type: "bar",
              barMaxWidth: 18,
              itemStyle: { color: p.neutralBar, borderRadius: [4, 4, 0, 0] },
              data: b.planned,
            },
            {
              name: "实际支出（红超支/青可控）",
              type: "bar",
              barMaxWidth: 18,
              itemStyle: { color: p.accent, borderRadius: [4, 4, 0, 0] },
              data: b.actual.map((val, idx) => ({
                value: val,
                dramaId: b.ids[idx],
                itemStyle: {
                  color: b.is_over[idx] ? p.accent : p.positive,
                  borderRadius: [4, 4, 0, 0],
                },
              })),
            },
          ],
        },
        true
      );
      cBudget.off("click");
      cBudget.on("click", (params) => {
        const id = b.ids[params.dataIndex];
        if (id) window.location.href = `/dramas/${id}`;
      });
    }

    /* 2. 双轴平滑面积折线图：月度平均红果热度与累计分账趋势 */
    const cTrend = ensureChart("trend", "chartMonthlyTrend");
    if (cTrend) {
      const m = data.monthly_trend;
      cTrend.setOption(
        {
          tooltip: { ...commonTooltip, trigger: "axis" },
          legend: {
            top: 2,
            left: "center",
            itemGap: 24,
            textStyle: { color: p.textSecondary, fontSize: 12 },
          },
          grid: { left: 56, right: 62, top: 52, bottom: 32 },
          xAxis: {
            type: "category",
            data: m.months,
            boundaryGap: false,
            axisLine: { lineStyle: { color: p.splitLine } },
            axisLabel: { color: p.textSecondary, fontSize: 11.5 },
          },
          yAxis: [
            {
              type: "value",
              name: "分账(万)",
              nameTextStyle: { color: p.textSecondary, fontSize: 11.5 },
              splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } },
              axisLabel: { color: p.textSecondary, fontSize: 11.5 },
            },
            {
              type: "value",
              name: "热度(万)",
              nameTextStyle: { color: p.textSecondary, fontSize: 11.5 },
              splitLine: { show: false },
              axisLabel: { color: p.textSecondary, fontSize: 11.5 },
            },
          ],
          series: [
            {
              name: "月度分账收入(万)",
              type: "line",
              smooth: true,
              symbolSize: 7,
              lineStyle: { width: 2.5, color: p.accent },
              itemStyle: { color: p.accent },
              areaStyle: {
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: p.accent + "38" },
                  { offset: 1, color: p.accent + "03" },
                ]),
              },
              data: m.total_revenue,
            },
            {
              name: "平均峰值热度(万)",
              type: "line",
              yAxisIndex: 1,
              smooth: true,
              symbolSize: 7,
              lineStyle: { width: 2.2, type: "dashed", color: p.positive },
              itemStyle: { color: p.positive },
              data: m.avg_heat,
            },
          ],
        },
        true
      );
    }

    /* 3. 环形构成图：六大制作费用科目实支结构 */
    const cDonut = ensureChart("donut", "chartCostDonut");
    if (cDonut) {
      const totalCost = data.cost_structure.reduce((acc, item) => acc + item.value, 0);
      cDonut.setOption(
        {
          tooltip: {
            ...commonTooltip,
            trigger: "item",
            formatter: "{b}<br/>实支金额：<b>{c} 万</b>（{d}%）",
          },
          legend: {
            bottom: 0,
            itemGap: 10,
            textStyle: { color: p.textSecondary, fontSize: 11 },
          },
          color: p.series,
          title: {
            text: `${totalCost.toFixed(1)}万`,
            subtext: "总实支成本",
            left: "center",
            top: "35%",
            textStyle: { color: p.textPrimary, fontSize: 18, fontWeight: 700 },
            subtextStyle: { color: p.textSecondary, fontSize: 11 },
          },
          series: [
            {
              name: "制作科目",
              type: "pie",
              radius: ["41%", "58%"],
              center: ["50%", "42%"],
              avoidLabelOverlap: true,
              itemStyle: { borderRadius: 5, borderColor: p.tooltipBg, borderWidth: 2 },
              labelLine: { length: 10, length2: 10 },
              label: {
                color: p.textSecondary,
                fontSize: 11,
                lineHeight: 15,
                formatter(params) {
                  const shortMap = {
                    剧本版权: "剧本",
                    主演片酬: "片酬",
                    服化道置景: "服化道",
                    摄影灯光器材: "摄影器材",
                    后期剪辑特效: "后期特效",
                    宣发投流素材: "宣发投流",
                  };
                  const nm = shortMap[params.name] || params.name;
                  return `${nm}\n${params.percent}%`;
                },
              },
              data: data.cost_structure,
            },
          ],
        },
        true
      );
    }

    /* 4. 多维散点气泡图：实际投入 × 红果热度 × 净 ROI（点击直达剧目详情） */
    const cScatter = ensureChart("scatter", "chartRoiScatter");
    if (cScatter) {
      const byGenre = {};
      data.roi_scatter.forEach((item) => {
        if (!byGenre[item.genre]) byGenre[item.genre] = [];
        byGenre[item.genre].push({
          value: [item.actual_cost, item.heat, item.roi],
          meta: item,
        });
      });

      const genreKeys = Object.keys(byGenre);
      cScatter.setOption(
        {
          color: p.series,
          tooltip: {
            ...commonTooltip,
            trigger: "item",
            formatter(params) {
              const m = params.data.meta;
              return (
                `<div style="font-weight:600;margin-bottom:4px;">${m.title}（${m.code}）</div>` +
                `题材赛道：${m.genre} · ${m.stage}<br/>` +
                `实际投入：<b>${m.actual_cost} 万</b><br/>` +
                `红果峰值热度：<b>${m.heat} 万</b><br/>` +
                `累计分账：<b>${m.revenue} 万</b> · 净 ROI：<b style="color:${p.accent};">${m.roi}x</b><br/>` +
                `<span style="font-size:11px;opacity:.72;">点击气泡进入详情档案</span>`
              );
            },
          },
          legend: {
            top: 0,
            right: 8,
            textStyle: { color: p.textSecondary, fontSize: 11.5 },
          },
          grid: { left: 54, right: 24, top: 42, bottom: 42 },
          xAxis: {
            type: "value",
            name: "实际投入(万)",
            nameLocation: "middle",
            nameGap: 26,
            nameTextStyle: { color: p.textSecondary, fontSize: 12 },
            splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } },
            axisLabel: { color: p.textSecondary, fontSize: 11.5 },
          },
          yAxis: {
            type: "value",
            name: "红果热度(万)",
            nameTextStyle: { color: p.textSecondary, fontSize: 12 },
            splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } },
            axisLabel: { color: p.textSecondary, fontSize: 11.5 },
          },
          series: genreKeys.map((g) => ({
            name: g,
            type: "scatter",
            data: byGenre[g],
            symbolSize(val) {
              return Math.max(14, Math.min(46, 10 + (val[2] || 0) * 7.5));
            },
            itemStyle: { opacity: 0.84, borderWidth: 1.5, borderColor: p.tooltipBg },
          })),
        },
        true
      );
      cScatter.off("click");
      cScatter.on("click", (params) => {
        const id = params.data && params.data.meta && params.data.meta.id;
        if (id) window.location.href = `/dramas/${id}`;
      });
    }

    /* 5. 多维雷达图：六大题材五维综合能力画像 */
    const cRadar = ensureChart("radar", "chartGenreRadar");
    if (cRadar) {
      const r = data.genre_radar;
      cRadar.setOption(
        {
          color: p.series,
          tooltip: { ...commonTooltip, trigger: "item" },
          legend: {
            bottom: 0,
            textStyle: { color: p.textSecondary, fontSize: 11.5 },
          },
          radar: {
            center: ["50%", "44%"],
            radius: "62%",
            indicator: r.indicators,
            axisName: { color: p.textSecondary, fontSize: 12 },
            splitLine: { lineStyle: { color: p.splitLine } },
            splitArea: { areaStyle: { color: ["transparent", p.splitLine + "26"] } },
            axisLine: { lineStyle: { color: p.splitLine } },
          },
          series: [
            {
              name: "题材五维画像",
              type: "radar",
              symbolSize: 5,
              lineStyle: { width: 2 },
              areaStyle: { opacity: 0.10 },
              data: r.series.map((s) => ({
                name: `${s.name}(${s.count}部)`,
                value: s.value,
              })),
            },
          ],
        },
        true
      );
    }
  }

  async function fetchAndRender() {
    const genre = document.getElementById("filterGenre")?.value || "";
    const channel = document.getElementById("filterChannel")?.value || "";
    const stage = document.getElementById("filterStage")?.value || "";
    const params = new URLSearchParams();
    if (genre) params.set("genre", genre);
    if (channel) params.set("channel", channel);
    if (stage) params.set("stage", stage);

    const statusEl = document.getElementById("analyticsSyncStatus");
    if (statusEl) statusEl.textContent = "正在实时聚合数据库…";

    try {
      const resp = await fetch(`/api/analytics/overview?${params.toString()}`);
      const json = await resp.json();
      if (!json.ok) throw new Error(json.error || "统计接口异常");
      latestPayload = json.data;
      updateSummaryKPIs(latestPayload.summary);
      renderAllCharts(latestPayload);
      if (statusEl) {
        const now = new Date();
        const hh = String(now.getHours()).padStart(2, "0");
        const mm = String(now.getMinutes()).padStart(2, "0");
        const ss = String(now.getSeconds()).padStart(2, "0");
        statusEl.textContent = `实时联动 SQLite · 更新于 ${hh}:${mm}:${ss}`;
      }
    } catch (err) {
      if (statusEl) statusEl.textContent = `数据加载失败：${err.message}`;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (!document.getElementById("analyticsRoot")) return;

    ["filterGenre", "filterChannel", "filterStage"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener("change", fetchAndRender);
    });

    const resetBtn = document.getElementById("filterResetBtn");
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        ["filterGenre", "filterChannel", "filterStage"].forEach((id) => {
          const el = document.getElementById(id);
          if (el) el.value = "";
        });
        fetchAndRender();
      });
    }

    window.addEventListener("frameledger:themechange", () => {
      if (latestPayload) renderAllCharts(latestPayload);
    });

    window.addEventListener("resize", () => {
      Object.values(charts).forEach((inst) => inst && inst.resize());
    });

    fetchAndRender();
  });
})();
