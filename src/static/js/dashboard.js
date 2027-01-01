/**
 * /analytics 数据洞察看板：实时拉取 /api/analytics/overview 并驱动 7 种 ECharts 5 动态图表。
 * 支持多维筛选、双主题即时换肤重绘与点击柱体/气泡直达剧目详情页。
 */
(function () {
  const charts = {};
  let latestPayload = null;
  let requestNumber = 0;
  let compactLayout;
  let snapshot = "";
  let pending;

  function downloadChart(button) {
    const targetId = button.dataset.exportChart || button.dataset.exportSankey;
    const chart = echarts.getInstanceByDom(document.getElementById(targetId));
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

  const roiPct = value => value == null ? "—" : value.toFixed(1) + "%";

  const multiple = (value, pct) => pct == null ? "—" : value.toFixed(2) + "x";
  const returnTip = (value, pct) =>
    "分账收入倍数 " + multiple(value, pct) + "<br/>净投资回报率 ROI（%） " + roiPct(pct);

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
      kpiAvgRoi: multiple(summary.avg_revenue_multiple, summary.avg_true_roi_pct),
      basisCount: "已变现 " + summary.monetized_count + " 部",
      basisMean: multiple(summary.avg_revenue_multiple, summary.avg_true_roi_pct) + " / " + roiPct(summary.avg_true_roi_pct),
      basisPortfolio: multiple(summary.portfolio_revenue_multiple, summary.portfolio_true_roi_pct) + " / " + roiPct(summary.portfolio_true_roi_pct),
      kpiAvgReturn: `已变现 ${summary.monetized_count} 部 · 平均净投资回报率 ROI ${roiPct(summary.avg_true_roi_pct)}`,
      kpiPortfolioReturn: `全盘分账收入倍数 ${multiple(summary.portfolio_revenue_multiple, summary.portfolio_true_roi_pct)} · 净投资回报率 ROI ${roiPct(summary.portfolio_true_roi_pct)}`,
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
    // resize 会异步恢复上次悬浮框。先清除悬停坐标，避免回款同步重建图表后再访问旧 DOM。
    Object.values(charts).forEach(chart => chart.dispatchAction({ type: "hideTip" }));
    const commonTooltip = tooltipStyle(p);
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
              const badge = rate > 0 ? `超支 +${rate}%` : `结余 ${Math.abs(rate)}%`;
              return (
                `<div style="font-weight:600;margin-bottom:4px;">${echarts.format.encodeHTML(full)}</div>` +
                `核定预算：<b>${b.planned[idx]} 万</b><br/>` +
                `实际支出：<b>${b.actual[idx]} 万</b><br/>` +
                `控管结果：<span style="color:${rate > 0 ? p.accent : p.positive};font-weight:600;">${badge}</span><br/>` +
                returnTip(b.returns[idx].revenue_multiple, b.returns[idx].true_roi_pct) + "<br/>" +
                `<span style="font-size:11px;opacity:.72;">点击柱体直达剧目档案</span>`
              );
            },
          },
          legend: {
            top: 0,
            right: 8,
            textStyle: { color: p.textSecondary, fontSize: 12 },
          },
          grid: { left: 42, right: 14, top: 48, bottom: 76 },
          xAxis: {
            type: "category",
            data: b.full_titles.map((t) => (t.length <= 6 ? t : t.slice(0, 6) + "…")),
            axisLine: { lineStyle: { color: p.splitLine } },
            axisLabel: { color: p.textSecondary, fontSize: 11.5, rotate: 38, hideOverlap: true },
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
              name: "实际支出",
              type: "bar",
              barMaxWidth: 18,
              // 图例对半标出两种实支状态，柱体按各剧是否超支单独着色。
              itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                { offset: 0, color: p.accent }, { offset: 0.5, color: p.accent },
                { offset: 0.5, color: p.positive }, { offset: 1, color: p.positive },
              ]) },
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

    /* 3. 双轴平滑面积折线图：月度平均红果热度与累计分账趋势 */
    const cTrend = ensureChart("trend", "chartMonthlyTrend");
    if (cTrend) {
      const m = data.monthly_trend;
      cTrend.setOption(
        {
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
          legend: {
            top: 2,
            left: "center",
            itemGap: 10,
            textStyle: { color: p.textSecondary, fontSize: 12 },
          },
          grid: { left: 56, right: 62, top: 68, bottom: 32 },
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
              name: "月度分账",
              type: "line",
              smooth: true,
              symbol: "circle", symbolSize: 7,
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
              name: "平均热度",
              type: "line",
              yAxisIndex: 1,
              smooth: true,
              symbol: "circle", symbolSize: 7,
              lineStyle: { width: 2.2, type: "dashed", color: p.positive },
              itemStyle: { color: p.positive },
              data: m.avg_heat,
            },
          ],
        },
        true
      );
    }

    /* 2. 环形构成图：六大制作费用科目实支结构 */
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
                    摄影灯光器材: "摄影",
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

    /* 4. 多维散点气泡图：实际投入 × 红果热度 × 分账收入倍数（点击直达剧目详情） */
    const cScatter = ensureChart("scatter", "chartRoiScatter");
    if (cScatter) {
      const byGenre = {};
      data.roi_scatter.forEach((item) => {
        if (!byGenre[item.genre]) byGenre[item.genre] = [];
        byGenre[item.genre].push({
          value: [item.actual_cost, item.heat, item.revenue_multiple],
          meta: item,
        });
      });

      const genreKeys = Object.keys(byGenre);
      const sample = data.roi_scatter;
      const mean = key => sample.reduce((sum, d) => sum + d[key], 0) / sample.length;
      const avgCost = sample.length ? mean("actual_cost") : 0;
      const avgHeat = sample.length ? mean("heat") : 0;
      // 独立系列保留全样本参考线，即使通过图例暂时隐藏某个题材。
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
      const reg = data.intelligence && data.intelligence.regression;
      const regMetaEl = document.getElementById("scatterRegressionMeta");
      if (regMetaEl && reg && reg.sample_count >= 3) {
        regMetaEl.textContent = `虚线为样本均值与 OLS 回归趋势线（r = ${reg.pearson_r}，R² = ${reg.r_squared}，${reg.strength_label}）`;
      }
      const regLine = reg && reg.line_points && reg.line_points.length === 2
        ? [{
            name: "OLS 回归趋势线",
            type: "line",
            showSymbol: false,
            silent: true,
            lineStyle: { width: 2, type: "dotted", color: p.accent, opacity: 0.85 },
            data: reg.line_points,
          }]
        : [];
      cScatter.setOption(
        {
          color: p.series,
          tooltip: {
            ...commonTooltip,
            trigger: "item",
            formatter(params) {
              if (!params.data || !params.data.meta) return "";
              const m = params.data.meta;
              return (
                `<div style="font-weight:600;margin-bottom:4px;">${echarts.format.encodeHTML(m.title)}（${echarts.format.encodeHTML(m.code)}）</div>` +
                `题材赛道：${m.genre} · ${m.stage}<br/>` +
                `实际投入：<b>${m.actual_cost} 万</b><br/>` +
                `红果峰值热度：<b>${m.heat} 万</b><br/>` +
                `累计分账：<b>${m.revenue} 万</b><br/>${returnTip(m.revenue_multiple, m.true_roi_pct)}${m.is_estimated_cost ? "（按预算估算）" : ""}<br/>` +
                `<span style="font-size:11px;opacity:.72;">点击气泡进入详情档案</span>`
              );
            },
          },
          legend: {
            top: 0,
            right: 8,
            textStyle: { color: p.textSecondary, fontSize: 11.5 },
          },
          grid: { left: 54, right: 24, top: 84, bottom: 42 },
          xAxis: {
            type: "value",
            min: ({ min, max }) => sample.length ? Math.max(0, Math.floor(min - Math.max(3, (max - min) * 0.12))) : 0,
            max: ({ min, max }) => sample.length ? Math.ceil(max + Math.max(3, (max - min) * 0.12)) : 1,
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
            max: ({ max }) => sample.length ? Math.ceil(max * 1.13 / 100) * 100 : 1,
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
          })).concat(reference, regLine),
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
          tooltip: {
            ...commonTooltip, trigger: "item",
            formatter({ data: s }) {
              const m = s.raw_metrics;
              const raw = [
                m.heated_count ? m.avg_heat + " 万" : "暂无热度样本",
                m.monetized_count ? m.avg_revenue_multiple.toFixed(2) + "x<br/>平均净投资回报率 ROI（%） " + roiPct(m.avg_true_roi_pct) : "暂无分账样本",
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
          legend: {
            bottom: 0,
            textStyle: { color: p.textSecondary, fontSize: 11.5 },
          },
          radar: {
            center: ["50%", "40%"],
            radius: "53%",
            indicator: r.indicators,
            axisName: { color: p.textSecondary, fontSize: 12 },
            splitLine: { lineStyle: { color: p.splitLine } },
            splitArea: { areaStyle: { color: ["transparent", p.subtle] } },
            axisLine: { lineStyle: { color: p.splitLine } },
          },
          series: r.series.map(s => {
            const name = s.name + "(" + s.count + "部)";
            return {
              name, type: "radar", symbolSize: 5,
              lineStyle: { width: 2 }, areaStyle: { opacity: 0.08 },
              emphasis: { focus: "series", lineStyle: { width: 3.2 }, areaStyle: { opacity: 0.24 } },
              blur: { lineStyle: { opacity: 0.14 }, areaStyle: { opacity: 0.02 } },
              data: [{ ...s, name }],
            };
          }),
        },
        true
      );
    }

    renderCompliance(data, p, commonTooltip);
    renderCashflow(data.revenue_cashflow, p, commonTooltip);
    renderPortfolioSankey(data.financial_sankey, p, commonTooltip);
    const samples = {
      chartBudgetCompare: data.budget_vs_actual.ids, chartCostDonut: data.cost_structure,
      chartMonthlyTrend: data.monthly_trend.months, chartRoiScatter: data.roi_scatter,
      chartGenreRadar: data.genre_radar.series, chartCompliance: data.compliance_distribution.studios,
      chartRevenueCashflow: data.revenue_cashflow.months,
      sankeyPortfolioCanvas: (data.financial_sankey && data.financial_sankey.links) || [],
    };
    document.querySelectorAll("[data-export-chart], [data-export-sankey]").forEach(button => {
      const key = button.dataset.exportChart || button.dataset.exportSankey;
      button.disabled = !(samples[key] && samples[key].length);
    });
  }

  function renderPortfolioSankey(sankey, p, commonTooltip) {
    const chart = ensureChart("sankey", "sankeyPortfolioCanvas");
    if (!chart) return;
    const links = (sankey && sankey.links) || [];
    const nodes = (sankey && sankey.nodes) || [];
    chart.resize();
    if (!links.length) {
      chart.setOption({
        title: { text: "当前筛选下暂无资金流向明细", left: "center", top: "middle", textStyle: { color: p.textSecondary, fontSize: 14 } }
      }, true);
      return;
    }
    const kindColor = {
      cost: p.neutralBar,
      genre: p.series[3],
      channel: p.positive,
      wip: p.series[2],
    };
    chart.setOption({
      tooltip: {
        ...commonTooltip,
        trigger: "item",
        formatter(params) {
          if (params.dataType === "edge") {
            return `${echarts.format.encodeHTML(params.data.source)} → ${echarts.format.encodeHTML(params.data.target)}<br/>流转金额：<b>${Number(params.data.value).toFixed(2)} 万元</b>`;
          }
          return `<b>${echarts.format.encodeHTML(params.name)}</b><br/>节点汇总：${Number(params.value || 0).toFixed(2)} 万元`;
        },
      },
      series: [{
        type: "sankey",
        left: 14,
        right: 118,
        top: 14,
        bottom: 14,
        nodeWidth: 12,
        nodeGap: 10,
        emphasis: { focus: "adjacency" },
        lineStyle: { color: "gradient", curveness: 0.48, opacity: 0.36 },
        label: { color: p.textPrimary, fontSize: 11.5 },
        data: nodes.map(n => ({
          name: n.name,
          itemStyle: { color: kindColor[n.kind] || p.neutralBar, borderWidth: 0 },
        })),
        links,
      }],
    }, true);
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
        const roi = s.monetized_count ? s.avg_revenue_multiple.toFixed(2) + "x / " + roiPct(s.avg_true_roi_pct) : "暂无分账";
        return lines.join("\n") + (compact ? "\n" : "    ") + roi;
      });
      const maxLines = Math.max(1, ...labels.map(l => l.split("\n").length));
      const top = compact ? 76 : 42;
      const height = top + 42 + Math.max(100, studios.length * Math.max(34, maxLines * 16 + 10));
      chart.getDom().style.height = height + "px";
      chart.resize();
      if (!studios.length) {
        chart.setOption({ title: { text: "当前筛选下暂无剧目", left: "center", top: "middle",
          textStyle: { color: p.textSecondary, fontSize: 14 } } }, true);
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
              "<br/>有分账 " + s.monetized_count + " 部<br/>" + returnTip(s.avg_revenue_multiple, s.avg_true_roi_pct) + "<br/>点击查看该厂牌剧目";
          }
        },
        legend: { top: 0, itemWidth: 12, itemHeight: 9, itemGap: 12, selectedMode: false,
          textStyle: { color: p.textSecondary, fontSize: 12 },
          formatter: name => name + " " + distribution[name] },
        grid: { left: 0, right: 12, top, bottom: 8, containLabel: true },
        xAxis: { type: "value", minInterval: 1, splitNumber: compact ? 2 : 5,
          splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } },
          axisLabel: { color: p.textSecondary, hideOverlap: true } },
        yAxis: { type: "category", inverse: true, data: labels,
          axisLine: { show: false }, axisTick: { show: false },
          axisLabel: { color: p.textPrimary, fontSize: 12, interval: 0, margin: 12, lineHeight: 16 } },
        series: groups.map(name => ({
          name, type: "bar", stack: "tiers", barMaxWidth: 16,
          data: studios.map(s => s.distribution[name]),
        })),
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
      xAxis: { type: "category", data: flow.months, axisLabel, axisTick: { show: false },
        axisLine: { lineStyle: { color: p.splitLine } } },
      yAxis: [
        { type: "value", name: "万元", nameTextStyle: axisLabel, axisLabel,
          splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } } },
        { type: "value", min: 0, max: 100, axisLabel: { ...axisLabel, formatter: "{value}%" },
          splitLine: { show: false } }
      ],
      series: [
        ...names.map((name, i) => ({ name, type: "bar", stack: "分账", barMaxWidth: 48,
          itemStyle: { color: colors[i] }, data: flow.channels[name] })),
        { name: "累计回款率", type: "line", yAxisIndex: 1, smooth: 0.25, symbol: "circle",
          symbolSize: 6, itemStyle: { color: p.accent }, data: flow.cumulative_collection_rate }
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
        renderDiagnostics(latestPayload, params);
        // 首次取数后厂牌图会按行数增高，重新定位从回款台账直达的账期图。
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
    document.querySelectorAll("[data-export-chart], [data-export-sankey]").forEach(button => {
      button.addEventListener("click", () => downloadChart(button));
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

  function renderDiagnostics(data, params) {
    const intel = data && data.intelligence;
    if (!intel) return;
    const scoreEl = document.getElementById("diagHealthScore");
    if (scoreEl) scoreEl.textContent = Number(intel.health_score || 0).toFixed(1);
    const mdBtn = document.getElementById("diagExportMdBtn");
    const qs = params && params.toString();
    const suffix = qs ? "?" + qs : "";
    if (mdBtn) mdBtn.href = "/api/analytics/report.md" + suffix;
    const xlsxBtn = document.getElementById("exportXlsxBtn");
    if (xlsxBtn) xlsxBtn.href = "/api/export/workbook.xlsx" + suffix;
    const zipBtn = document.getElementById("exportZipBtn");
    if (zipBtn) zipBtn.href = "/api/export/audit-pack.zip" + suffix;
    const hlEl = document.getElementById("diagHeadlines");
    if (hlEl) {
      hlEl.innerHTML = (intel.headlines || [])
        .map((line) => `<li>${echarts.format.encodeHTML(line)}</li>`)
        .join("");
    }
    const countEl = document.getElementById("diagAnomalyCount");
    const aRows = document.getElementById("diagAnomalyRows");
    if (countEl) countEl.textContent = `共检出 ${(intel.anomalies || []).length} 笔显著异常凭证`;
    if (aRows) {
      if (!intel.anomalies || !intel.anomalies.length) {
        aRows.innerHTML = `<tr><td colspan="4" class="text-muted">当前口径内无显著偏离均值的异常成本凭证。</td></tr>`;
      } else {
        aRows.innerHTML = intel.anomalies
          .map(
            (a) => `
          <tr>
            <td>
              <span class="badge ${a.severity === "高危失血" ? "badge-accent" : "badge-warning"}">${echarts.format.encodeHTML(a.severity)}</span>
              <a href="/dramas/${a.drama_id}#budget-panel" style="font-weight:600;margin-left:4px;">${echarts.format.encodeHTML(a.drama_title)}</a>
            </td>
            <td>${echarts.format.encodeHTML(a.category)}</td>
            <td class="num-right mono">${a.actual_amount.toFixed(2)} <span class="text-muted">/ ${a.peer_mean.toFixed(2)}万</span></td>
            <td class="num-right mono text-accent"><strong>+${a.z_score.toFixed(2)}σ</strong></td>
          </tr>`
          )
          .join("");
      }
    }
    const sRows = document.getElementById("diagSweetSpotRows");
    if (sRows) {
      if (!intel.sweet_spots || !intel.sweet_spots.length) {
        sRows.innerHTML = `<tr><td colspan="4" class="text-muted">当前口径尚无已分账剧目可测算预算甜点区间。</td></tr>`;
      } else {
        sRows.innerHTML = intel.sweet_spots
          .map(
            (sp) => `
          <tr>
            <td><strong>${echarts.format.encodeHTML(sp.genre)}</strong> <span class="text-muted mono">(${sp.sample_count})</span></td>
            <td class="mono">${echarts.format.encodeHTML(sp.sweet_spot_range)}</td>
            <td class="num-right mono text-positive"><strong>${sp.avg_revenue_multiple.toFixed(2)}x</strong> / ${roiPct(sp.avg_true_roi_pct)}</td>
            <td>
              <a href="/dramas/${sp.best_drama_id}" style="font-weight:600;">《${echarts.format.encodeHTML(sp.best_drama_title)}》</a>
              <div class="text-muted" style="font-size:12px;">${echarts.format.encodeHTML(sp.advice)}</div>
            </td>
          </tr>`
          )
          .join("");
      }
    }

    const efcCount = document.getElementById("diagEfcCount");
    const efcRows = document.getElementById("diagEfcRows");
    const alerts = intel.efc_alerts || [];
    if (efcCount) efcCount.textContent = `在拍剧扫描检出 ${alerts.length} 项完工风险预警`;
    if (efcRows) {
      if (!alerts.length) {
        efcRows.innerHTML = `<tr><td colspan="6" class="text-muted">当前在制剧目成本燃尽速率整体可控，暂未预测到越级或超支风险。</td></tr>`;
      } else {
        efcRows.innerHTML = alerts
          .map(
            (e) => `
          <tr>
            <td>
              <span class="badge ${e.will_escalate_future ? "badge-accent" : "badge-warning"}">${echarts.format.encodeHTML(e.risk_level)}</span>
              <a href="/dramas/${e.drama_id}" style="font-weight:600;margin-left:4px;">${echarts.format.encodeHTML(e.drama_title)}</a>
            </td>
            <td class="mono">${e.progress_pct.toFixed(0)}% · ${echarts.format.encodeHTML(e.stage)}</td>
            <td class="num-right mono">${e.planned_budget.toFixed(1)} / ${e.actual_cost.toFixed(1)}万</td>
            <td class="num-right mono ${e.projected_overrun > 0 ? "text-accent" : ""}"><strong>${e.efc.toFixed(1)}万</strong> (${e.projected_overrun_pct >= 0 ? "+" : ""}${e.projected_overrun_pct.toFixed(1)}%)</td>
            <td class="num-right mono">${e.cpi.toFixed(2)}</td>
            <td><span class="mono">${echarts.format.encodeHTML(e.projected_tier)}</span><div class="text-muted" style="font-size:12px;">${echarts.format.encodeHTML(e.summary)}</div></td>
          </tr>`
          )
          .join("");
      }
    }
  }
})();
