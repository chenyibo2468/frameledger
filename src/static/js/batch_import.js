/**
 * 财务 CSV 批量预检（Dry-Run）与原子导入前端交互。
 */
(function () {
  const kindGroup = document.getElementById("batchKindGroup");
  if (!kindGroup) return;

  const tplLink = document.getElementById("batchTemplateLink");
  const headerHint = document.getElementById("batchHeaderHint");
  const fileInput = document.getElementById("batchFileInput");
  const csvText = document.getElementById("batchCsvText");
  const previewBtn = document.getElementById("batchPreviewBtn");
  const commitBtn = document.getElementById("batchCommitBtn");
  const statusBox = document.getElementById("batchStatusNotice");
  const previewPanel = document.getElementById("batchPreviewPanel");
  const previewSummary = document.getElementById("batchPreviewSummary");
  const escalationBox = document.getElementById("batchEscalationBox");
  const previewRows = document.getElementById("batchPreviewRows");

  let activeKind = "budget";

  const HEADERS = {
    budget: "必需表头：drama_code, category, planned_amount, actual_amount, spent_date, handler, voucher_note",
    revenue: "必需表头：drama_code, settlement_month, channel_type, amount, status, settled_date, handler, voucher_note",
  };

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showNotice(type, html) {
    statusBox.className = `flash-item flash-${type}`;
    statusBox.innerHTML = html;
    statusBox.style.display = "flex";
  }

  function buildFormData() {
    const fd = new FormData();
    fd.append("kind", activeKind);
    if (fileInput.files && fileInput.files[0]) {
      fd.append("file", fileInput.files[0]);
    } else {
      fd.append("csv_text", csvText.value);
    }
    return fd;
  }

  kindGroup.querySelectorAll(".spec-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeKind = btn.dataset.kind;
      kindGroup.querySelectorAll(".spec-btn").forEach((b) => b.classList.toggle("is-active", b === btn));
      tplLink.href = `/api/batch-import/template/${activeKind}.csv`;
      headerHint.textContent = HEADERS[activeKind];
      commitBtn.disabled = true;
      previewPanel.hidden = true;
      statusBox.style.display = "none";
    });
  });

  document.getElementById("fillDemoCsvBtn").addEventListener("click", async () => {
    try {
      const resp = await fetch(`/api/batch-import/template/${activeKind}.csv`);
      const text = await resp.text();
      fileInput.value = "";
      csvText.value = text.replace(/^\uFEFF/, "").trim();
      commitBtn.disabled = true;
      statusBox.style.display = "none";
    } catch (_e) {}
  });

  [fileInput, csvText].forEach((el) => {
    el.addEventListener("input", () => {
      commitBtn.disabled = true;
    });
    el.addEventListener("change", () => {
      commitBtn.disabled = true;
    });
  });

  previewBtn.addEventListener("click", async () => {
    previewBtn.disabled = true;
    previewBtn.textContent = "正在逐行体检…";
    statusBox.style.display = "none";
    try {
      const resp = await fetch("/api/batch-import/preview", { method: "POST", body: buildFormData() });
      const json = await resp.json();
      if (!resp.ok || !json.ok) {
        commitBtn.disabled = true;
        previewPanel.hidden = true;
        showNotice("error", `<span>${esc(json.error || "预检失败，请检查 CSV 格式")}</span>`);
        return;
      }
      const d = json.data;
      previewSummary.textContent = `共 ${d.total_rows} 行 · 通过 ${d.valid_count} 行 · 报错 ${d.error_count} 行 · 拟入账总额 ${Number(d.total_amount).toFixed(2)} 万元`;

      if (d.escalation_warnings && d.escalation_warnings.length) {
        escalationBox.innerHTML = `
          <div>
            <strong>事前越线提级预警（${d.escalation_warnings.length} 部）</strong>
            <div class="kpi-sub">${d.escalation_warnings.map((w) => esc(w.message)).join("；")}</div>
          </div>
        `;
        escalationBox.hidden = false;
      } else {
        escalationBox.hidden = true;
      }

      previewRows.innerHTML = (d.rows || [])
        .map((r) => {
          const badge = r.ok
            ? `<span class="badge badge-positive"><span class="badge-dot"></span>通过</span>`
            : `<span class="badge badge-accent"><span class="badge-dot"></span>报错</span>`;
          const detail =
            d.kind === "budget"
              ? `${esc(r.category)}（预算 ${Number(r.planned_amount || 0).toFixed(2)} 万）`
              : `${esc(r.settlement_month)} · ${esc(r.channel_type)}（${esc(r.status)}）`;
          const amt = d.kind === "budget" ? r.actual_amount : r.amount;
          const dt = d.kind === "budget" ? r.spent_date : r.settled_date;
          const msg = r.ok
            ? `<span class="text-muted">${esc(r.voucher_note || "校验通过，待写入")}</span>`
            : `<span class="text-accent">${esc((r.errors || []).join("；"))}</span>`;
          return `
            <tr>
              <td class="mono">L${r.line_no}</td>
              <td>${badge}</td>
              <td><strong class="mono">${esc(r.drama_code)}</strong><div class="text-muted" style="font-size:12px;">${esc(r.drama_title || "未匹配")}</div></td>
              <td>${detail}</td>
              <td class="num-right mono">${Number(amt || 0).toFixed(2)}</td>
              <td><div class="mono" style="font-size:12px;">${esc(dt)}</div><div class="text-muted" style="font-size:12px;">${esc(r.handler)}</div></td>
              <td>${msg}</td>
            </tr>
          `;
        })
        .join("");

      previewPanel.hidden = false;
      commitBtn.disabled = !d.can_commit;
      if (d.can_commit) {
        showNotice("success", `<span>全部 ${d.valid_count} 行预检通过（拟入账 ${Number(d.total_amount).toFixed(2)} 万元），现可点击「确认原子写入 SQLite」。</span>`);
      } else {
        showNotice("error", `<span>存在 ${d.error_count} 行校验失败，已阻断写入，请根据下方行号定位修正后重新体检。</span>`);
      }
    } catch (_e) {
      showNotice("error", "<span>预检请求异常，请确认服务正常。</span>");
    } finally {
      previewBtn.disabled = false;
      previewBtn.textContent = "第一步：执行 Dry-Run 逐行体检（不写库）";
    }
  });

  commitBtn.addEventListener("click", async () => {
    if (commitBtn.disabled) return;
    commitBtn.disabled = true;
    commitBtn.textContent = "正在单事务原子入库…";
    try {
      const resp = await fetch("/api/batch-import/commit", { method: "POST", body: buildFormData() });
      const json = await resp.json();
      if (resp.ok && json.ok && json.data) {
        const d = json.data;
        const extra = d.escalated_count ? `，触发 ${d.escalated_count} 部越线提级审计` : "";
        showNotice(
          "success",
          `<span>已原子导入 ${d.imported_count} 笔流水（涉及 ${d.affected_dramas} 部剧，总额 ${Number(d.total_amount).toFixed(2)} 万元${extra}），全站七图看板与审计中心已同步更新。</span>` +
            `<span style="display:flex;gap:8px;flex-shrink:0;"><a class="btn btn-primary btn-sm" href="/analytics">查看七图联动</a><a class="btn btn-secondary btn-sm" href="/audit-logs">查看审计留痕</a></span>`
        );
      } else {
        showNotice("error", `<span>${esc(json.error || "原子导入失败，已全部回滚")}</span>`);
      }
    } catch (_e) {
      showNotice("error", "<span>导入提交失败，数据库未发生部分写入。</span>");
    } finally {
      commitBtn.textContent = "第二步：确认原子写入 SQLite";
    }
  });
})();
