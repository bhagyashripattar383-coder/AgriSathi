/**
 * Module 4: Crop Information & Cultivation Guidance controller
 */

(async function () {
  renderAppLayout(
    "Crop Cultivation Guides",
    "Practical agronomy reference for sowing, irrigation, nutrients, pests & harvest",
    "crops.html"
  );

  const grid = document.getElementById("crops-grid");
  const searchInput = document.getElementById("crop-search");
  const seasonSel = document.getElementById("crop-season");
  const catSel = document.getElementById("crop-category");
  const modal = new bootstrap.Modal(document.getElementById("cropDetailModal"));
  let currentCrops = [];

  function openDetail(crop) {
    document.getElementById("cd-name").textContent = crop.name;
    document.getElementById("cd-sci").textContent = crop.scientific_name;
    document.getElementById("cd-body").innerHTML = `
      <p class="text-muted">${escapeHtml(crop.summary)}</p>
      <div class="row g-2 mb-3">
        <div class="col-sm-6 col-md-4"><div class="p-2 bg-light rounded-3 small"><strong>Season:</strong> ${escapeHtml(crop.season)}</div></div>
        <div class="col-sm-6 col-md-4"><div class="p-2 bg-light rounded-3 small"><strong>Category:</strong> ${escapeHtml(crop.category)}</div></div>
        <div class="col-sm-6 col-md-4"><div class="p-2 bg-light rounded-3 small"><strong>Water Need:</strong> ${escapeHtml(crop.water_requirement)}</div></div>
        <div class="col-sm-6 col-md-4"><div class="p-2 bg-light rounded-3 small"><strong>Ideal pH:</strong> ${escapeHtml(crop.ideal_ph)}</div></div>
        <div class="col-sm-6 col-md-4"><div class="p-2 bg-light rounded-3 small"><strong>Temp:</strong> ${escapeHtml(crop.temperature_range)}</div></div>
        <div class="col-sm-6 col-md-4"><div class="p-2 bg-light rounded-3 small"><strong>Duration:</strong> ${escapeHtml(crop.duration_days)}</div></div>
      </div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1"><i class="bi bi-layers me-1"></i>Soil &amp; Rainfall</h6><p class="small mb-0">${escapeHtml(crop.soil_type)} &bull; Rainfall: ${escapeHtml(crop.rainfall_range)}</p></div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1"><i class="bi bi-seedling me-1"></i>Sowing Method</h6><p class="small mb-0">${escapeHtml(crop.sowing_method)}</p></div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1"><i class="bi bi-droplet-half me-1"></i>Fertilizer Plan</h6><p class="small mb-0">${escapeHtml(crop.fertilizer_plan)}</p></div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1"><i class="bi bi-water me-1"></i>Irrigation Schedule</h6><p class="small mb-0">${escapeHtml(crop.irrigation_schedule)}</p></div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1"><i class="bi bi-shield-check me-1"></i>Pest &amp; Disease Management</h6><p class="small mb-0">${escapeHtml(crop.pest_management)}</p></div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1"><i class="bi bi-scissors me-1"></i>Harvesting Tips</h6><p class="small mb-0">${escapeHtml(crop.harvesting_tips)}</p></div>
      <div class="alert alert-success py-2 small mb-0"><strong>Expected Yield:</strong> ${escapeHtml(crop.expected_yield)}</div>`;
    modal.show();
  }

  async function loadCrops() {
    const params = new URLSearchParams();
    if (searchInput.value.trim()) params.set("search", searchInput.value.trim());
    if (seasonSel.value !== "all") params.set("season", seasonSel.value);
    if (catSel.value !== "all") params.set("category", catSel.value);

    try {
      currentCrops = await AgriAPI.get(`/crops?${params.toString()}`);
      if (!currentCrops.length) {
        grid.innerHTML = `<div class="col-12 text-center py-5 text-muted">No matching crops found. Try clearing filters.</div>`;
        return;
      }
      grid.innerHTML = currentCrops
        .map(
          (c, i) => `
          <div class="col-md-6 col-xl-4">
            <div class="as-feature-card d-flex flex-column">
              <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                <div>
                  <h3 class="h6 fw-bold mb-0">${escapeHtml(c.name)}</h3>
                  <div class="text-muted fst-italic" style="font-size:0.78rem;">${escapeHtml(c.scientific_name)}</div>
                </div>
                <span class="as-badge-soft">${escapeHtml(c.season)}</span>
              </div>
              <p class="small text-muted flex-grow-1 mb-3">${escapeHtml(c.summary)}</p>
              <div class="d-flex flex-wrap gap-2 small text-muted mb-3">
                <span><i class="bi bi-thermometer-half text-success"></i> ${escapeHtml(c.temperature_range)}</span>
                <span><i class="bi bi-droplet text-primary"></i> ${escapeHtml(c.water_requirement)}</span>
              </div>
              <button class="btn btn-as-outline btn-sm w-100 mt-auto" data-idx="${i}">
                View Full Guide
              </button>
            </div>
          </div>`
        )
        .join("");

      grid.querySelectorAll("[data-idx]").forEach((btn) => {
        btn.addEventListener("click", () => openDetail(currentCrops[Number(btn.dataset.idx)]));
      });
    } catch (err) {
      grid.innerHTML = `<div class="col-12"><div class="alert alert-danger">${escapeHtml(err.message)}</div></div>`;
    }
  }

  let debounce;
  searchInput.addEventListener("input", () => {
    clearTimeout(debounce);
    debounce = setTimeout(loadCrops, 220);
  });
  seasonSel.addEventListener("change", loadCrops);
  catSel.addEventListener("change", loadCrops);
  document.getElementById("crop-filter-reset").addEventListener("click", () => {
    searchInput.value = "";
    seasonSel.value = "all";
    catSel.value = "all";
    loadCrops();
  });

  await loadCrops();

  // Auto-open crop detail if linked from Crop Recommendation (?crop=rice)
  const slugParam = new URLSearchParams(window.location.search).get("crop");
  if (slugParam) {
    const match = currentCrops.find((c) => c.slug === slugParam.toLowerCase());
    if (match) {
      openDetail(match);
    } else {
      try {
        const direct = await AgriAPI.get(`/crops/${encodeURIComponent(slugParam)}`);
        openDetail(direct);
      } catch {
        // Ignore missing slug
      }
    }
  }
})();
