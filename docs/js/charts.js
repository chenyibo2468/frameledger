/**
 * FrameLedger ECharts 5 动态可视化渲染器（5 大看板图 + 单剧迷你成本图）
 * 严格遵循 85/10/5 双主题配色，支持点击柱体与气泡直达剧目详情页及主题切换即时重绘。
 */
(function () {
  let instances = [];

  function disposeAll() {
    instances.forEach((inst) => {
      try {
        inst.dispose();
      } catch (_e) {}
    });
    instances = [];
  }

  function getPalette() {
    const isDark = (document.documentElement.getAttribute("data-theme") || "light") === "dark";
    if (isDark) {
      return {
        textPrimary: "#EEECE6",
        textSecondary: "#A59F95",
        splitLine: "rgba(244, 241, 234, 0.10)",
        tooltipBg: "#1C1F24",
        tooltipBorder: "rgba(244, 241, 234, 0.18)",
        accent: "#E04A3F",
        positive: "#4BA38B",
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
      neutralBar: "#B8B0A2",
      series: ["#C83226", "#2E6F5E", "#B4691E", "#4E6882", "#8E5A3C", "#6E6A63"],
    };
  }

  function mount(elId) {
    const dom = document.getElementById(elId);
    if (!dom || typeof echarts === "undefined") return null;
    const inst = echarts.init(dom);
    instances.push(inst);
    return inst;
  }

  function renderDashboard(data) {
    disposeAll();
    const p = getPalette();
    const tip = {
      backgroundColor: p.tooltipBg,
      borderColor: p.tooltipBorder,
      borderWidth: 1,
      textStyle: { color: p.textPrimary, fontSize: 12.5 },
    };

    const cBudget = mount("chartBudgetCompare");
    if (cBudget) {
      const b = data.budget_vs_actual;
      cBudget.setOption({
        tooltip: {
          ...tip,
          trigger: "axis",
          axisPointer: { type: "shadow" },
          formatter(params) {
            if (!params || !params.length) return "";
            const i = params[0].dataIndex;
            const rate = b.overrun_rates[i];
            return (
              `<div style="font-weight:600;margin-bottom:4px;">${b.full_titles[i]}</div>` +
              `核定预算：<b>${b.planned[i]} 万</b><br/>实际支出：<b>${b.actual[i]} 万</b><br/>` +
              `控管：<span style="color:${rate > 0 ? p.accent : p.positive};font-weight:600;">${rate > 0 ? "超支 +" + rate + "%" : "结余 " + rate + "%"}</span><br/>` +
              `<span style="font-size:11px;opacity:.7;">点击柱体直达剧目档案</span>`
            );
          },
        },
        legend: { top: 0, right: 8, textStyle: { color: p.textSecondary, fontSize: 12 } },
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
          { name: "核定预算", type: "bar", barMaxWidth: 18, itemStyle: { color: p.neutralBar, borderRadius: [4, 4, 0, 0] }, data: b.planned },
          {
            name: "实际支出（红超支/青可控）",
            type: "bar",
            barMaxWidth: 18,
            itemStyle: { color: p.accent, borderRadius: [4, 4, 0, 0] },
            data: b.actual.map((val, idx) => ({
              value: val,
              itemStyle: { color: b.is_over[idx] ? p.accent : p.positive, borderRadius: [4, 4, 0, 0] },
            })),
          },
        ],
      });
      cBudget.on("click", (params) => {
        const id = b.ids[params.dataIndex];
        if (id) window.location.hash = `#/dramas/${id}`;
      });
    }

    const cDonut = mount("chartCostDonut");
    if (cDonut) {
      const total = data.cost_structure.reduce((a, x) => a + x.value, 0);
      const shortMap = { 剧本版权: "剧本", 主演片酬: "片酬", 服化道置景: "服化道", 摄影灯光器材: "摄影器材", 后期剪辑特效: "后期特效", 宣发投流素材: "宣发投流" };
      cDonut.setOption({
        tooltip: { ...tip, trigger: "item", formatter: "{b}<br/>实支金额：<b>{c} 万</b>（{d}%）" },
        legend: { bottom: 0, itemGap: 10, textStyle: { color: p.textSecondary, fontSize: 11 } },
        color: p.series,
        title: {
          text: `${total.toFixed(1)}万`,
          subtext: "总实支成本",
          left: "center",
          top: "35%",
          textStyle: { color: p.textPrimary, fontSize: 18, fontWeight: 700 },
          subtextStyle: { color: p.textSecondary, fontSize: 11 },
        },
        series: [
          {
            type: "pie",
            radius: ["41%", "58%"],
            center: ["50%", "42%"],
            avoidLabelOverlap: true,
            itemStyle: { borderRadius: 5, borderColor: p.tooltipBg, borderWidth: 2 },
            labelLine: { length: 10, length2: 10 },
            label: { color: p.textSecondary, fontSize: 11, lineHeight: 15, formatter: (x) => `${shortMap[x.name] || x.name}\n${x.percent}%` },
            data: data.cost_structure,
          },
        ],
      });
    }

    const cTrend = mount("chartMonthlyTrend");
    if (cTrend) {
      const m = data.monthly_trend;
      cTrend.setOption({
        tooltip: { ...tip, trigger: "axis" },
        legend: { top: 2, left: "center", itemGap: 24, textStyle: { color: p.textSecondary, fontSize: 12 } },
        grid: { left: 56, right: 62, top: 52, bottom: 32 },
        xAxis: { type: "category", data: m.months, boundaryGap: false, axisLine: { lineStyle: { color: p.splitLine } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
        yAxis: [
          { type: "value", name: "分账(万)", nameTextStyle: { color: p.textSecondary, fontSize: 11.5 }, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
          { type: "value", name: "热度(万)", nameTextStyle: { color: p.textSecondary, fontSize: 11.5 }, splitLine: { show: false }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
        ],
        series: [
          {
            name: "月度分账收入(万)",
            type: "line",
            smooth: true,
            symbolSize: 7,
            lineStyle: { width: 2.5, color: p.accent },
            itemStyle: { color: p.accent },
            areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: p.accent + "38" }, { offset: 1, color: p.accent + "03" }]) },
            data: m.total_revenue,
          },
          { name: "平均峰值热度(万)", type: "line", yAxisIndex: 1, smooth: true, symbolSize: 7, lineStyle: { width: 2.2, type: "dashed", color: p.positive }, itemStyle: { color: p.positive }, data: m.avg_heat },
        ],
      });
    }

    const cScatter = mount("chartRoiScatter");
    if (cScatter) {
      const byG = {};
      data.roi_scatter.forEach((item) => {
        if (!byG[item.genre]) byG[item.genre] = [];
        byG[item.genre].push({ value: [item.actual_cost, item.heat, item.roi], meta: item });
      });
      cScatter.setOption({
        color: p.series,
        tooltip: {
          ...tip,
          trigger: "item",
          formatter(params) {
            const m = params.data.meta;
            return `<div style="font-weight:600;margin-bottom:4px;">${m.title}（${m.code}）</div>实际投入：<b>${m.actual_cost} 万</b><br/>红果热度：<b>${m.heat} 万</b><br/>净 ROI：<b style="color:${p.accent};">${m.roi}x</b><br/><span style="font-size:11px;opacity:.7;">点击气泡进入档案</span>`;
          },
        },
        legend: { top: 0, right: 8, textStyle: { color: p.textSecondary, fontSize: 11.5 } },
        grid: { left: 54, right: 24, top: 42, bottom: 42 },
        xAxis: { type: "value", name: "实际投入(万)", nameLocation: "middle", nameGap: 26, nameTextStyle: { color: p.textSecondary, fontSize: 12 }, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
        yAxis: { type: "value", name: "红果热度(万)", nameTextStyle: { color: p.textSecondary, fontSize: 12 }, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
        series: Object.keys(byG).map((g) => ({
          name: g,
          type: "scatter",
          data: byG[g],
          symbolSize: (val) => Math.max(14, Math.min(46, 10 + (val[2] || 0) * 7.5)),
          itemStyle: { opacity: 0.84, borderWidth: 1.5, borderColor: p.tooltipBg },
        })),
      });
      cScatter.on("click", (params) => {
        const id = params.data && params.data.meta && params.data.meta.id;
        if (id) window.location.hash = `#/dramas/${id}`;
      });
    }

    const cRadar = mount("chartGenreRadar");
    if (cRadar) {
      const r = data.genre_radar;
      cRadar.setOption({
        color: p.series,
        tooltip: { ...tip, trigger: "item" },
        legend: { bottom: 0, textStyle: { color: p.textSecondary, fontSize: 11.5 } },
        radar: {
          center: ["50%", "44%"],
          radius: "60%",
          indicator: r.indicators,
          axisName: { color: p.textSecondary, fontSize: 12 },
          splitLine: { lineStyle: { color: p.splitLine } },
          splitArea: { areaStyle: { color: ["transparent", p.splitLine + "26"] } },
          axisLine: { lineStyle: { color: p.splitLine } },
        },
        series: [{ type: "radar", symbolSize: 5, lineStyle: { width: 2 }, areaStyle: { opacity: 0.1 }, data: r.series.map((s) => ({ name: `${s.name}(${s.count}部)`, value: s.value })) }],
      });
    }
  }

  function renderMiniCost(elId, breakdown) {
    disposeAll();
    const c = mount(elId);
    if (!c) return;
    const p = getPalette();
    c.setOption({
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      legend: { top: 0, right: 0, textStyle: { color: p.textSecondary, fontSize: 11.5 } },
      grid: { left: 42, right: 12, top: 32, bottom: 30 },
      xAxis: { type: "category", data: breakdown.categories.map((x) => x.slice(0, 4)), axisLabel: { color: p.textSecondary, fontSize: 11 }, axisLine: { lineStyle: { color: p.splitLine } } },
      yAxis: { type: "value", splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary, fontSize: 11 } },
      series: [
        { name: "科目预算", type: "bar", barMaxWidth: 14, itemStyle: { color: p.neutralBar, borderRadius: [3, 3, 0, 0] }, data: breakdown.planned },
        { name: "实际支出", type: "bar", barMaxWidth: 14, itemStyle: { color: p.accent, borderRadius: [3, 3, 0, 0] }, data: breakdown.actual },
      ],
    });
  }

  window.addEventListener("resize", () => instances.forEach((inst) => inst && inst.resize()));
  window.FLCharts = { renderDashboard, renderMiniCost, disposeAll };
})();
