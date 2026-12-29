/**
 * 顶栏弹性滑动指示块（Sliding Nav Highlight）、首页跟手读数微条与 Flash 控制。
 */
(function () {
  function initSlidingNav() {
    const nav = document.getElementById("mainNav");
    const indicator = document.getElementById("navIndicator");
    if (!nav || !indicator) return;

    const links = Array.from(nav.querySelectorAll(".nav-link"));
    const activeLink = nav.querySelector(".nav-link.is-active") || links[0];

    function moveTo(target, instant) {
      if (!target) return;
      if (instant) {
        indicator.style.transition = "none";
      }
      const x = target.offsetLeft - 4;
      indicator.style.width = `${target.offsetWidth}px`;
      indicator.style.transform = `translateX(${x}px)`;
      indicator.style.opacity = "1";
      if (instant) {
        /* 强制回流后恢复弹性过渡 */
        void indicator.offsetWidth;
        indicator.style.transition = "";
      }
    }

    if (activeLink) {
      moveTo(activeLink, true);
      nav.scrollLeft = activeLink.offsetLeft - (nav.clientWidth - activeLink.offsetWidth) / 2;
    }

    links.forEach((link) => {
      link.addEventListener("mouseenter", () => {
        nav.classList.add("has-hover");
        links.forEach((el) => el.classList.remove("is-hovered"));
        link.classList.add("is-hovered");
        moveTo(link, false);
      });
    });

    nav.addEventListener("mouseleave", () => {
      nav.classList.remove("has-hover");
      links.forEach((el) => el.classList.remove("is-hovered"));
      if (activeLink) {
        moveTo(activeLink, false);
      }
    });

    window.addEventListener("resize", () => {
      if (activeLink) moveTo(activeLink, true);
    });
  }

  function initScrubBars() {
    const container = document.getElementById("scrubBars");
    if (!container) return;

    const items = Array.from(container.querySelectorAll(".scrub-bar-item"));
    const link = document.getElementById("scrubLink");
    const titleEl = document.getElementById("scrubTitle");
    const subEl = document.getElementById("scrubSub");
    const heatEl = document.getElementById("scrubHeat");
    const roiEl = document.getElementById("scrubRoi");
    const revEl = document.getElementById("scrubRev");

    function activateItem(item) {
      items.forEach((el) => el.classList.remove("is-active"));
      item.classList.add("is-active");
      link.setAttribute("href", item.getAttribute("href"));
      link.setAttribute("aria-label", "查看《" + item.dataset.title + "》档案");
      if (titleEl) titleEl.textContent = item.dataset.title || "";
      if (subEl) {
        subEl.textContent = `${item.dataset.code} · ${item.dataset.genre} · 实支 ${item.dataset.actual} 万 / 预算 ${item.dataset.budget} 万`;
      }
      if (heatEl) heatEl.textContent = `${item.dataset.heat} 万`;
      if (roiEl) roiEl.textContent = `${item.dataset.roi}x`;
      if (revEl) revEl.textContent = `${item.dataset.revenue} 万`;
    }

    items.forEach((item, index) => {
      item.addEventListener("keydown", event => {
        if (!["ArrowLeft", "ArrowRight"].includes(event.key) || event.altKey || event.ctrlKey || event.metaKey) return;
        event.preventDefault();
        const step = event.key === "ArrowLeft" ? -1 : 1;
        items[(index + step + items.length) % items.length].focus();
      });
      item.addEventListener("mouseenter", () => {
        container.classList.add("is-scrubbing");
        activateItem(item);
      });
      item.addEventListener("focus", () => {
        container.classList.add("is-scrubbing");
        activateItem(item);
      });
    });

    container.addEventListener("mouseleave", () => {
      container.classList.remove("is-scrubbing");
    });

    container.addEventListener("focusout", event => {
      if (!container.contains(event.relatedTarget)) container.classList.remove("is-scrubbing");
    });

    if (items[0]) {
      activateItem(items[0]);
    }
  }

  function initFlashClose() {
    const stack = document.querySelector(".flash-stack");
    const revenuePanel = document.querySelector(".revenue-detail");
    if (stack && revenuePanel && location.hash === "#revenue-panel") {
      revenuePanel.prepend(stack);
    }
    document.querySelectorAll("[data-flash-close]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const item = btn.closest(".flash-item");
        if (item) item.remove();
      });
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    const register = document.querySelector(".revenue-register");
    if (register && !register.hasAttribute("data-retry") && matchMedia("(max-width: 720px)").matches && location.hash !== "#revenue-form") {
      register.open = false;
    }
    initSlidingNav();
    initScrubBars();
    initFlashClose();
  });
})();
