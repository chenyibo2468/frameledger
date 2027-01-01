/**
 * 多剧横向竞品对标页：表单拼接 IDs 与双 ECharts 对比图（六科目分组柱图 + 五维雷达叠图）。
 */
(function () {
  const form = document.getElementById("comparePickerForm");
  if (form) {
    form.addEventListener("submit", (e) => {
      const ids = Array.from(form.querySelectorAll("[data-compare-slot]"))
        .map((sel) => sel.value.trim())
        .filter(Boolean);
      const unique = Array.from(new Set(ids));
      if (unique.length < 2) {
        e.preventDefault();
        alert("请至少选择 2 部不同的短剧进行横向对比。");
        return;
      }
      document.getElementById("compareIdsHidden").value = unique.join(",");
      // 移除空槽参数让 URL 保持干净 ?ids=1,9
      form.querySelectorAll("[data-compare-slot]").forEach((sel) => sel.removeAttribute("name"));
    });
  }

  const payloadNode = document.getElementById("compareChartPayload");
  if (!payloadNode || typeof echarts === "undefined") return;
  const data = JSON.parse(payloadNode.textContent || "{}");
  const costDom = document.getElementById("compareCostChart");
  const radarDom = document.getElementById("compareRadarChart");
  if (!costDom || !radarDom) return;

  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const costChart = echarts.init(costDom, { animation: !reduced, animationDuration: 360 });
  const radarChart = echarts.init(radarDom, { animation: !reduced, animationDuration: 360 });

  function readTokens() {
    const t = getComputedStyle(document.documentElement);
    const get = (k) => t.getPropertyValue("--" + k).trim();
    return {
      textPrimary: get("text-primary"),
      textSecondary: get("text-secondary"),
      splitLine: get("border-hairline"),
      tooltipBg: get("bg-elevated"),
      tooltipBorder: get("border-strong"),
      palette: [get("accent"), get("sem-positive"), get("chart-slate")],
    };
  }

  function render() {
    const p = readTokens();
    const tip = {
      confine: true,
      backgroundColor: p.tooltipBg,
      borderColor: p.tooltipBorder,
      borderWidth: 1,
      textStyle: { color: p.textPrimary, fontSize: 12.5 },
    };

    costChart.setOption(
      {
        color: p.palette,
        tooltip: { ...tip, trigger: "axis", axisPointer: { type: "shadow" } },
        legend: { top: 0, right: 8, textStyle: { color: p.textSecondary, fontSize: 12 } },
        grid: { left: 46, right: 16, top: 44, bottom: 42 },
        xAxis: {
          type: "category",
          data: (data.categories || []).map((c) => c.slice(0, 4)),
          axisLine: { lineStyle: { color: p.splitLine } },
          axisLabel: { color: p.textSecondary, fontSize: 12 },
        },
        yAxis: {
          type: "value",
          name: "万元",
          nameTextStyle: { color: p.textSecondary, fontSize: 11.5 },
          splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } },
          axisLabel: { color: p.textSecondary, fontSize: 11.5 },
        },
        series: (data.cost_series || []).map((s) => ({
          name: s.name,
          type: "bar",
          barMaxWidth: 24,
          itemStyle: { borderRadius: [4, 4, 0, 0] },
          data: s.data,
        })),
      },
      true
    );

    radarChart.setOption(
      {
        color: p.palette,
        tooltip: { ...tip, trigger: "item" },
        legend: { bottom: 0, textStyle: { color: p.textSecondary, fontSize: 12 } },
        radar: {
          center: ["50%", "44%"],
          radius: "60%",
          indicator: data.radar.indicators || [],
          axisName: { color: p.textSecondary, fontSize: 11.5 },
          splitLine: { lineStyle: { color: p.splitLine } },
          splitArea: { areaStyle: { color: ["transparent", "transparent"] } },
          axisLine: { lineStyle: { color: p.splitLine } },
        },
        series: [
          {
            type: "radar",
            symbolSize: 5,
            lineStyle: { width: 2.2 },
            areaStyle: { opacity: 0.14 },
            data: data.radar.series || [],
          },
        ],
      },
      true
    );
  }

  render();
  window.addEventListener("frameledger:themechange", render);
  window.addEventListener("resize", () => {
    costChart.resize();
    radarChart.resize();
  });
})();
