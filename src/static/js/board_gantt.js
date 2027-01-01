/**
 * 制片流水线六阶段看板（HTML5 拖拽 + 12 月 1 日合规门禁拦截）
 * 与多剧片场排期甘特时间线（StudioBinder Stripboard + 资源撞档标红）。
 */
(function () {
  function initKanban() {
    const board = document.getElementById("productionKanban");
    if (!board) return;
    const statusMsg = document.getElementById("kanbanStatusMsg");
    let draggingCard = null;

    function updateCounts() {
      board.querySelectorAll(".kanban-col").forEach((col) => {
        const cards = col.querySelectorAll(".kanban-card");
        const badge = col.querySelector(".kanban-count");
        if (badge) badge.textContent = String(cards.length);
        const body = col.querySelector(".kanban-col-body");
        let empty = body.querySelector(".kanban-empty");
        if (cards.length === 0 && !empty) {
          empty = document.createElement("div");
          empty.className = "kanban-empty";
          empty.textContent = "拖拽剧目卡至此阶段";
          body.appendChild(empty);
        } else if (cards.length > 0 && empty) {
          empty.remove();
        }
      });
    }

    function showToast(text, isError, card) {
      if (statusMsg) {
        statusMsg.textContent = text;
        if (card) {
          const url = card.querySelector(".kanban-card-title").href;
          const link = document.createElement("a");
          link.href = url + "#compliance";
          link.textContent = "查看详情并补证";
          statusMsg.append(link);
          if (statusMsg.dataset.producer === "1") {
            const backfill = document.createElement("a");
            backfill.href = url + "#historicalBackfill";
            backfill.textContent = "历史补录";
            statusMsg.append(backfill);
          }
        }
        statusMsg.className = `mono ${isError ? "text-accent" : "text-positive"}`;
      }
      if (window.FrameLedgerToast) window.FrameLedgerToast(text, isError ? "error" : "success");
    }

    board.querySelectorAll(".kanban-card").forEach((card) => {
      card.addEventListener("dragstart", (e) => {
        draggingCard = card;
        card.classList.add("is-dragging");
        e.dataTransfer.effectAllowed = "move";
        e.dataTransfer.setData("text/plain", card.dataset.dramaId || "");
      });
      card.addEventListener("dragend", () => {
        card.classList.remove("is-dragging");
        board.querySelectorAll(".kanban-col").forEach((c) => c.classList.remove("is-drop-over"));
      });
    });

    board.querySelectorAll(".kanban-col").forEach((col) => {
      const targetStage = col.dataset.kanbanStage;
      col.addEventListener("dragover", (e) => {
        e.preventDefault();
        col.classList.add("is-drop-over");
      });
      col.addEventListener("dragleave", () => col.classList.remove("is-drop-over"));
      col.addEventListener("drop", async (e) => {
        e.preventDefault();
        col.classList.remove("is-drop-over");
        if (!draggingCard) return;
        const card = draggingCard;
        const prevStage = card.dataset.stage;
        if (prevStage === targetStage) return;

        const prevBody = card.parentElement;
        const nextBody = col.querySelector(".kanban-col-body");
        nextBody.appendChild(card);
        updateCounts();

        try {
          const resp = await fetch(`/api/dramas/${card.dataset.dramaId}/stage`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ stage: targetStage }),
          });
          const json = await resp.json();
          if (!resp.ok || !json.ok) {
            // 合规门禁拦截或权限不足：自动弹回原列并明确提示原因
            prevBody.appendChild(card);
            updateCounts();
            card.classList.add("is-rejected");
            setTimeout(() => card.classList.remove("is-rejected"), 700);
            showToast(json.error || "阶段流转未通过校验，已自动回退。", true, json.field === "stage" ? card : null);
            return;
          }
          card.dataset.stage = targetStage;
          card.querySelector(".history-flag")?.remove();
          showToast(`《${card.dataset.dramaTitle}》已流转至「${targetStage}」`, false);
        } catch (_err) {
          prevBody.appendChild(card);
          updateCounts();
          showToast("网络异常，阶段变更已回滚。", true);
        }
      });
    });
  }

  function initScheduleGantt() {
    const chartDom = document.getElementById("scheduleGanttChart");
    const rawNode = document.getElementById("scheduleGanttData");
    if (!chartDom || !rawNode || typeof echarts === "undefined") return;

    let data;
    try {
      data = JSON.parse(rawNode.textContent || "{}");
    } catch (_e) {
      return;
    }

    const ganttPanel = document.getElementById("scheduleGanttPanel");
    const tableWrap = document.getElementById("scheduleTableWrap");

    // 视图切换（甘特时间线 / 通告台账表）
    document.querySelectorAll("[data-sch-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.dataset.schView;
        document.querySelectorAll("[data-sch-view]").forEach((b) => b.classList.toggle("is-active", b === btn));
        if (ganttPanel) ganttPanel.hidden = mode !== "gantt";
        if (tableWrap) tableWrap.hidden = mode === "gantt";
        if (mode === "gantt" && chart) setTimeout(() => chart.resize(), 40);
      });
    });

    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const chart = echarts.init(chartDom, { animation: !reduced, animationDuration: 280 });

    function readTokens() {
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
        neutralBar: get("chart-bar") || "#57606F",
      };
    }

    function render() {
      const p = readTokens();
      const tracks = data.tracks || [];
      const bars = data.bars || [];
      if (!tracks.length || !bars.length) {
        chart.setOption({
          title: { text: "当前筛选条件下暂无片场排期条", left: "center", top: "middle", textStyle: { color: p.textSecondary, fontSize: 14 } }
        }, true);
        return;
      }

      const h = Math.max(300, Math.min(640, 90 + tracks.length * 32));
      chartDom.style.height = h + "px";
      chart.resize();

      const statusColor = (bar) => {
        if (bar.has_conflict || bar.status === "延期") return p.accent;
        if (bar.status === "已杀青") return p.positive;
        if (bar.status === "拍摄中") return p.warning;
        return p.neutralBar;
      };

      const seriesData = bars.map((b) => ({
        name: b.drama_title,
        value: [
          b.row_index,
          new Date(b.start_date + "T00:00:00").getTime(),
          new Date(b.end_date + "T00:00:00").getTime(),
          b.shoot_day,
        ],
        meta: b,
        itemStyle: { color: statusColor(b) },
      }));

      chart.setOption({
        tooltip: {
          confine: true,
          backgroundColor: p.tooltipBg,
          borderColor: p.tooltipBorder,
          textStyle: { color: p.textPrimary, fontSize: 12 },
          formatter(params) {
            const m = params.data.meta;
            return [
              `<b>${echarts.format.encodeHTML(m.drama_title)} · DAY ${String(m.shoot_day).padStart(2, "0")}</b>`,
              `日期：${m.start_date} · ${echarts.format.encodeHTML(m.scene_range)}`,
              `取景地：${echarts.format.encodeHTML(m.location)}`,
              `现场统筹：${echarts.format.encodeHTML(m.lead_crew)}`,
              `状态：<b>${echarts.format.encodeHTML(m.status)}</b>${m.has_conflict ? ' <span style="color:' + p.accent + '">【资源撞档】</span>' : ""}`,
              `<span style="opacity:.7">点击条块直接打印当日 A4 通告单</span>`,
            ].join("<br/>");
          },
        },
        grid: { left: 128, right: 24, top: 24, bottom: 48 },
        dataZoom: [
          { type: "inside", xAxisIndex: 0, filterMode: "weakFilter" },
          { type: "slider", xAxisIndex: 0, height: 18, bottom: 8, borderColor: p.splitLine },
        ],
        xAxis: {
          type: "time",
          min: data.date_range ? new Date(data.date_range.min + "T00:00:00").getTime() - 4 * 86400000 : undefined,
          max: data.date_range ? new Date(data.date_range.max + "T00:00:00").getTime() + 6 * 86400000 : undefined,
          axisLine: { lineStyle: { color: p.splitLine } },
          axisLabel: { color: p.textSecondary, fontSize: 11 },
          splitLine: { show: true, lineStyle: { color: p.splitLine, type: "dashed" } },
        },
        yAxis: {
          type: "category",
          inverse: true,
          data: tracks.map((t) => t.short_label),
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: { color: p.textPrimary, fontSize: 11.5 },
        },
        series: [
          {
            type: "custom",
            renderItem(_params, api) {
              const rowIdx = api.value(0);
              const start = api.coord([api.value(1), rowIdx]);
              const end = api.coord([api.value(2), rowIdx]);
              const barH = Math.min(18, api.size([0, 1])[1] * 0.56);
              const width = Math.max(10, end[0] - start[0] - 2);
              const rectShape = echarts.graphic.clipRectByRect(
                { x: start[0], y: start[1] - barH / 2, width, height: barH },
                {
                  x: _params.coordSys.x,
                  y: _params.coordSys.y,
                  width: _params.coordSys.width,
                  height: _params.coordSys.height,
                }
              );
              return (
                rectShape && {
                  type: "rect",
                  shape: { ...rectShape, r: 4 },
                  style: api.style(),
                }
              );
            },
            encode: { x: [1, 2], y: 0 },
            data: seriesData,
          },
        ],
      }, true);

      chart.off("click");
      chart.on("click", (params) => {
        const sid = params.data && params.data.meta && params.data.meta.schedule_id;
        if (sid) location.assign(`/schedules/${sid}/call-sheet`);
      });
    }

    render();
    window.addEventListener("frameledger:themechange", render);
    window.addEventListener("resize", () => chart.resize());
  }

  document.addEventListener("DOMContentLoaded", () => {
    initKanban();
    initScheduleGantt();
  });
})();
