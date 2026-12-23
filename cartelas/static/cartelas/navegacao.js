(() => {
  "use strict";
  const menu = document.querySelector(".mobile-menu");
  if (!menu) return;
  document.addEventListener("click", event => {
    if (menu.open && !menu.contains(event.target)) menu.open = false;
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && menu.open) {
      menu.open = false;
      menu.querySelector("summary").focus();
    }
  });
  window.matchMedia("(min-width: 601px)").addEventListener("change", event => {
    if (event.matches) menu.open = false;
  });
})();
