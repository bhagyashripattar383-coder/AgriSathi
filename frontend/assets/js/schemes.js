/**
 * Module 9: Government Agricultural Schemes controller
 */

(async function () {
  renderAppLayout(
    "Government Agricultural Schemes",
    "Eligibility, required documents, application steps & official portals",
    "schemes.html"
  );

  const grid = document.getElementById("schemes-grid");
  const searchInput = document.getElementById("scheme-search");
  const catSel = document.getElementById("scheme-category");

  async function loadSchemes() {
    const params = new URLSearchParams();
    if (searchInput.value.trim()) params.set("search", searchInput.value.trim());
    if (catSel.value !== "all") params.set("category", catSel.value);

    try {
      const schemes = await AgriAPI.get(`/schemes?${params.toString()}`);
      if (!schemes.length) {
        grid.innerHTML = `<div class="col-12 text-center py-5 text-muted">No matching schemes found.</div>`;
        return;
      }

      grid.innerHTML = schemes
        .map(
          (s) => `
          <div class="col-lg-6">
            <div class="as-card h-100 d-flex flex-column">
              <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                <div>
                  <span class="as-badge-soft mb-1">${escapeHtml(s.category)}</span>
                  <h3 class="h6 fw-bold mb-0 mt-1">${escapeHtml(s.title)}</h3>
                  <div class="text-muted" style="font-size:0.78rem;">${escapeHtml(s.ministry)} &bull; ${escapeHtml(s.level)}</div>
                </div>
                <span class="badge text-bg-light border text-dark">${escapeHtml(s.code)}</span>
              </div>
              <p class="small text-muted mb-3">${escapeHtml(s.summary)}</p>
              <div class="small mb-2"><strong>Key Benefits:</strong> ${escapeHtml(s.benefits)}</div>
              <div class="small mb-2"><strong>Eligibility:</strong> ${escapeHtml(s.eligibility)}</div>
              <div class="small mb-2"><strong>Documents:</strong> ${escapeHtml(s.documents_required)}</div>
              <div class="small mb-3 flex-grow-1"><strong>How to Apply:</strong> ${escapeHtml(s.how_to_apply)}</div>
              <a href="${escapeHtml(s.official_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-as-outline btn-sm align-self-start">
                <i class="bi bi-box-arrow-up-right me-1"></i>Official Portal
              </a>
            </div>
          </div>`
        )
        .join("");
    } catch (err) {
      grid.innerHTML = `<div class="col-12"><div class="alert alert-danger">${escapeHtml(err.message)}</div></div>`;
    }
  }

  let debounce;
  searchInput.addEventListener("input", () => {
    clearTimeout(debounce);
    debounce = setTimeout(loadSchemes, 220);
  });
  catSel.addEventListener("change", loadSchemes);

  await loadSchemes();
})();
