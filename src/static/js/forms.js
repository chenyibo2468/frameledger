/**
 * 表单前端校验、立项页 9:16 竖屏打板封面实时预览、单剧详情成本迷你图与厂牌编辑弹窗。
 */
(function () {
  const PALETTE_MAP = {
    cinnabar: { bg: "#241312", accent: "#C83226", sub: "#E6B8A2" },
    ink: { bg: "#14171D", accent: "#4F6D8C", sub: "#CBD5E1" },
    amber: { bg: "#231B12", accent: "#C47A2C", sub: "#EDD8B8" },
    jade: { bg: "#121E1B", accent: "#2E7D67", sub: "#B9DFD3" },
    ochre: { bg: "#221914", accent: "#A65E38", sub: "#E6CDBB" },
    slate: { bg: "#191A1F", accent: "#767268", sub: "#D6D2C9" },
  };

  function initDramaFormPreview() {
    const form = document.getElementById("dramaEditorForm");
    if (!form) return;

    const previewBg = document.getElementById("pvBg");
    const previewBar = document.getElementById("pvAccentBar");
    const previewRing = document.getElementById("pvAccentRing");
    const previewRule = document.getElementById("pvVerticalRule");
    const previewCode = document.getElementById("pvCode");
    const previewTitle1 = document.getElementById("pvTitle1");
    const previewTitle2 = document.getElementById("pvTitle2");
    const previewMeta = document.getElementById("pvMeta");
    const previewStage = document.getElementById("pvStage");

    function splitTitle(raw) {
      if (raw.includes("：")) {
        const idx = raw.indexOf("：");
        return [raw.slice(0, Math.min(idx + 1, 9)), raw.slice(idx + 1, idx + 10)];
      }
      if (raw.length > 8) {
        const half = Math.ceil(raw.length / 2);
        return [raw.slice(0, half), raw.slice(half, half + 9)];
      }
      return [raw, ""];
    }

    function syncPreview() {
      const code = form.querySelector("[name='drama_code']")?.value.trim() || "HG-2026-XX";
      const title = form.querySelector("[name='title']")?.value.trim() || "未命名红果微短剧";
      const genre = form.querySelector("[name='genre']")?.value || "甜宠";
      const channel = form.querySelector("[name='channel']")?.value || "女频";
      const episodes = form.querySelector("[name='episodes']")?.value || "80";
      const stage = form.querySelector("[name='stage']")?.value || "筹备立项";
      const paletteKey = form.querySelector("[name='cover_palette']")?.value || "cinnabar";
      const pal = PALETTE_MAP[paletteKey] || PALETTE_MAP.cinnabar;
      const [line1, line2] = splitTitle(title);

      if (previewBg) previewBg.setAttribute("fill", pal.bg);
      if (previewBar) previewBar.setAttribute("fill", pal.accent);
      if (previewRing) previewRing.setAttribute("stroke", pal.accent);
      if (previewRule) previewRule.setAttribute("fill", pal.accent);
      if (previewCode) previewCode.textContent = code.toUpperCase();
      if (previewTitle1) previewTitle1.textContent = line1;
      if (previewTitle2) {
        previewTitle2.textContent = line2;
        previewTitle2.setAttribute("fill", pal.sub);
      }
      if (previewMeta) previewMeta.textContent = `${genre} · ${channel} · ${episodes} 集`;
      if (previewStage) previewStage.textContent = stage;
    }

    form.addEventListener("input", syncPreview);
    form.addEventListener("change", syncPreview);
    syncPreview();

    /* 轻量客户端即时提示（后端同样强制完整校验） */
    form.addEventListener("submit", (e) => {
      const budgetInput = form.querySelector("[name='budget_planned']");
      const epInput = form.querySelector("[name='episodes']");
      const errBox = document.getElementById("clientFormError");
      let msg = "";

      if (epInput) {
        const ep = Number(epInput.value);
        if (!Number.isInteger(ep) || ep < 10 || ep > 200) {
          msg = "总集数须为 10 至 200 之间的整数。";
        }
      }
      if (!msg && budgetInput) {
        const b = Number(budgetInput.value);
        if (Number.isNaN(b) || b <= 0) {
          msg = "核定预算必须大于 0 万元。";
        }
      }
      if (msg) {
        e.preventDefault();
        if (errBox) {
          errBox.textContent = msg;
          errBox.style.display = "block";
        }
      }
    });
  }

  function initDetailMiniChart() {
    const dom = document.getElementById("dramaCostMiniChart");
    const dataNode = document.getElementById("dramaCostData");
    if (!dom || !dataNode || typeof echarts === "undefined") return;

    const breakdown = JSON.parse(dataNode.textContent || "{}");
    const inst = echarts.init(dom);

    function renderMini() {
      const isDark =
        (document.documentElement.getAttribute("data-theme") || "light") === "dark";
      const textSub = isDark ? "#A59F95" : "#5C574F";
      const lineCol = isDark ? "rgba(244,241,234,0.10)" : "#E2DCD1";
      const accent = isDark ? "#E04A3F" : "#C83226";
      const muted = isDark ? "#474A52" : "#C5BEB1";

      inst.setOption({
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
        legend: { top: 0, right: 0, textStyle: { color: textSub, fontSize: 11.5 } },
        grid: { left: 42, right: 12, top: 32, bottom: 30 },
        xAxis: {
          type: "category",
          data: (breakdown.categories || []).map((c) => c.slice(0, 4)),
          axisLabel: { color: textSub, fontSize: 11 },
          axisLine: { lineStyle: { color: lineCol } },
        },
        yAxis: {
          type: "value",
          splitLine: { lineStyle: { color: lineCol, type: "dashed" } },
          axisLabel: { color: textSub, fontSize: 11 },
        },
        series: [
          {
            name: "科目预算",
            type: "bar",
            barMaxWidth: 14,
            itemStyle: { color: muted, borderRadius: [3, 3, 0, 0] },
            data: breakdown.planned || [],
          },
          {
            name: "实际支出",
            type: "bar",
            barMaxWidth: 14,
            itemStyle: { color: accent, borderRadius: [3, 3, 0, 0] },
            data: breakdown.actual || [],
          },
        ],
      });
    }

    renderMini();
    window.addEventListener("frameledger:themechange", renderMini);
    window.addEventListener("resize", () => inst.resize());
  }

  function initStudioModal() {
    const backdrop = document.getElementById("studioEditModal");
    const form = document.getElementById("studioEditForm");
    if (!backdrop || !form) return;

    document.querySelectorAll("[data-edit-studio]").forEach((btn) => {
      btn.addEventListener("click", () => {
        form.action = `/studios/${btn.dataset.id}/edit`;
        form.querySelector("[name='name']").value = btn.dataset.name || "";
        form.querySelector("[name='producer']").value = btn.dataset.producer || "";
        form.querySelector("[name='lead_director']").value = btn.dataset.director || "";
        form.querySelector("[name='city']").value = btn.dataset.city || "";
        form.querySelector("[name='tier']").value = btn.dataset.tier || "A";
        form.querySelector("[name='contact']").value = btn.dataset.contact || "";
        form.querySelector("[name='notes']").value = btn.dataset.notes || "";
        backdrop.classList.add("is-open");
      });
    });

    backdrop.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => backdrop.classList.remove("is-open"));
    });

    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) backdrop.classList.remove("is-open");
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initDramaFormPreview();
    initDetailMiniChart();
    initStudioModal();
  });
})();
