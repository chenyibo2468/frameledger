/**
 * 双模 AI 制片参谋抽屉（离线默认零外网依赖 + 可选 LLM 增强）
 * + 多角色 RBAC 一键切换弹窗 + 受保护演示数据沙盒复位。
 */
(function () {
  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  function showMetrics(message, { metrics: m, intent }) {
    if (!m || !("revenue_multiple" in m || "monetized_count" in m)) return;
    const panel = document.getElementById("advisorMetrics").content.firstElementChild.cloneNode(true);
    const single = "revenue_multiple" in m;
    panel.querySelector("strong").textContent = single ? "单剧 · " + m.scope
      : (m.scope || "全库") + " · 匹配 " + m.matched_count + " 部，已变现 " + m.monetized_count + " 部";
    const [multiple, roi] = panel.querySelectorAll("b");
    const pct = single ? m.true_roi_pct : m.avg_true_roi_pct;
    multiple.textContent = pct == null ? "—" : (single ? m.revenue_multiple : m.avg_revenue_multiple).toFixed(2) + "x";
    roi.textContent = pct == null ? "—" : pct.toFixed(1) + "%";
    let note = single ? "按该剧成本基数计算。" : "上方为已变现样本算术平均。";
    if (intent === "roi_sweetspot" && m.monetized_count) {
      const count = m.top_half_count ? "，共 " + m.top_half_count + " 部" : "";
      note += "预算区间按各题材分账收入倍数前 50% 组计算（奇数向上取整" + count + "）。";
    }
    panel.querySelector("small").textContent = note;
    message.querySelector(".advisor-bot-head").after(panel);
  }

  function initAdvisor() {
    const openBtn = document.getElementById("advisorOpenBtn");
    const drawer = document.getElementById("advisorDrawer");
    if (!openBtn || !drawer) return;

    const form = document.getElementById("advisorForm");
    const input = document.getElementById("advisorInput");
    const feed = document.getElementById("advisorFeed");
    const engineTag = document.getElementById("advisorEngineTag");

    const openDrawer = () => {
      drawer.hidden = false;
      setTimeout(() => input && input.focus(), 60);
    };
    const closeDrawer = () => {
      drawer.hidden = true;
    };

    openBtn.addEventListener("click", openDrawer);
    drawer.querySelectorAll("[data-close-advisor]").forEach((b) => b.addEventListener("click", closeDrawer));
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !drawer.hidden) closeDrawer();
    });

    async function ask(question) {
      const q = (question || "").trim();
      if (!q) return;
      const userMsg = document.createElement("div");
      userMsg.className = "advisor-msg is-user";
      userMsg.textContent = q;
      feed.appendChild(userMsg);

      const pending = document.createElement("div");
      pending.className = "advisor-msg is-bot";
      pending.innerHTML = `<span class="panel-meta">正在直查 SQLite 实时台账与统计模型…</span>`;
      feed.appendChild(pending);
      feed.scrollTop = feed.scrollHeight;

      try {
        const resp = await fetch("/api/advisor/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: q }),
        });
        const json = await resp.json();
        if (!resp.ok || !json.ok) throw new Error(json.error || "诊断失败");
        const d = json.data;
        if (engineTag) engineTag.textContent = d.engine_label;

        const bulletsHtml = (d.bullets || [])
          .map((b) => `<li>${esc(b)}</li>`)
          .join("");
        const cardsHtml = (d.cards || [])
          .map(
            (c) =>
              `<a class="advisor-link-card" href="${esc(c.url)}"><strong>${esc(c.title)}</strong><span class="mono">${esc(c.meta)}</span></a>`
          )
          .join("");
        const followHtml = (d.follow_ups || [])
          .slice(0, 3)
          .map((f) => `<button type="button" class="discover-chip" data-advisor-q="${esc(f)}">${esc(f)}</button>`)
          .join("");

        pending.innerHTML = `
          <div class="advisor-bot-head">${esc(d.headline)}</div>
          ${d.engine === "llm_enhanced" ? `<div class="advisor-llm-body">${esc(d.answer).replace(/\n/g, "<br>")}</div>` : `<ul class="advisor-bullets">${bulletsHtml}</ul>`}
          ${cardsHtml ? `<div class="advisor-cards">${cardsHtml}</div>` : ""}
          ${followHtml ? `<div class="advisor-follow">${followHtml}</div>` : ""}
        `;
        showMetrics(pending, d);
        pending.querySelectorAll("[data-advisor-q]").forEach((chip) =>
          chip.addEventListener("click", () => ask(chip.dataset.advisorQ))
        );
      } catch (err) {
        pending.innerHTML = `<span class="text-accent">${esc(err.message || "参谋请求失败")}</span>`;
      }
      feed.scrollTop += pending.getBoundingClientRect().top - feed.getBoundingClientRect().top - 12;
    }

    const submitBtn = document.getElementById("advisorSubmitBtn");
    const submitQuestion = () => {
      const q = input.value.trim();
      if (!q) return;
      input.value = "";
      ask(q);
    };
    if (submitBtn) submitBtn.addEventListener("click", submitQuestion);
    if (input) {
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          submitQuestion();
        }
      });
    }

    drawer.querySelectorAll("[data-advisor-q]").forEach((btn) =>
      btn.addEventListener("click", () => ask(btn.dataset.advisorQ))
    );
  }

  function initRoleAndReset() {
    const roleBtn = document.getElementById("roleSwitchBtn");
    const roleDlg = document.getElementById("roleSwitchDialog");
    if (!roleBtn || !roleDlg) return;

    roleBtn.addEventListener("click", () => roleDlg.showModal());
    roleDlg.querySelectorAll("[data-close-role]").forEach((b) => b.addEventListener("click", () => roleDlg.close()));
    roleDlg.addEventListener("click", (e) => {
      if (e.target === roleDlg) roleDlg.close();
    });

    roleDlg.querySelectorAll("[data-select-role]").forEach((card) => {
      card.addEventListener("click", async () => {
        const key = card.dataset.selectRole;
        try {
          const resp = await fetch("/api/auth/role", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ role: key }),
          });
          const json = await resp.json();
          if (!resp.ok || !json.ok) throw new Error(json.error || "切换失败");
          const cur = json.data.current;
          const labelEl = document.getElementById("currentRoleLabel");
          if (labelEl) labelEl.textContent = cur.label;
          roleDlg.querySelectorAll("[data-select-role]").forEach((c) =>
            c.classList.toggle("is-active", c.dataset.selectRole === cur.key)
          );
          roleDlg.close();
          const status = document.getElementById("kanbanStatusMsg");
          if (status) {
            status.dataset.producer = cur.key === "producer" ? "1" : "0";
            status.replaceChildren();
          }
          // 只替换角色专属区域，保留未提交的档案字段、文件和沙盘参数。
          const sections = document.querySelectorAll("[data-role-section]");
          if (sections.length) {
            sections.forEach(section => { section.inert = true; });
            const response = await fetch(location.href);
            if (!response.ok) throw new Error("身份已切换，请刷新后再补录。");
            const page = new DOMParser().parseFromString(await response.text(), "text/html");
            sections.forEach(section => {
              const selector = '[data-role-section="' + section.dataset.roleSection + '"]';
              section.replaceWith(page.querySelector(selector));
            });
            document.dispatchEvent(new Event("frameledger:rolechange"));
          }
          if (window.FrameLedgerToast) {
            window.FrameLedgerToast(`已切换工作身份为「${cur.label}」：${cur.scope}`, "success");
          }
        } catch (err) {
          if (window.FrameLedgerToast) window.FrameLedgerToast(err.message || "角色切换失败", "error");
        }
      });
    });

    const resetBtn = document.getElementById("sandboxResetDataBtn");
    if (resetBtn) {
      resetBtn.addEventListener("click", async () => {
        if (!confirm("确认清空当前演示变更？将重建 418 条种子数据并写入 1 条复位审计，共 419 条。")) {
          return;
        }
        resetBtn.disabled = true;
        resetBtn.textContent = "正在复位基线…";
        try {
          const resp = await fetch("/api/demo/reset", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ confirm: "RESET" }),
          });
          const json = await resp.json();
          if (!resp.ok || !json.ok) {
            if (window.FrameLedgerToast) window.FrameLedgerToast(json.error || "沙盒复位被拒绝", "error");
            return;
          }
          roleDlg.close();
          if (window.FrameLedgerToast) window.FrameLedgerToast(json.data.message, "success");
          setTimeout(() => location.reload(), 650);
        } catch (_e) {
          if (window.FrameLedgerToast) window.FrameLedgerToast("沙盒复位请求失败", "error");
        } finally {
          resetBtn.disabled = false;
          resetBtn.textContent = "清空变更并复位";
        }
      });
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    initAdvisor();
    initRoleAndReset();
  });
})();
