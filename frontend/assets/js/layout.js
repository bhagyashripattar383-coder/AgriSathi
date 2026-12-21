/**
 * AgriSathi – Shared Navigation Sidebar & Topbar Renderer
 */

const NAV_ITEMS = [
  { section: "Overview" },
  { href: "dashboard.html", icon: "bi-grid-1x2-fill", label: "Dashboard" },
  { section: "Smart Tools" },
  { href: "crop-recommend.html", icon: "bi-cpu-fill", label: "Crop Recommendation" },
  { href: "weather.html", icon: "bi-cloud-sun-fill", label: "Live Weather" },
  { href: "disease-detection.html", icon: "bi-bug-fill", label: "Disease Detection" },
  { href: "assistant.html", icon: "bi-chat-dots-fill", label: "AI Farming Assistant" },
  { section: "Knowledge Hub" },
  { href: "crops.html", icon: "bi-flower1", label: "Crop Guidance" },
  { href: "fertilizers.html", icon: "bi-droplet-half", label: "Fertilizer Library" },
  { href: "schemes.html", icon: "bi-bank2", label: "Govt. Schemes" },
];

function renderAppLayout(pageTitle, pageSubtitle = "", activeFile = "") {
  const sidebarHost = document.getElementById("as-sidebar-host");
  const topbarHost = document.getElementById("as-topbar-host");
  const current = activeFile || window.location.pathname.split("/").pop() || "dashboard.html";
  const farmer = AgriAPI.getFarmer();

  const navHtml = NAV_ITEMS.map((item) => {
    if (item.section) {
      return `<div class="as-nav-section-label">${escapeHtml(item.section)}</div>`;
    }
    const active = current === item.href ? "active" : "";
    return `
      <a href="${item.href}" class="as-nav-link ${active}">
        <i class="bi ${item.icon}"></i>
        <span>${escapeHtml(item.label)}</span>
      </a>
    `;
  }).join("");

  const userDisplay = farmer ? escapeHtml(farmer.full_name) : "Guest Farmer";
  const userSub = farmer
    ? escapeHtml(farmer.district || farmer.state || farmer.email)
    : "Sign in for saved history";

  if (sidebarHost) {
    sidebarHost.innerHTML = `
      <div class="as-backdrop" id="as-sidebar-backdrop"></div>
      <aside class="as-sidebar" id="as-sidebar">
        <div class="as-sidebar-header">
          <a href="dashboard.html" class="as-brand">
            <img src="assets/img/agrisathi-logo.svg" alt="AgriSathi Logo" />
            <span>AgriSathi</span>
          </a>
          <button class="btn btn-sm btn-light d-lg-none" id="as-sidebar-close" aria-label="Close sidebar">
            <i class="bi bi-x-lg"></i>
          </button>
        </div>
        <nav class="as-sidebar-nav" aria-label="Main navigation">
          ${navHtml}
        </nav>
        <div class="as-sidebar-footer">
          <div class="d-flex align-items-center gap-2 mb-2">
            <div class="rounded-circle bg-success-subtle text-success d-flex align-items-center justify-content-center fw-bold" style="width:36px;height:36px;flex-shrink:0;">
              ${escapeHtml((farmer?.full_name || "F").charAt(0).toUpperCase())}
            </div>
            <div class="overflow-hidden">
              <div class="fw-semibold small text-truncate">${userDisplay}</div>
              <div class="text-muted text-truncate" style="font-size:0.75rem;">${userSub}</div>
            </div>
          </div>
          ${
            farmer
              ? `<button class="btn btn-outline-danger btn-sm w-100" id="as-logout-btn"><i class="bi bi-box-arrow-right me-1"></i>Sign Out</button>`
              : `<a href="login.html" class="btn btn-as-primary btn-sm w-100"><i class="bi bi-box-arrow-in-right me-1"></i>Farmer Login</a>`
          }
        </div>
      </aside>
    `;
  }

  if (topbarHost) {
    topbarHost.innerHTML = `
      <header class="as-topbar">
        <div class="d-flex align-items-center gap-3">
          <button class="btn btn-light border d-lg-none" id="as-sidebar-toggle" aria-label="Open menu">
            <i class="bi bi-list fs-5"></i>
          </button>
          <div>
            <h1 class="h5 mb-0 fw-bold text-dark">${escapeHtml(pageTitle)}</h1>
            ${
              pageSubtitle
                ? `<div class="small text-muted">${escapeHtml(pageSubtitle)}</div>`
                : ""
            }
          </div>
        </div>
        <div class="d-flex align-items-center gap-2">
          <a href="index.html" class="btn btn-sm btn-light border d-none d-sm-inline-flex align-items-center gap-1">
            <i class="bi bi-house"></i> Home
          </a>
        </div>
      </header>
    `;
  }

  const sidebar = document.getElementById("as-sidebar");
  const backdrop = document.getElementById("as-sidebar-backdrop");
  const openBtn = document.getElementById("as-sidebar-toggle");
  const closeBtn = document.getElementById("as-sidebar-close");
  const logoutBtn = document.getElementById("as-logout-btn");

  const closeSidebar = () => {
    sidebar?.classList.remove("open");
    backdrop?.classList.remove("show");
  };

  openBtn?.addEventListener("click", () => {
    sidebar?.classList.add("open");
    backdrop?.classList.add("show");
  });
  closeBtn?.addEventListener("click", closeSidebar);
  backdrop?.addEventListener("click", closeSidebar);

  logoutBtn?.addEventListener("click", () => {
    AgriAPI.clearSession();
    window.location.href = "login.html";
  });
}
