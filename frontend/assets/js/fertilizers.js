/**
 * Module 5: Fertilizer Information controller
 */

(async function () {
  renderAppLayout(
    "Fertilizer Library",
    "NPK ratios, organic inputs, bio-fertilizers, application timing & safety",
    "fertilizers.html"
  );

  const grid = document.getElementById("fertilizers-grid");
  const searchInput = document.getElementById("fert-search");
  const catSel = document.getElementById("fert-category");
  const orgCheck = document.getElementById("fert-organic");
  const modal = new bootstrap.Modal(document.getElementById("fertModal"));
  let currentItems = [];

  function openDetail(item) {
    document.getElementById("fm-name").textContent = item.name;
    document.getElementById("fm-body").innerHTML = `
      <div class="d-flex flex-wrap gap-2 mb-3">
        <span class="as-badge-soft">${escapeHtml(item.category)}</span>
        <span class="badge text-bg-light border text-dark">NPK: ${escapeHtml(item.npk_ratio)}</span>
        ${item.is_organic ? '<span class="badge text-bg-success">Organic / Bio</span>' : ""}
      </div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1">Primary Nutrient</h6><p class="small mb-0">${escapeHtml(item.primary_nutrient)}</p></div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1">Suitable Crops</h6><p class="small mb-0">${escapeHtml(item.suitable_crops)}</p></div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1">Recommended Dosage</h6><p class="small mb-0">${escapeHtml(item.recommended_dosage)}</p></div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1">Application Timing</h6><p class="small mb-0">${escapeHtml(item.application_timing)}</p></div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1">Key Benefits</h6><p class="small mb-0">${escapeHtml(item.benefits)}</p></div>
      <div class="mb-3"><h6 class="fw-bold text-success mb-1">Soil Suitability</h6><p class="small mb-0">${escapeHtml(item.soil_suitability)}</p></div>
      <div class="alert alert-warning small mb-0"><strong>Precautions:</strong> ${escapeHtml(item.precautions)}</div>`;
    modal.show();
  }

  async function loadFertilizers() {
    const params = new URLSearchParams();
    if (searchInput.value.trim()) params.set("search", searchInput.value.trim());
    if (catSel.value !== "all") params.set("category", catSel.value);
    if (orgCheck.checked) params.set("organic_only", "true");

    try {
      currentItems = await AgriAPI.get(`/fertilizers?${params.toString()}`);
      if (!currentItems.length) {
        grid.innerHTML = `<div class="col-12 text-center py-5 text-muted">No matching fertilizers found.</div>`;
        return;
      }

      grid.innerHTML = currentItems
        .map(
          (f, idx) => `
          <div class="col-md-6 col-xl-4">
            <div class="as-feature-card d-flex flex-column">
              <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                <h3 class="h6 fw-bold mb-0">${escapeHtml(f.name)}</h3>
                <span class="${f.is_organic ? "badge text-bg-success" : "as-badge-soft"}">${f.is_organic ? "Organic" : escapeHtml(f.category)}</span>
              </div>
              <div class="small fw-semibold text-success mb-2">NPK: ${escapeHtml(f.npk_ratio)}</div>
              <p class="small text-muted mb-2"><strong>Best for:</strong> ${escapeHtml(f.suitable_crops)}</p>
              <p class="small text-muted flex-grow-1 mb-3">${escapeHtml(f.benefits)}</p>
              <button class="btn btn-as-outline btn-sm w-100 mt-auto" data-idx="${idx}">
                Dosage &amp; Safety Details
              </button>
            </div>
          </div>`
        )
        .join("");

      grid.querySelectorAll("[data-idx]").forEach((btn) => {
        btn.addEventListener("click", () => openDetail(currentItems[Number(btn.dataset.idx)]));
      });
    } catch (err) {
      grid.innerHTML = `<div class="col-12"><div class="alert alert-danger">${escapeHtml(err.message)}</div></div>`;
    }
  }

  let debounce;
  searchInput.addEventListener("input", () => {
    clearTimeout(debounce);
    debounce = setTimeout(loadFertilizers, 220);
  });
  catSel.addEventListener("change", loadFertilizers);
  orgCheck.addEventListener("change", loadFertilizers);

  await loadFertilizers();
})();
