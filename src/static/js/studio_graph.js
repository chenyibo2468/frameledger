/**
 * /studios 厂牌 · 题材 · 代表热剧收益关系力导向星图（本地 ECharts 5 Graph）。
 * 严守 85/10/5 审美：仅使用 3 档克制色阶，悬停单节点高亮关联星链、其余自动淡化。
 */
(function () {
  async function initStudioGraph() {
    const dom = document.getElementById("studioNetworkChart");
    if (!dom || typeof echarts === "undefined") return;

    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const chart = echarts.init(dom, { animation: !reduced, animationDuration: 360 });
    let payload = null;

    function palette() {
      const t = getComputedStyle(document.documentElement);
      const get = (k) => t.getPropertyValue("--" + k).trim();
      return {
        textPrimary: get("text-primary"),
        textSecondary: get("text-secondary"),
        splitLine: get("border-hairline"),
        tooltipBg: get("bg-elevated"),
        tooltipBorder: get("border-strong"),
        accent: get("accent"),
        positive: get("sem-positive"),
        slate: get("chart-slate") || "#4A607A",
      };
    }

    function render() {
      if (!payload) return;
      const p = palette();
      chart.resize();

      const catColors = [p.accent, p.slate, p.positive];
      chart.setOption({
        tooltip: {
          confine: true,
          backgroundColor: p.tooltipBg,
          borderColor: p.tooltipBorder,
          textStyle: { color: p.textPrimary, fontSize: 12 },
          formatter(params) {
            if (params.dataType === "edge") {
              return `${echarts.format.encodeHTML(params.data.source.split(":")[1] || "")} 关联权值：${params.data.value}`;
            }
            const m = (params.data && params.data.meta) || {};
            if (m.kind === "承制厂牌") {
              return [
                `<b>${echarts.format.encodeHTML(params.data.name)}</b>（${m.tier}级 · ${echarts.format.encodeHTML(m.city)}）`,
                `总制片 ${echarts.format.encodeHTML(m.producer)} · 导演 ${echarts.format.encodeHTML(m.director)}`,
                `承制 ${m.drama_count} 部 · 累计分账 <b>${m.total_revenue.toFixed(1)} 万</b> · 平均分账收入倍数 <b>${m.avg_revenue_multiple.toFixed(2)}x</b> · 平均 ROI ${m.avg_true_roi_pct == null ? "—" : m.avg_true_roi_pct.toFixed(1) + "%"}`,
                `<span style="opacity:.7">点击筛选该厂牌剧目</span>`,
              ].join("<br/>");
            }
            if (m.kind === "代表短剧") {
              return [
                `<b>《${echarts.format.encodeHTML(m.title)}》</b>（${m.code}）`,
                `${echarts.format.encodeHTML(m.genre)} · ${echarts.format.encodeHTML(m.stage)} · 热度 ${m.heat}W`,
                `累计分账 <b>${m.revenue.toFixed(1)} 万</b> · 分账收入倍数 <b>${m.revenue_multiple.toFixed(2)}x</b> · ROI ${m.true_roi_pct == null ? "—" : m.true_roi_pct.toFixed(1) + "%"}`,
                `<span style="opacity:.7">点击打开剧目档案</span>`,
              ].join("<br/>");
            }
            return [
              `<b>${echarts.format.encodeHTML(params.data.name)}</b>`,
              `在库 ${m.drama_count} 部 · 赛道累计分账 <b>${Number(m.total_revenue || 0).toFixed(1)} 万</b>`,
              `<span style="opacity:.7">点击查看赛道片单</span>`,
            ].join("<br/>");
          },
        },
        legend: {
          top: 4,
          right: 12,
          data: payload.categories.map((c) => c.name),
          textStyle: { color: p.textSecondary, fontSize: 11.5 },
        },
        color: catColors,
        series: [
          {
            type: "graph",
            layout: "force",
            roam: true,
            draggable: true,
            categories: payload.categories,
            data: payload.nodes,
            links: payload.links,
            force: {
              repulsion: 330,
              edgeLength: [72, 132],
              gravity: 0.12,
            },
            label: {
              show: true,
              position: "right",
              color: p.textPrimary,
              fontSize: 11,
            },
            labelLayout: { hideOverlap: true },
            lineStyle: {
              color: "source",
              curveness: 0.18,
              opacity: 0.34,
            },
            emphasis: {
              focus: "adjacency",
              lineStyle: { width: 2.6, opacity: 0.85 },
            },
            blur: {
              itemStyle: { opacity: 0.15 },
              lineStyle: { opacity: 0.08 },
              label: { opacity: 0.15 },
            },
          },
        ],
      }, true);

      chart.off("click");
      chart.on("click", (params) => {
        const url = params.data && params.data.meta && params.data.meta.url;
        if (url) location.assign(url);
      });
    }

    try {
      const resp = await fetch("/api/studios/network");
      const json = await resp.json();
      if (json.ok && json.data) {
        payload = json.data;
        render();
      }
    } catch (_e) {}

    window.addEventListener("frameledger:themechange", render);
    window.addEventListener("resize", () => chart.resize());
  }

  document.addEventListener("DOMContentLoaded", initStudioGraph);
})();
