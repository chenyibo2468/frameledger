/**
 * 表单前端校验、立项页 9:16 竖屏打板封面实时预览、事前成本越线预警、单剧详情成本迷你图与厂牌编辑弹窗。
 */
(function () {
  function tier(amount, special) {
    return special || amount >= 30000 ? "一类" : amount >= 10000 ? "二类" : "三类";
  }

  function initCostPreview() {
    const output = document.getElementById("costPreview");
    if (!output) return;
    const input = output.closest("form").elements.actual_amount;
    const actual = Math.round(Number(output.dataset.actual) * 100);
    const budget = Math.round(Number(output.dataset.budget) * 100);
    const special = output.dataset.special === "1";
    const current = tier(Math.max(actual, budget), special);

    function preview() {
      const valid = input.value && input.validity.valid;
      const total = actual + Math.round(input.valueAsNumber * 100);
      const next = tier(Math.max(total, budget), special);
      const amount = (total / 100).toFixed(2);
      let message = "";
      if (valid && next !== current) {
        const threshold = next === "一类" ? 300 : 100;
        message = `越线预警：入账后累计实支 ${amount} 万将跨越 ${threshold} 万门槛，自动提级至「${next}」并触发提审复审`;
      } else if (valid && total > budget) {
        message = `预计累计实支 ${amount} 万（超支 +${((total - budget) * 100 / budget).toFixed(1)}%）`;
      }
      output.classList.toggle("is-escalated", Boolean(valid && next !== current));
      output.textContent = message;
    }
    input.addEventListener("input", preview);
    preview();
  }

  function initDramaFormPreview() {
    const form = document.getElementById("dramaEditorForm");
    if (!form) return;
    const preview = document.getElementById("slatePreview");
    const svg = preview.querySelector("svg");
    const palettes = JSON.parse(preview.dataset.palettes);
    const fields = form.elements;
    const value = key => fields[key].value.trim();
    const integerLabel = key => /^\d+$/.test(value(key)) && Number(value(key)) <= Number(fields[key].max)
      ? String(Number(value(key))) : "—";
    const update = (key, text) => {
      if (svg) {
        const node = svg.querySelector('[data-cover="' + key + '"]');
        if (node) node.textContent = text;
      }
    };

    function syncPreview() {
      const budget = fields.budget_planned;
      const tierEl = document.getElementById("tierPreview");
      if (tierEl) {
        const predicted = tier(Math.round(budget.valueAsNumber * 100), value("is_special") === "1");
        tierEl.textContent = budget.validity.valid
          ? "预计立项监管层级：" + predicted + "（一般题材以 100 万、300 万为分界）"
          : "请填写有效预算以预判立项层级。";
      }
      const pal = palettes[value("cover_palette")] || palettes.cinnabar;
      if (svg) {
        for (const [token, color] of Object.entries({plate: pal.bg, stripe: pal.accent, caption: pal.sub, lattice: pal.grid})) {
          svg.style.setProperty("--" + token, color);
        }
      }
      const name = value("title") || "未命名红果微短剧";
      const chars = Array.from(name);
      const colon = chars.indexOf("：") + 1;
      const cut = colon && colon <= 8 ? colon : chars.length <= 8 ? 8 : Math.min(8, Math.ceil(chars.length / 2));
      const sub = chars.slice(cut);
      const code = Array.from(value("drama_code").toUpperCase() || "HG-2026-XX");
      const codeLimit = code.some(char => char.codePointAt(0) > 127) ? 10 : 14;
      if (svg) svg.setAttribute("aria-label", name + " 场记封面");
      update("title", chars.slice(0, cut).join(""));
      update("sub", sub.length > 9 ? sub.slice(0, 8).join("") + "…" : sub.join(""));
      update("code", code.length > codeLimit ? code.slice(0, codeLimit - 1).join("") + "…" : code.join(""));
      update("episodes", "9:16 / " + integerLabel("episodes") + " 集");
      update("meta", value("genre") + " · " + value("channel"));
      update("stage", value("stage"));
      const seconds = value("min_episode_seconds");
      update("rules", integerLabel("min_episode_seconds") + "s / " + (value("has_ai_content") === "1" ? "AI" : "无 AI"));
      document.getElementById("durationHint").hidden = !seconds || Number(seconds) >= 60;
    }
    const box = document.getElementById("clientFormError");
    form.addEventListener("input", e => {
      e.target.classList.remove("is-invalid");
      box.style.display = "none";
      syncPreview();
    });
    form.addEventListener("change", syncPreview);
    syncPreview();
    form.addEventListener("submit", e => {
      const integer = (key, min, max) => {
        const n = Number(value(key));
        return /^\d+$/.test(value(key)) && n >= min && n <= max;
      };
      const size = Array.from(value("drama_code").toUpperCase()).length;
      const invalid = [
        ["drama_code", size >= 3 && size <= 32, "剧目编号须为 3 至 32 位。"],
        ["title", !!value("title"), "请填写短剧名称。"],
        ["episodes", integer("episodes", 10, 200), "总集数须为 10 至 200 之间的整数。"],
        ["min_episode_seconds", integer("min_episode_seconds", 15, 600), "单集最短时长须为 15 至 600 秒之间的整数。"],
        ["budget_planned", Number(value("budget_planned")) > 0, "核定预算必须大于 0 万元。"],
        ["start_date", !!value("start_date"), "请填写开机日期。"],
        ["release_date", !value("release_date") || value("release_date") >= value("start_date"), "上线日期不能早于开机日期。"]
      ].find(([, valid]) => !valid);
      if (!invalid) return;
      e.preventDefault();
      const field = fields[invalid[0]];
      field.classList.add("is-invalid");
      field.focus();
      field.closest(".form-field").append(box);
      box.textContent = invalid[2];
      box.style.display = "block";
    });
  }

  function initDetailMiniChart() {
    const dom = document.getElementById("dramaCostMiniChart");
    const dataNode = document.getElementById("dramaCostData");
    if (!dom || !dataNode || typeof echarts === "undefined") return;

    const breakdown = JSON.parse(dataNode.textContent || "{}");
    const inst = echarts.init(dom, {
      animation: !matchMedia("(prefers-reduced-motion: reduce)").matches,
      animationDuration: 320,
    });

    function renderMini() {
      const tokens = getComputedStyle(document.documentElement);
      const read = name => tokens.getPropertyValue("--" + name).trim();
      const textSub = read("text-secondary");
      const lineCol = read("border-hairline");
      const accent = read("accent");
      const muted = read("chart-bar");

      inst.setOption({
        tooltip: { trigger: "axis", confine: true, backgroundColor: read("bg-elevated"),
          borderColor: read("border-strong"), textStyle: { color: read("text-primary") }, axisPointer: { type: "shadow" } },
        legend: { top: 0, right: 0, textStyle: { color: textSub, fontSize: 11.5 } },
        grid: { left: 42, right: 12, top: 32, bottom: 48 },
        xAxis: {
          type: "category",
          data: (breakdown.categories || []).map((c) => c.slice(0, 4)),
          axisLabel: { color: textSub, fontSize: 11, hideOverlap: true, rotate: 24 },
          axisLine: { lineStyle: { color: lineCol } },
        },
        yAxis: {
          type: "value",
          splitLine: { lineStyle: { color: lineCol, type: "dashed" } },
          axisLabel: { color: textSub, fontSize: 11 },
        },
        series: [
          { name: "科目预算", type: "bar", barMaxWidth: 14, itemStyle: { color: muted, borderRadius: [3, 3, 0, 0] }, data: breakdown.planned || [] },
          { name: "实际支出", type: "bar", barMaxWidth: 14, itemStyle: { color: accent, borderRadius: [3, 3, 0, 0] }, data: breakdown.actual || [] },
        ],
      });
    }

    renderMini();
    window.addEventListener("frameledger:themechange", renderMini);
    window.addEventListener("resize", () => inst.resize());
  }

  function initStudioModal() {
    const dialog = document.getElementById("studioEditModal");
    if (!dialog) return;
    const form = dialog.querySelector("form");
    dialog.addEventListener("close", () => dialog.querySelector("[role=alert]")?.remove());
    function show(id, values) {
      form.action = "/studios/" + id + "/edit";
      for (const key of ["name", "producer", "lead_director", "city", "tier", "contact", "notes"]) {
        form.elements[key].value = values[key] || "";
      }
      dialog.showModal();
      form.elements.namedItem("name").focus();
    }
    document.querySelectorAll("[data-edit-studio]").forEach(btn => {
      btn.addEventListener("click", () => show(btn.dataset.id, btn.dataset));
    });
    dialog.querySelectorAll("[data-close-modal]").forEach(btn => btn.addEventListener("click", () => dialog.close()));
    if (dialog.dataset.restore) show(dialog.dataset.id, JSON.parse(dialog.dataset.restore));
  }

  document.addEventListener("DOMContentLoaded", () => {
    initDramaFormPreview();
    initCostPreview();
    initDetailMiniChart();
    initStudioModal();
  });
})();
