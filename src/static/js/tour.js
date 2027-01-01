/**
 * 90 秒交互式「评委导览模式（Guided Story Tour）」：
 * 仅在用户主动点击「评委导览」时开启，用 6 步暗房故事卡串联 FrameLedger v5.0 全站王牌亮点，支持跨页直达。
 */
(function () {
  const STEPS = [
    {
      step: "01 / 06",
      title: "红果全网搜剧 + 一键 7 表流水精算",
      desc: "输入任意未收录红果爆款剧（支持剧名/演员/厂牌），多源融合拉取真实海报并用 Python 行业基准推演全周期成本与回款，一键入库后可随时核销转实盘。",
      url: "/discover",
      cta: "前往红果全网搜剧 →",
    },
    {
      step: "02 / 06",
      title: "三合一财务量化实验室（沙盘 · 蒙特卡洛 · 桑基流）",
      desc: "进入任意剧目档案：查看在拍剧 EFC 完工成本预测，切换免费 IAA / 保底分成 / 付费投流三模式，跑 1,000 次蒙特卡洛风险仿真并溯源资金桑基与净利瀑布桥。",
      url: "/dramas/1#breakevenSandbox",
      cta: "打开量化决策实验室 →",
    },
    {
      step: "03 / 06",
      title: "制片流水线六阶段看板 + 12 月 1 日合规门禁",
      desc: "拖拽剧目卡跨阶段流转；若剧目未满足单集 ≥60 秒或 AI 三项证明，拖入「投流测试 / 红果热播」将被后端合规门禁实时拦截弹回。",
      url: "/dramas?view=board",
      cta: "体验合规门禁看板 →",
    },
    {
      step: "04 / 06",
      title: "多剧甘特排期撞档侦测 + A4 每日通告单",
      desc: "按日期横向铺开多剧拍摄排期条，Python 自动侦测同取景地与同统筹撞档并标红，点击任意条块直接打印电影制片标准 A4 每日片场通告单（Call Sheet）。",
      url: "/schedules",
      cta: "查看甘特排期与通告单 →",
    },
    {
      step: "05 / 06",
      title: "八图数据洞察 + 统计建模 + 多表 Excel / 审计包",
      desc: "覆盖 OLS 线性回归、Z-Score 失血凭证侦测、六题材甜点区间、全盘资金桑基图与 EFC 越级预警，一键导出 5 Sheet 标准 Excel 与 SHA-256 结项审计包。",
      url: "/analytics",
      cta: "进入数据洞察大屏 →",
    },
    {
      step: "06 / 06",
      title: "AI 制片参谋 · RBAC 角色切换 · 离线 API 试验台",
      desc: "右下角「AI 参谋」支持离线自然语言实时问数；顶栏可一键切换 4 角色演示真实 403 越权拦截与审计留痕；按 Ctrl+K 或 ? 解锁全键盘效率。",
      url: "/api/docs",
      cta: "查看离线 OpenAPI 试验台 →",
    },
  ];

  function initTour() {
    const trigger = document.getElementById("tourStartBtn");
    if (!trigger) return;

    let overlay = null;
    let idx = 0;

    function render() {
      const s = STEPS[idx];
      overlay.querySelector("#tourStepBadge").textContent = s.step;
      overlay.querySelector("#tourTitle").textContent = s.title;
      overlay.querySelector("#tourDesc").textContent = s.desc;
      const goBtn = overlay.querySelector("#tourGoBtn");
      goBtn.href = s.url;
      goBtn.textContent = s.cta;
      overlay.querySelector("#tourPrevBtn").disabled = idx === 0;
      overlay.querySelector("#tourNextBtn").textContent = idx === STEPS.length - 1 ? "完成导览" : "下一步 →";
      overlay.querySelectorAll(".tour-dot").forEach((d, i) => d.classList.toggle("is-active", i === idx));
    }

    function openTour(startIndex = 0) {
      idx = startIndex;
      if (!overlay) {
        overlay = document.createElement("aside");
        overlay.id = "guidedTourCard";
        overlay.className = "tour-card";
        overlay.setAttribute("aria-label", "90 秒评委导览");
        overlay.innerHTML = `
          <div class="tour-head">
            <span class="badge badge-accent mono" id="tourStepBadge">01 / 06</span>
            <span class="mono text-muted" style="font-size:11px;">FRAMELEDGER V5.0 GUIDED STORY</span>
            <button type="button" class="btn btn-ghost btn-xs" id="tourCloseBtn" aria-label="关闭导览">✕</button>
          </div>
          <h3 class="tour-title" id="tourTitle"></h3>
          <p class="tour-desc" id="tourDesc"></p>
          <div class="tour-dots">${STEPS.map((_, i) => `<button type="button" class="tour-dot" data-tour-dot="${i}" aria-label="跳至第 ${i + 1} 步"></button>`).join("")}</div>
          <div class="tour-actions">
            <button type="button" class="btn btn-ghost btn-sm" id="tourPrevBtn">上一步</button>
            <a class="btn btn-secondary btn-sm" id="tourGoBtn" href="#">立即前往</a>
            <button type="button" class="btn btn-primary btn-sm" id="tourNextBtn">下一步 →</button>
          </div>
        `;
        document.body.appendChild(overlay);
        overlay.querySelector("#tourCloseBtn").addEventListener("click", () => {
          overlay.hidden = true;
          sessionStorage.removeItem("fl-tour-step");
        });
        overlay.querySelector("#tourPrevBtn").addEventListener("click", () => {
          if (idx > 0) {
            idx -= 1;
            sessionStorage.setItem("fl-tour-step", String(idx));
            render();
          }
        });
        overlay.querySelector("#tourNextBtn").addEventListener("click", () => {
          if (idx < STEPS.length - 1) {
            idx += 1;
            sessionStorage.setItem("fl-tour-step", String(idx));
            render();
          } else {
            overlay.hidden = true;
            sessionStorage.removeItem("fl-tour-step");
          }
        });
        overlay.querySelector("#tourGoBtn").addEventListener("click", () => {
          sessionStorage.setItem("fl-tour-step", String(idx));
        });
        overlay.querySelectorAll("[data-tour-dot]").forEach((dot) =>
          dot.addEventListener("click", () => {
            idx = Number(dot.dataset.tourDot);
            sessionStorage.setItem("fl-tour-step", String(idx));
            render();
          })
        );
      }
      overlay.hidden = false;
      render();
    }

    trigger.addEventListener("click", () => openTour(0));

    // 若用户刚从导览点“前往某页”，自动续接当前步骤卡片
    const saved = sessionStorage.getItem("fl-tour-step");
    if (saved !== null) {
      const parsed = Number(saved);
      if (Number.isInteger(parsed) && parsed >= 0 && parsed < STEPS.length) {
        openTour(parsed);
      }
    }
  }

  document.addEventListener("DOMContentLoaded", initTour);
})();
