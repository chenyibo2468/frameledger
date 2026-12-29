/**
 * FrameLedger v3.0.0（Stage 4）ECharts 5 动态可视化渲染器
 * 7 大看板图 + 2× 高清 PNG 导出 + 气泡四象限参考线 + 雷达聚焦 + 单剧迷你成本图。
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
        bgSurface: "#15171A",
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
      bgSurface: "#FBF9F5",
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

  function exportChartPng(elId, title) {
    const dom = document.getElementById(elId);
    if (!dom || typeof echarts === "undefined") return;
    const inst = echarts.getInstanceByDom(dom);
    if (!inst) return;
    const p = getPalette();
    const date = new Date().toLocaleDateString("sv-SE");
    const link = document.createElement("a");
    link.download = `${title || elId}-${date}.png`;
    link.href = inst.getDataURL({ type: "png", pixelRatio: 2, backgroundColor: p.bgSurface });
    link.click();
  }

  function renderDashboard(data, onStudioClick) {
    disposeAll();
    const p = getPalette();
    const tip = {
      confine: true,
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
              `控管：<span style="color:${rate > 0 ? p.accent : p.positive};font-weight:600;">${rate > 0 ? "超支 +" + rate + "%" : "结余 " + Math.abs(rate) + "%"}</span><br/>` +
              `<span style="font-size:11px;opacity:.7;">点击柱体直达剧目档案</span>`
            );
          },
        },
        legend: { top: 0, right: 8, textStyle: { color: p.textSecondary, fontSize: 12 } },
        grid: { left: 60, right: 18, top: 44, bottom: 64 },
        xAxis: {
          type: "category",
          data: b.full_titles.map((t) => (t.length <= 6 ? t : t.slice(0, 6) + "…")),
          axisLine: { lineStyle: { color: p.splitLine } },
          axisLabel: { color: p.textSecondary, fontSize: 11.5, rotate: 28, interval: 0 },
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
            name: "实际支出",
            type: "bar",
            barMaxWidth: 18,
            itemStyle: {
              color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                { offset: 0, color: p.accent }, { offset: 0.5, color: p.accent },
                { offset: 0.5, color: p.positive }, { offset: 1, color: p.positive },
              ]),
            },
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
        tooltip: {
          ...tip,
          trigger: "axis",
          formatter(items) {
            if (!items || !items.length) return "";
            const i = items[0].dataIndex;
            return [
              `<b>${m.months[i]} 上线</b>`,
              `上线剧数：${m.release_count[i]} 部`,
              `当月上线剧累计分账：${m.total_revenue[i].toFixed(2)} 万元`,
              `平均红果峰值热度：${m.avg_heat[i].toLocaleString()} 万`,
            ].join("<br/>");
          },
        },
        legend: { top: 2, left: "center", itemGap: 24, textStyle: { color: p.textSecondary, fontSize: 12 } },
        grid: { left: 56, right: 62, top: 52, bottom: 32 },
        xAxis: { type: "category", data: m.months, boundaryGap: false, axisLine: { lineStyle: { color: p.splitLine } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
        yAxis: [
          { type: "value", name: "分账(万)", nameTextStyle: { color: p.textSecondary, fontSize: 11.5 }, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
          { type: "value", name: "热度(万)", nameTextStyle: { color: p.textSecondary, fontSize: 11.5 }, splitLine: { show: false }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
        ],
        series: [
          {
            name: "月度分账",
            type: "line",
            smooth: true,
            symbolSize: 7,
            lineStyle: { width: 2.5, color: p.accent },
            itemStyle: { color: p.accent },
            areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: p.accent + "38" }, { offset: 1, color: p.accent + "03" }]) },
            data: m.total_revenue,
          },
          { name: "平均热度", type: "line", yAxisIndex: 1, smooth: true, symbolSize: 7, lineStyle: { width: 2.2, type: "dashed", color: p.positive }, itemStyle: { color: p.positive }, data: m.avg_heat },
        ],
      });
    }

    const cScatter = mount("chartRoiScatter");
    if (cScatter) {
      const sample = data.roi_scatter;
      const byG = {};
      sample.forEach((item) => {
        if (!byG[item.genre]) byG[item.genre] = [];
        byG[item.genre].push({ value: [item.actual_cost, item.heat, item.roi], meta: item });
      });
      const avgCost = sample.length ? sample.reduce((s, d) => s + d.actual_cost, 0) / sample.length : 0;
      const avgHeat = sample.length ? sample.reduce((s, d) => s + d.heat, 0) / sample.length : 0;
      const reference = {
        type: "scatter",
        silent: true,
        data: [],
        tooltip: { show: false },
        markLine: {
          silent: true,
          symbol: "none",
          precision: 2,
          animation: false,
          lineStyle: { type: "dashed", width: 1, color: p.textSecondary, opacity: 0.72 },
          label: { color: p.textSecondary, fontSize: 10, formatter: "{b}", backgroundColor: p.tooltipBg, padding: 3 },
          data: sample.length
            ? [
                { name: "平均投入 " + avgCost.toFixed(2), xAxis: avgCost, label: { position: "insideEndTop" } },
                { name: "平均热度 " + Math.round(avgHeat), yAxis: avgHeat, label: { position: "insideEndTop" } },
              ]
            : [],
        },
      };
      cScatter.setOption({
        color: p.series,
        tooltip: {
          ...tip,
          trigger: "item",
          formatter(params) {
            if (!params.data || !params.data.meta) return "";
            const m = params.data.meta;
            return `<div style="font-weight:600;margin-bottom:4px;">${m.title}（${m.code}）</div>实际投入：<b>${m.actual_cost} 万</b><br/>红果热度：<b>${m.heat} 万</b><br/>净 ROI：<b style="color:${p.accent};">${m.roi}x</b><br/><span style="font-size:11px;opacity:.7;">点击气泡进入档案</span>`;
          },
        },
        legend: { top: 0, right: 8, textStyle: { color: p.textSecondary, fontSize: 11.5 } },
        grid: { left: 54, right: 24, top: 68, bottom: 42 },
        xAxis: { type: "value", name: "实际投入(万)", nameLocation: "middle", nameGap: 26, nameTextStyle: { color: p.textSecondary, fontSize: 12 }, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
        yAxis: { type: "value", name: "红果热度(万)", nameTextStyle: { color: p.textSecondary, fontSize: 12 }, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary, fontSize: 11.5 } },
        series: Object.keys(byG)
          .map((g) => ({
            name: g,
            type: "scatter",
            data: byG[g],
            symbolSize: (val) => Math.max(14, Math.min(46, 10 + (val[2] || 0) * 7.5)),
            itemStyle: { opacity: 0.84, borderWidth: 1.5, borderColor: p.tooltipBg },
          }))
          .concat(reference),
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
        tooltip: {
          ...tip,
          trigger: "item",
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
              `<b>${s.name}</b>　得分 / 业务均值`,
              ...r.indicators.map((axis, i) => `${axis.name}　${s.value[i].toFixed(1)} 分 / ${raw[i]}`),
              `有热度 ${m.heated_count} 部 · 有分账 ${m.monetized_count} 部`,
            ].join("<br/>");
          },
        },
        legend: { bottom: 0, textStyle: { color: p.textSecondary, fontSize: 11.5 } },
        radar: {
          center: ["50%", "42%"],
          radius: "56%",
          indicator: r.indicators,
          axisName: { color: p.textSecondary, fontSize: 12 },
          splitLine: { lineStyle: { color: p.splitLine } },
          splitArea: { areaStyle: { color: ["transparent", p.splitLine + "26"] } },
          axisLine: { lineStyle: { color: p.splitLine } },
        },
        series: r.series.map((s) => {
          const name = `${s.name}(${s.count}部)`;
          return {
            name,
            type: "radar",
            symbolSize: 5,
            lineStyle: { width: 2 },
            areaStyle: { opacity: 0.08 },
            emphasis: { focus: "series", lineStyle: { width: 3.2 }, areaStyle: { opacity: 0.24 } },
            blur: { lineStyle: { opacity: 0.14 }, areaStyle: { opacity: 0.02 } },
            data: [{ ...s, name }],
          };
        }),
      });
    }

    const cComp = mount("chartCompliance");
    if (cComp && data.compliance_distribution) {
      const { studios, distribution } = data.compliance_distribution;
      const compact = cComp.getWidth() < 490;
      const labels = studios.map((s) => {
        const roi = s.monetized_count ? s.avg_roi.toFixed(2) + "x" : "暂无分账";
        return compact ? `${s.name}\n${roi}` : `${s.name}    ${roi}`;
      });
      const height = (compact ? 76 : 42) + 42 + Math.max(100, studios.length * (compact ? 42 : 34));
      cComp.getDom().style.height = height + "px";
      cComp.resize();
      if (!studios.length) {
        cComp.setOption({ title: { text: "当前筛选下暂无剧目", left: "center", top: "middle", textStyle: { color: p.textSecondary, fontSize: 14 } } });
      } else {
        const groups = ["三类自审", "二类省局", "一类重点", "越线提级"];
        cComp.setOption({
          color: [p.neutralBar, p.textSecondary, p.textPrimary, p.accent],
          tooltip: {
            ...tip,
            trigger: "axis",
            axisPointer: { type: "shadow" },
            formatter(params) {
              const s = studios[params[0].dataIndex];
              return (
                `<b>${s.name}</b> · ${s.count} 部<br/>` +
                params.map((v) => v.marker + v.seriesName + " " + v.value + " 部").join("<br/>") +
                `<br/>有分账 ${s.monetized_count} 部 · 平均净 ROI ${s.avg_roi.toFixed(2)}x`
              );
            },
          },
          legend: {
            top: 0,
            itemWidth: 12,
            itemHeight: 9,
            itemGap: 12,
            selectedMode: false,
            textStyle: { color: p.textSecondary, fontSize: 12 },
            formatter: (name) => `${name} ${distribution[name] || 0}`,
          },
          grid: { left: 0, right: 12, top: compact ? 72 : 42, bottom: 8, containLabel: true },
          xAxis: { type: "value", minInterval: 1, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } }, axisLabel: { color: p.textSecondary } },
          yAxis: { type: "category", inverse: true, data: labels, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: p.textPrimary, fontSize: 12, interval: 0, margin: 12 } },
          series: groups.map((name) => ({ name, type: "bar", stack: "tiers", barMaxWidth: 16, data: studios.map((s) => s.distribution[name]) })),
        });
        cComp.on("click", (params) => {
          const st = studios[params.dataIndex];
          if (st && onStudioClick) onStudioClick(st.studio_id);
        });
      }
    }

    const cFlow = mount("chartRevenueCashflow");
    if (cFlow && data.revenue_cashflow) {
      const flow = data.revenue_cashflow;
      if (!flow.months.length) {
        cFlow.setOption({ title: { text: "当前筛选下暂无回款流水", left: "center", top: "middle", textStyle: { color: p.textSecondary, fontSize: 14 } } });
      } else {
        const names = ["IAA广告分账", "保底买断", "阶梯激励", "版权二轮"];
        const colors = [p.series[3], p.neutralBar, p.positive, p.series[4]];
        const axisLabel = { color: p.textSecondary, fontSize: 11 };
        cFlow.setOption({
          legend: { top: 0, itemWidth: 13, itemHeight: 9, itemGap: 12, selectedMode: false, textStyle: axisLabel },
          grid: { top: 64, left: 48, right: 48, bottom: 34 },
          tooltip: {
            ...tip,
            trigger: "axis",
            axisPointer: { type: "shadow" },
            formatter(items) {
              const i = items[0].dataIndex;
              const money = (n) => Number(n).toFixed(2) + " 万元";
              return [
                `<b>${flow.months[i]} 结算</b>`,
                ...items.filter((v) => v.seriesType === "bar").map((v) => `${v.marker}${v.seriesName}　${money(v.value)}`),
                `已到账　${money(flow.received[i])}`,
                `对账中　${money(flow.reconciling[i])}`,
                `累计回款率　<b>${flow.cumulative_collection_rate[i].toFixed(2)}%</b>`,
              ].join("<br/>");
            },
          },
          xAxis: { type: "category", data: flow.months, axisLabel, axisTick: { show: false }, axisLine: { lineStyle: { color: p.splitLine } } },
          yAxis: [
            { type: "value", name: "万元", nameTextStyle: axisLabel, axisLabel, splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } } },
            { type: "value", min: 0, max: 100, axisLabel: { ...axisLabel, formatter: "{value}%" }, splitLine: { show: false } },
          ],
          series: [
            ...names.map((name, idx) => ({ name, type: "bar", stack: "分账", barMaxWidth: 44, itemStyle: { color: colors[idx] }, data: flow.channels[name] })),
            { name: "累计回款率", type: "line", yAxisIndex: 1, smooth: 0.25, symbol: "circle", symbolSize: 6, itemStyle: { color: p.accent }, data: flow.cumulative_collection_rate },
          ],
        });
      }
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
  window.FLCharts = { renderDashboard, renderMiniCost, exportChartPng, disposeAll };
})();
