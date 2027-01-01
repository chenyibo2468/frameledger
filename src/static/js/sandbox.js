/**
 * 单剧档案页：三合一量化决策实验室（三模式盈亏沙盘 + 蒙特卡洛 1,000 次风险直方图 + 资金桑基/瀑布流）
 * + 估算流水一键核销转实盘弹窗。
 */
(function () {
  function initSandboxLab() {
    const root = document.getElementById("breakevenSandbox");
    if (!root || typeof echarts === "undefined") return;

    const chartDom = document.getElementById("sandboxChart");
    const mcDom = document.getElementById("monteCarloChart");
    const sankeyDom = document.getElementById("dramaSankeyChart");
    const waterfallDom = document.getElementById("dramaWaterfallChart");

    const slDelta = document.getElementById("sbBudgetDelta");
    const slHeat = document.getElementById("sbTargetHeat");
    const slEcpm = document.getElementById("sbEcpm");
    const outDelta = document.getElementById("sbBudgetDeltaVal");
    const outHeat = document.getElementById("sbTargetHeatVal");
    const outEcpm = document.getElementById("sbEcpmVal");

    const dramaId = Number(root.dataset.dramaId);
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const animOpts = { animation: !reduced, animationDuration: 260 };

    const chart = echarts.init(chartDom, animOpts);
    let mcChart = null;
    let sankeyChart = null;
    let waterfallChart = null;
    let activeTab = "sandbox";
    let currentModel = "iaa_free";
    let lastData = null;
    let lastFlowData = null;
    let timer = null;

    function tokens() {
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
        warning: get("sem-warning"),
        neutralBar: get("chart-neutral") || "#6B7280",
      };
    }

    function renderSandboxChart(data) {
      const p = tokens();
      const m = data.metrics;
      const s = data.series;

      document.getElementById("sbKpiCost").textContent = `${m.sim_cost.toFixed(2)} 万`;
      document.getElementById("sbKpiRev").textContent = `${m.sim_revenue.toFixed(2)} 万`;
      const profitEl = document.getElementById("sbKpiProfit");
      profitEl.textContent = `${m.sim_profit >= 0 ? "+" : ""}${m.sim_profit.toFixed(2)} 万`;
      profitEl.className = `kpi-value mono ${m.sim_profit >= 0 ? "text-positive" : "is-accent"}`;
      document.getElementById("sbKpiRoi").textContent = `${m.sim_revenue_multiple.toFixed(2)}x`;
      document.getElementById("sbKpiBreakeven").textContent = `${Number(m.breakeven_heat).toLocaleString()}W`;
      document.getElementById("sbKpiTrueRoi").textContent = m.sim_true_roi_pct == null ? "—" : m.sim_true_roi_pct.toFixed(1) + "%";
      const limit = document.getElementById("sbLimit");
      const warning = m.breakeven_exceeds_slider ? "超出滑块上限（" + m.slider_max_heat.toLocaleString("en-US") + "W）" : "";
      limit.hidden = !warning;
      limit.textContent = warning;
      limit.parentElement.classList.toggle("limit-warning", !!warning);
      const advice = document.getElementById("sbAdviceText");
      advice.classList.toggle("limit-warning", !!warning);
      advice.textContent = data.advice;
      if (warning) {
        const notice = document.createElement("strong");
        advice.textContent = data.advice.replace(/保本热度 [\d,]+W 超出当前滑块上限 [\d,]+W。/, "").trim();
        notice.textContent = "保本线" + warning;
        advice.prepend(notice, document.createElement("br"));
      }
      const tierEl = document.getElementById("sbKpiTier");
      tierEl.textContent = m.triggers_escalation ? `${m.sim_tier}（越线！）` : m.sim_tier;
      tierEl.className = `kpi-sub ${m.triggers_escalation ? "text-accent" : ""}`;

      const cmpEl = document.getElementById("sbModelCompare");
      if (cmpEl && Array.isArray(data.model_compare)) {
        cmpEl.innerHTML = data.model_compare
          .map(
            (row) => `
          <div class="mc-cmp-card ${row.key === currentModel ? "is-current" : ""}">
            <div class="mc-cmp-title">${echarts.format.encodeHTML(row.label)}</div>
            <div class="mc-cmp-nums mono">
              <span>分账收入倍数 <b>${row.sim_revenue_multiple.toFixed(2)}x</b></span>
              <span>ROI <b>${row.sim_true_roi_pct.toFixed(1)}%</b></span>
              <span>中位净利 <b class="${row.p50_profit >= 0 ? "text-positive" : "text-accent"}">${row.p50_profit >= 0 ? "+" : ""}${row.p50_profit.toFixed(1)}万</b></span>
              <span>亏损率 <b class="${row.loss_prob_pct > 25 ? "text-accent" : ""}">${row.loss_prob_pct.toFixed(1)}%</b></span>
            </div>
          </div>`
          )
          .join("");
      }

      const xLabels = s.heat_axis.map((h) => `${h}W`);
      const beIdx = s.heat_axis.indexOf(m.breakeven_heat);
      const targetIdx = s.heat_axis.indexOf(data.inputs.target_heat);

      const markPoints = [];
      if (beIdx >= 0) {
        markPoints.push({
          name: "保本交点",
          coord: [xLabels[beIdx], m.sim_cost],
          value: `保本 ${m.breakeven_heat}W`,
          itemStyle: { color: p.warning },
        });
      }
      if (targetIdx >= 0) {
        markPoints.push({
          name: "目标热度",
          coord: [xLabels[targetIdx], m.sim_revenue],
          value: `目标 ${m.sim_revenue.toFixed(0)}万`,
          itemStyle: { color: m.sim_profit >= 0 ? p.positive : p.accent },
        });
      }

      chart.setOption(
        {
          tooltip: {
            trigger: "axis",
            confine: true,
            backgroundColor: p.tooltipBg,
            borderColor: p.tooltipBorder,
            textStyle: { color: p.textPrimary, fontSize: 12 },
          },
          legend: { top: 0, right: 8, textStyle: { color: p.textSecondary, fontSize: 11.5 } },
          grid: { left: 50, right: 20, top: 40, bottom: 34 },
          xAxis: {
            type: "category",
            data: xLabels,
            axisLine: { lineStyle: { color: p.splitLine } },
            axisLabel: { color: p.textSecondary, fontSize: 11 },
          },
          yAxis: {
            type: "value",
            name: "万元",
            nameTextStyle: { color: p.textSecondary, fontSize: 11 },
            splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } },
            axisLabel: { color: p.textSecondary, fontSize: 11 },
          },
          series: [
            {
              name: "预测累计分账",
              type: "line",
              smooth: true,
              symbol: "circle",
              symbolSize: 5,
              lineStyle: { width: 2.6, color: p.positive },
              itemStyle: { color: p.positive },
              areaStyle: { opacity: 0.12, color: p.positive },
              data: s.revenue_curve,
              markPoint: { data: markPoints, symbolSize: 44, label: { fontSize: 10, color: "#FFFDF9" } },
            },
            {
              name: "模拟投入成本线",
              type: "line",
              symbol: "none",
              lineStyle: { width: 2, type: "dashed", color: p.accent },
              itemStyle: { color: p.accent },
              data: s.cost_curve,
            },
          ],
        },
        true
      );
    }

    function renderMonteCarlo(data) {
      if (!data || !data.monte_carlo || !mcDom) return;
      const mc = data.monte_carlo;
      const p = tokens();

      const elLoss = document.getElementById("mcLossProb");
      const elP10 = document.getElementById("mcP10P50");
      const elP90 = document.getElementById("mcP90Hit");
      const elPay = document.getElementById("mcPayback");
      if (elLoss) {
        elLoss.textContent = `${mc.loss_prob_pct.toFixed(1)}%`;
        elLoss.className = `kpi-value mono ${mc.loss_prob_pct > 25 ? "is-accent" : "text-positive"}`;
      }
      if (elP10) {
        elP10.textContent = `${mc.p10_profit >= 0 ? "+" : ""}${mc.p10_profit.toFixed(1)} / ${mc.p50_profit >= 0 ? "+" : ""}${mc.p50_profit.toFixed(1)}万`;
      }
      if (elP90) {
        elP90.textContent = `+${mc.p90_profit.toFixed(1)}万 · ${mc.hit_2x_prob_pct.toFixed(0)}%`;
      }
      if (elPay) {
        elPay.textContent = mc.payback_days_p50 ? `约 ${mc.payback_days_p50} 天` : "回本承压";
      }

      if (activeTab !== "montecarlo") return;
      if (!mcChart) mcChart = echarts.init(mcDom, animOpts);
      mcChart.resize();

      const bins = mc.histogram.bins;
      const counts = mc.histogram.counts;
      const beBin = mc.histogram.breakeven_bin;

      mcChart.setOption(
        {
          tooltip: {
            trigger: "axis",
            axisPointer: { type: "shadow" },
            confine: true,
            backgroundColor: p.tooltipBg,
            borderColor: p.tooltipBorder,
            textStyle: { color: p.textPrimary, fontSize: 12 },
            formatter(items) {
              const it = items[0];
              const pct = ((it.value / mc.iterations) * 100).toFixed(1);
              return `分账收入倍数区间 <b>${it.name}</b><br/>命中次数：${it.value} / ${mc.iterations}（${pct}%）`;
            },
          },
          grid: { left: 48, right: 20, top: 30, bottom: 40 },
          xAxis: {
            type: "category",
            data: bins,
            axisLabel: { color: p.textSecondary, fontSize: 11, rotate: 18 },
            axisLine: { lineStyle: { color: p.splitLine } },
          },
          yAxis: {
            type: "value",
            name: "模拟次数",
            nameTextStyle: { color: p.textSecondary, fontSize: 11 },
            splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } },
            axisLabel: { color: p.textSecondary, fontSize: 11 },
          },
          series: [
            {
              name: "分账收入倍数分布频次",
              type: "bar",
              barMaxWidth: 38,
              data: counts.map((v, idx) => ({
                value: v,
                itemStyle: {
                  borderRadius: [4, 4, 0, 0],
                  color: idx < beBin ? p.accent : idx === beBin ? p.warning : p.positive,
                },
              })),
            },
          ],
        },
        true
      );
    }

    function renderFlowCharts(flowPayload) {
      if (!flowPayload || !flowPayload.flow || activeTab !== "flow") return;
      const flow = flowPayload.flow;
      const basis = document.getElementById("flowBasis");
      basis.textContent = { actual: "实支凭证", estimated_budget: "估算成本", empty: "暂无流水" }[flow.cost_basis_mode];
      basis.parentElement.dataset.basis = flow.cost_basis_mode;
      for (const key of ["received_revenue", "reconciling_revenue", "manual_revenue"]) {
        document.getElementById(key).textContent = flow[key].toFixed(2) + " 万";
      }
      document.getElementById("financialFlowNote").textContent = flow.has_cashflow
        ? flow.cost_basis_note + flow.revenue_note
        : flow.empty_message;
      document.getElementById("financialFlowCharts").hidden = !flow.has_cashflow;
      if (!flow.has_cashflow) return;
      const p = tokens();
      const kindColor = {
        cost: p.neutralBar,
        hub: p.textPrimary,
        revenue: p.positive,
        channel: "#3B6B5C",
        profit: p.positive,
        deficit: p.accent,
        wip: p.warning,
      };

      if (sankeyDom) {
        if (!sankeyChart) sankeyChart = echarts.init(sankeyDom, animOpts);
        sankeyChart.resize();
        sankeyChart.setOption(
          {
            tooltip: {
              trigger: "item",
              confine: true,
              backgroundColor: p.tooltipBg,
              borderColor: p.tooltipBorder,
              textStyle: { color: p.textPrimary, fontSize: 12 },
              formatter(params) {
                if (params.dataType === "edge") {
                  return `${echarts.format.encodeHTML(params.data.source)} → ${echarts.format.encodeHTML(params.data.target)}<br/>金额：<b>${Number(params.data.value).toFixed(2)} 万元</b>`;
                }
                return `<b>${echarts.format.encodeHTML(params.name)}</b><br/>流转合计：${Number(params.value || 0).toFixed(2)} 万元`;
              },
            },
            series: [
              {
                type: "sankey",
                animationDuration: 240,
                left: 8,
                right: sankeyChart.getWidth() < 460 ? 76 : 106,
                top: 20,
                bottom: 22,
                nodeWidth: 11,
                nodeGap: 18,
                emphasis: { focus: "adjacency" },
                lineStyle: { color: "gradient", curveness: 0.48, opacity: 0.4 },
                label: {
                  color: p.textPrimary, fontSize: 11, lineHeight: 14,
                  formatter({ name }) {
                    if (name.startsWith("核定预算")) return "核定预算\n（估算）";
                    if (sankeyChart.getWidth() >= 460) return name;
                    if (sankeyChart.getWidth() < 285 && name === "IAA广告分账") return "IAA\n广告\n分账";
                    const parts = {
                      "IAA广告分账": "IAA\n广告分账", "制片总核算池": "制片总\n核算池",
                      "待回收缺口": "待回收\n缺口", "到账状态未登记": "到账状态\n未登记",
                    };
                    return parts[name] || name;
                  },
                },
                data: flow.sankey.nodes.map((n) => ({
                  name: n.name,
                  itemStyle: { color: kindColor[n.kind] || p.neutralBar, borderWidth: 0 },
                })),
                links: flow.sankey.links,
              },
            ],
          },
          true
        );
      }

      if (waterfallDom) {
        if (!waterfallChart) waterfallChart = echarts.init(waterfallDom, animOpts);
        waterfallChart.resize();
        const wf = flow.waterfall;
        const barColors = {
          cost: p.accent,
          revenue: p.positive,
          profit: p.positive,
          deficit: p.accent,
        };
        waterfallChart.setOption(
          {
            tooltip: {
              trigger: "axis",
              axisPointer: { type: "shadow" },
              confine: true,
              backgroundColor: p.tooltipBg,
              borderColor: p.tooltipBorder,
              textStyle: { color: p.textPrimary, fontSize: 12 },
              formatter(items) {
                const real = items.find((i) => i.seriesName === "金额变动");
                if (!real) return "";
                const i = real.dataIndex;
                const raw = wf.values[i];
                return `<b>${echarts.format.encodeHTML(real.name)}</b><br/>金额：${raw >= 0 ? "+" : ""}${raw.toFixed(2)} 万元`
                  + `<br/>起止：${wf.starts[i].toFixed(2)} → ${wf.ends[i].toFixed(2)} 万元`;
              },
            },
            grid: { left: 45, right: 16, top: 32, bottom: 68 },
            xAxis: {
              type: "category",
              data: wf.labels,
              axisLabel: { color: p.textSecondary, fontSize: 11, interval: 0, margin: 26,
                lineHeight: 14, formatter(name) {
                  const labels = {
                    "制片总投入": "制片\n总投入", "估算成本": "估算\n成本", "手填分账": "手填\n分账",
                    "IAA广告分账": "IAA\n广告\n分账", "最终净利/亏空": "最终\n净损益",
                  };
                  return labels[name] || name.match(/.{1,2}/gu).join("\n");
                } },
              axisLine: { onZero: false, lineStyle: { color: p.splitLine } },
            },
            yAxis: {
              type: "value",
              name: "万元",
              nameTextStyle: { color: p.textSecondary, fontSize: 11 },
              splitLine: { lineStyle: { color: p.splitLine, type: "dashed" } },
              axisLabel: { color: p.textSecondary, fontSize: 11 },
            },
            series: [
              {
                name: "基准偏移",
                type: "bar",
                stack: "wf",
                silent: true,
                itemStyle: { borderColor: "transparent", color: "transparent" },
                data: wf.starts,
              },
              {
                name: "金额变动",
                type: "bar",
                stack: "wf",
                // 收入柱从上一步的累计值起画，包含负数区间和跨零区间。
                stackStrategy: "all",
                barMaxWidth: 38,
                label: {
                  show: true,
                  distance: 6,
                  padding: [2, 1],
                  backgroundColor: p.tooltipBg,
                  color: p.textPrimary,
                  fontSize: 11,
                  formatter(params) {
                    const v = wf.values[params.dataIndex];
                    return `${v >= 0 ? "+" : ""}${v.toFixed(1)}`;
                  },
                },
                labelLayout({ dataIndex, labelRect }) {
                  if (waterfallChart.getWidth() < 300 && dataIndex === wf.values.length - 1) {
                    return { dy: wf.values[dataIndex] >= 0 ? -14 : 14 };
                  }
                  const zero = waterfallChart.convertToPixel({ yAxisIndex: 0 }, 0);
                  if (wf.values[dataIndex] > 0 && wf.ends[dataIndex] < 0 && labelRect.y < zero + 3) {
                    return { dy: zero - labelRect.y - labelRect.height - 4 };
                  }
                  return {};
                },
                data: wf.values.map((v, idx) => ({
                  value: v,
                  label: { position: v < 0 ? "bottom" : "top" },
                  itemStyle: {
                    color: barColors[wf.kinds[idx]] || p.neutralBar,
                    borderRadius: [3, 3, 3, 3],
                  },
                })),
              },
            ],
          },
          true
        );
      }
    }

    async function ensureFlowLoaded() {
      if (lastFlowData) {
        renderFlowCharts(lastFlowData);
        return;
      }
      try {
        const resp = await fetch(`/api/analytics/drama/${dramaId}/financial-flow`);
        const json = await resp.json();
        if (!json.ok || !json.data) throw new Error();
        lastFlowData = json.data;
        renderFlowCharts(lastFlowData);
      } catch (_e) {
        document.getElementById("flowBasis").textContent = "读取失败，请重新打开资金页签。";
      }
    }

    async function fetchSandbox() {
      const delta = Number(slDelta.value);
      const heat = Number(slHeat.value);
      const ecpm = Number(slEcpm.value);
      outDelta.textContent = `${delta >= 0 ? "+" : ""}${delta}%`;
      outHeat.textContent = `${heat.toLocaleString()}W`;
      outEcpm.textContent = `${ecpm.toFixed(2)}×`;
      try {
        const resp = await fetch("/api/analytics/sandbox", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            drama_id: dramaId,
            budget_delta_pct: delta,
            target_heat: heat,
            ecpm_factor: ecpm,
            business_model: currentModel,
          }),
        });
        const json = await resp.json();
        if (json.ok && json.data) {
          lastData = json.data;
          renderSandboxChart(lastData);
          renderMonteCarlo(lastData);
        }
      } catch (_e) {}
    }

    function schedule() {
      clearTimeout(timer);
      timer = setTimeout(fetchSandbox, 90);
    }

    [slDelta, slHeat, slEcpm].forEach((el) => el.addEventListener("input", schedule));

    root.querySelectorAll("[data-biz-model]").forEach((btn) => {
      btn.addEventListener("click", () => {
        currentModel = btn.dataset.bizModel;
        root.querySelectorAll("[data-biz-model]").forEach((b) => b.classList.toggle("is-active", b === btn));
        fetchSandbox();
      });
    });

    root.querySelectorAll("[data-lab-tab]").forEach((tab) => {
      tab.addEventListener("click", () => {
        activeTab = tab.dataset.labTab;
        root.querySelectorAll("[data-lab-tab]").forEach((t) => {
          const on = t === tab;
          t.classList.toggle("is-active", on);
          t.setAttribute("aria-selected", on ? "true" : "false");
        });
        root.querySelectorAll("[data-lab-pane]").forEach((pane) => {
          pane.hidden = pane.dataset.labPane !== activeTab;
        });
        const modelBar = document.getElementById("sbModelBar");
        if (modelBar) modelBar.hidden = activeTab === "flow";
        if (activeTab === "sandbox") chart.resize();
        if (activeTab === "montecarlo" && lastData) renderMonteCarlo(lastData);
        if (activeTab === "flow") ensureFlowLoaded();
      });
    });

    const resetBtn = document.getElementById("sbResetBtn");
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        slDelta.value = "0";
        slHeat.value = root.dataset.defaultHeat || "5800";
        slEcpm.value = "1.00";
        currentModel = "iaa_free";
        root.querySelectorAll("[data-biz-model]").forEach((b) =>
          b.classList.toggle("is-active", b.dataset.bizModel === "iaa_free")
        );
        fetchSandbox();
      });
    }

    fetchSandbox();
    window.addEventListener("frameledger:themechange", () => {
      if (lastData) {
        renderSandboxChart(lastData);
        renderMonteCarlo(lastData);
      }
      if (lastFlowData) renderFlowCharts(lastFlowData);
    });
    window.addEventListener("resize", () => {
      chart.resize();
      if (mcChart) mcChart.resize();
      if (lastFlowData) renderFlowCharts(lastFlowData);
    });
  }

  function initReconcileDialogs() {
    const bDlg = document.getElementById("reconcileBudgetDialog");
    if (bDlg) {
      const form = bDlg.querySelector("form");
      document.querySelectorAll("[data-reconcile-budget]").forEach((btn) => {
        btn.addEventListener("click", () => {
          form.action = `/budget-entries/${btn.dataset.id}/reconcile`;
          form.elements.category.value = btn.dataset.category || "";
          form.elements.actual_amount.value = btn.dataset.actual || "";
          form.elements.spent_date.value = btn.dataset.date || "";
          form.elements.handler.value = btn.dataset.handler || "";
          form.elements.voucher_note.value = (btn.dataset.note || "").replace("[模型推演·待核销]", "").trim();
          bDlg.showModal();
        });
      });
      bDlg.querySelectorAll("[data-close-reconcile]").forEach((b) => b.addEventListener("click", () => bDlg.close()));
    }

    const rDlg = document.getElementById("reconcileRevenueDialog");
    if (rDlg) {
      const form = rDlg.querySelector("form");
      document.querySelectorAll("[data-reconcile-revenue]").forEach((btn) => {
        btn.addEventListener("click", () => {
          form.action = `/revenue-entries/${btn.dataset.id}/reconcile`;
          form.elements.settlement_month.value = btn.dataset.month || "";
          form.elements.channel_type.value = btn.dataset.channel || "";
          form.elements.amount.value = btn.dataset.amount || "";
          form.elements.status.value = "已到账";
          form.elements.settled_date.value = btn.dataset.date || "";
          form.elements.handler.value = btn.dataset.handler || "";
          form.elements.voucher_note.value = (btn.dataset.note || "").replace("[模型推演·待核销]", "").trim();
          rDlg.showModal();
        });
      });
      rDlg.querySelectorAll("[data-close-reconcile]").forEach((b) => b.addEventListener("click", () => rDlg.close()));
    }
  }

  function bindHistoryDialog() {
    const historyDialog = document.getElementById("historicalBackfill");
    if (historyDialog) {
      document.getElementById("openBackfill").addEventListener("click", () => historyDialog.showModal());
      historyDialog.querySelector("[data-close-history]").addEventListener("click", () => historyDialog.close());
    }
  }

  document.addEventListener("frameledger:rolechange", bindHistoryDialog);
  document.addEventListener("DOMContentLoaded", () => {
    bindHistoryDialog();
    if (location.hash === "#historicalBackfill") document.getElementById("historicalBackfill")?.showModal();
    initSandboxLab();
    initReconcileDialogs();
  });
})();
