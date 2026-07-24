(() => {
  "use strict";

  const navToggle = document.querySelector("[data-nav-toggle]");
  const siteNav = document.querySelector("[data-site-nav]");

  if (navToggle && siteNav) {
    navToggle.addEventListener("click", () => {
      const isOpen = siteNav.dataset.open === "true";
      siteNav.dataset.open = String(!isOpen);
      navToggle.setAttribute("aria-expanded", String(!isOpen));
    });
  }

  document.querySelectorAll("[data-dismiss-flash]").forEach((button) => {
    button.addEventListener("click", () => {
      const alert = button.closest("[role='status'], [role='alert']");
      if (alert) {
        alert.hidden = true;
      }
    });
  });
})();
