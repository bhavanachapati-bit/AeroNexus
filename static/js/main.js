/* AeroNexus Shared Client Helpers */

(function () {
  const html = document.documentElement;
  const savedTheme = localStorage.getItem("aeronexus_theme") || "dark";
  html.setAttribute("data-theme", savedTheme);

  window.toggleTheme = function () {
    const current = html.getAttribute("data-theme") || "dark";
    const next = current === "dark" ? "light" : "dark";
    html.setAttribute("data-theme", next);
    localStorage.setItem("aeronexus_theme", next);
    const label = document.getElementById("themeToggleLabel");
    if (label) label.textContent = next === "dark" ? "Light Mode" : "Dark Mode";
  };

  document.addEventListener("DOMContentLoaded", () => {
    const label = document.getElementById("themeToggleLabel");
    if (label) {
      const current = html.getAttribute("data-theme") || "dark";
      label.textContent = current === "dark" ? "Light Mode" : "Dark Mode";
    }
  });

  window.statusBadgeHtml = function (status) {
    const s = (status || "").toLowerCase();
    if (s.includes("on-time") || s === "available" || s === "approved" || s === "executed" || s === "checked-in") {
      return `<span class="badge badge-ontime">${status}</span>`;
    }
    if (s.includes("delay") || s.includes("pending") || s === "occupied" || s === "moderate" || s === "medium") {
      return `<span class="badge badge-delayed">${status}</span>`;
    }
    if (s.includes("cancel") || s.includes("conflict") || s.includes("critical") || s.includes("severe") || s.includes("rejected")) {
      return `<span class="badge badge-cancelled">${status}</span>`;
    }
    if (s.includes("divert") || s.includes("high") || s.includes("rest")) {
      return `<span class="badge badge-diverted">${status}</span>`;
    }
    return `<span class="badge badge-cyan">${status}</span>`;
  };
})();
