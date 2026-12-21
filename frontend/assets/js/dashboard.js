/**
 * Module 2: Farmer Dashboard controller
 */

(async function () {
  if (!AgriAPI.requireAuth()) return;
  renderAppLayout("Farmer Dashboard", "Your personalized smart farming overview", "dashboard.html");

  async function loadDashboard() {
    try {
      const [summary, profile] = await Promise.all([
        AgriAPI.get("/dashboard/summary"),
        AgriAPI.get("/auth/me"),
      ]);

      AgriAPI.setSession(AgriAPI.getToken(), profile);

      document.getElementById("dash-greeting").textContent = `Welcome, ${summary.farmer_name}!`;
      const parts = [summary.location_label];
      if (summary.farm_size_acres != null) parts.push(`${summary.farm_size_acres} acres`);
      if (summary.primary_soil_type) parts.push(`${summary.primary_soil_type} soil`);
      document.getElementById("dash-profile-line").textContent = parts.join(" • ");

      document.getElementById("stat-preds").textContent = summary.total_recommendations;
      document.getElementById("stat-disease").textContent = summary.total_disease_checks;
      document.getElementById("stat-crops").textContent = summary.total_crops_in_library;
      document.getElementById("stat-schemes").textContent = summary.total_schemes;
      document.getElementById("dash-fert-count").textContent = `${summary.total_fertilizers_in_library} fertilizers indexed`;

      const mlBadge = document.getElementById("status-ml");
      mlBadge.textContent = summary.model_ready ? "Trained & Ready" : "Not Trained";
      mlBadge.className = `badge ${summary.model_ready ? "text-bg-success" : "text-bg-warning"}`;

      document.getElementById("status-weather").textContent = summary.weather_provider;

      const aiBadge = document.getElementById("status-ai");
      aiBadge.textContent = summary.ai_configured ? `Ready (${summary.ai_provider})` : "API Key Needed";
      aiBadge.className = `badge ${summary.ai_configured ? "text-bg-success" : "text-bg-warning"}`;

      // Recent predictions table
      const predsEl = document.getElementById("dash-recent-preds");
      if (!summary.recent_predictions.length) {
        predsEl.innerHTML = `
          <div class="text-center py-4 text-muted small">
            <i class="bi bi-cpu fs-2 d-block mb-2 opacity-50"></i>
            No crop predictions yet. Run your first soil analysis to see recommendations here.
          </div>`;
      } else {
        predsEl.innerHTML = `
          <div class="table-responsive">
            <table class="table table-sm align-middle mb-0">
              <thead class="table-light">
                <tr><th>Recommended Crop</th><th>Confidence</th><th>Date</th></tr>
              </thead>
              <tbody>
                ${summary.recent_predictions
                  .map(
                    (p) => `
                  <tr>
                    <td class="fw-semibold text-success">${escapeHtml(formatCropName(p.recommended_crop))}</td>
                    <td><span class="as-badge-soft">${escapeHtml(p.confidence)}%</span></td>
                    <td class="small text-muted">${escapeHtml(formatDateTime(p.created_at))}</td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>`;
      }

      // Recent disease checks
      const diseaseEl = document.getElementById("dash-recent-disease");
      if (!summary.recent_disease_checks.length) {
        diseaseEl.innerHTML = `
          <div class="text-center py-4 text-muted small">
            <i class="bi bi-bug fs-2 d-block mb-2 opacity-50"></i>
            No leaf scans recorded yet.
          </div>`;
      } else {
        diseaseEl.innerHTML = `
          <div class="list-group list-group-flush">
            ${summary.recent_disease_checks
              .map(
                (c) => `
              <div class="list-group-item px-0 d-flex justify-content-between align-items-center">
                <div>
                  <div class="fw-semibold small">${escapeHtml(c.condition_name)}</div>
                  <div class="text-muted" style="font-size:0.75rem;">${escapeHtml(c.crop_name || "Unknown crop")} &bull; ${escapeHtml(formatDateTime(c.created_at))}</div>
                </div>
                <span class="as-badge-soft">${escapeHtml(c.severity)}</span>
              </div>`
              )
              .join("")}
          </div>`;
      }

      // Pre-fill profile modal
      document.getElementById("prof-name").value = profile.full_name || "";
      document.getElementById("prof-phone").value = profile.phone || "";
      document.getElementById("prof-state").value = profile.state || "";
      document.getElementById("prof-district").value = profile.district || "";
      document.getElementById("prof-village").value = profile.village || "";
      document.getElementById("prof-size").value = profile.farm_size_acres ?? "";
      document.getElementById("prof-soil").value = profile.primary_soil_type || "";
    } catch (err) {
      showToast(err.message, "danger");
    }
  }

  document.getElementById("profile-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const sizeVal = document.getElementById("prof-size").value;
      const updated = await AgriAPI.put("/auth/me", {
        full_name: document.getElementById("prof-name").value.trim(),
        phone: document.getElementById("prof-phone").value.trim() || null,
        state: document.getElementById("prof-state").value.trim() || null,
        district: document.getElementById("prof-district").value.trim() || null,
        village: document.getElementById("prof-village").value.trim() || null,
        farm_size_acres: sizeVal !== "" ? parseFloat(sizeVal) : null,
        primary_soil_type: document.getElementById("prof-soil").value || null,
      });
      AgriAPI.setSession(AgriAPI.getToken(), updated);
      bootstrap.Modal.getInstance(document.getElementById("profileModal"))?.hide();
      showToast("Profile updated successfully.");
      await loadDashboard();
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  await loadDashboard();
})();
