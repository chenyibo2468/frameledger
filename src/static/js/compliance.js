(() => {
  const dialog = document.getElementById("auditDialog");
  const form = dialog.querySelector("form");
  document.querySelectorAll("[data-audit]").forEach(button => {
    button.addEventListener("click", () => {
      const row = JSON.parse(button.dataset.audit);
      const proofs = document.getElementById("aiProofs");
      proofs.hidden = proofs.disabled = !row.has_ai_content;
      document.getElementById("aiExempt").hidden = row.has_ai_content;
      form.action = button.dataset.updateUrl + window.location.search;
      document.getElementById("auditTitle").textContent = row.drama_title;
      document.getElementById("auditWarning").textContent = row.submission_blockers.join("；") || row.tier_escalation_message;
      form.querySelectorAll("[name]:not([type=hidden])").forEach(input => {
        if (input.type === "checkbox") input.checked = row[input.name];
        else input.value = row[input.name];
      });
      if (row.review_required && row.audit_status === "审定通过") {
        // 提级前的通过记录仅供参考，要求用户主动选择本次复审结果。
        form.elements.audit_status.value = "";
      }
      dialog.showModal();
      dialog.scrollTop = 0;
    });
  });
  dialog.querySelectorAll("[data-dismiss]").forEach(button => {
    button.addEventListener("click", () => dialog.close());
  });
})();
