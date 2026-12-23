/**
 * 双主题圆形扩散换肤模块（Circular Theme Reveal）
 * 优先使用 View Transitions API 沿按钮圆心扩散 clip-path；不支持时优雅降级。
 */
(function () {
  const STORAGE_KEY = "frameledger-theme";

  function getCurrentTheme() {
    return document.documentElement.getAttribute("data-theme") || "light";
  }

  function updateToggleIcon(theme) {
    const sun = document.getElementById("themeIconSun");
    const moon = document.getElementById("themeIconMoon");
    const btn = document.getElementById("themeToggleBtn");
    if (!sun || !moon || !btn) return;
    if (theme === "dark") {
      sun.style.display = "block";
      moon.style.display = "none";
      btn.setAttribute("aria-label", "切换为场记宣纸白浅色主题");
      btn.setAttribute("title", "切换浅色主题（场记宣纸白）");
    } else {
      sun.style.display = "none";
      moon.style.display = "block";
      btn.setAttribute("aria-label", "切换为审片暗房黑深色主题");
      btn.setAttribute("title", "切换暗色主题（审片暗房黑）");
    }
  }

  function applyTheme(nextTheme) {
    document.documentElement.setAttribute("data-theme", nextTheme);
    try {
      localStorage.setItem(STORAGE_KEY, nextTheme);
    } catch (_e) {
      /* 忽略隐私模式存储限制 */
    }
    updateToggleIcon(nextTheme);
    window.dispatchEvent(new CustomEvent("frameledger:themechange", { detail: { theme: nextTheme } }));
  }

  function toggleWithCircularReveal(event) {
    const nextTheme = getCurrentTheme() === "dark" ? "light" : "dark";
    const btn = event.currentTarget;
    const prefersReduced =
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (!document.startViewTransition || prefersReduced) {
      applyTheme(nextTheme);
      return;
    }

    const rect = btn.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const endRadius = Math.hypot(
      Math.max(cx, window.innerWidth - cx),
      Math.max(cy, window.innerHeight - cy)
    );

    const transition = document.startViewTransition(() => {
      applyTheme(nextTheme);
    });

    transition.ready.then(() => {
      document.documentElement.animate(
        {
          clipPath: [
            `circle(0px at ${cx}px ${cy}px)`,
            `circle(${endRadius}px at ${cx}px ${cy}px)`,
          ],
        },
        {
          duration: 480,
          easing: "cubic-bezier(0.22, 1, 0.36, 1)",
          pseudoElement: "::view-transition-new(root)",
        }
      );
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    updateToggleIcon(getCurrentTheme());
    const btn = document.getElementById("themeToggleBtn");
    if (btn) {
      btn.addEventListener("click", toggleWithCircularReveal);
    }
  });

  window.FrameLedgerTheme = { getCurrentTheme, applyTheme };
})();
