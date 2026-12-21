/**
 * Module 3: ML Crop Recommendation controller
 */

(async function () {
  if (!AgriAPI.requireAuth()) return;
  renderAppLayout(
    "Crop Recommendation",
    "Scikit-learn model trained on 2,200 real soil & climate records",
    "crop-recommend.html"
  );

  const form = document.getElementById("crop-rec-form");
  const errBox = document.getElementById("rec-error");

  function showError(msg) {
    errBox.textContent = msg;
    errBox.classList.remove("d-none");
  }
  function clearError() {
    errBox.classList.add("d-none");
    errBox.textContent = "";
  }

  async function loadModelInfo() {
    try {
      const m = await AgriAPI.get("/crop-recommend/model-info");
      document.getElementById("model-badge").textContent = `${m.selected_model} • ${(m.test_accuracy * 100).toFixed(2)}%`;

      const rows = (m.model_comparison || [])
        .map(
          (row) => `
          <tr class="${row.model === m.selected_model ? "table-success fw-semibold" : ""}">
            <td>${escapeHtml(row.model)}</td>
            <td>${(row.cv_accuracy * 100).toFixed(2)}%</td>
            <td>${(row.test_accuracy * 100).toFixed(2)}%</td>
            <td>${(row.macro_f1 * 100).toFixed(2)}%</td>
          </tr>`
        )
        .join("");

      document.getElementById("model-info-box").innerHTML = `
        <div class="mb-2">Dataset: <strong>${m.dataset_rows} samples</strong> across <strong>${m.num_classes} crops</strong>. Selected: <strong>${escapeHtml(m.selected_model)}</strong>.</div>
        <div class="table-responsive">
          <table class="table table-sm mb-0">
            <thead class="table-light">
              <tr><th>Algorithm</th><th>5-Fold CV</th><th>Test Acc.</th><th>Macro F1</th></tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>`;
    } catch (err) {
      document.getElementById("model-badge").textContent = "Model Missing";
      document.getElementById("model-badge").classList.add("as-badge-warn");
      document.getElementById("model-info-box").textContent = err.message;
    }
  }

  async function loadHistory() {
    const wrap = document.getElementById("rec-history-wrap");
    try {
      const items = await AgriAPI.get("/crop-recommend/history");
      if (!items.length) {
        wrap.innerHTML = `<div class="text-center py-3 text-muted">No saved predictions yet.</div>`;
        return;
      }
      wrap.innerHTML = `
        <div class="table-responsive">
          <table class="table table-sm table-hover align-middle mb-0">
            <thead class="table-light">
              <tr>
                <th>Crop</th><th>Confidence</th><th>N / P / K</th><th>Temp / Hum</th><th>pH</th><th>Rain</th><th>Date</th><th></th>
              </tr>
            </thead>
            <tbody>
              ${items
                .map(
                  (h) => `
                <tr>
                  <td class="fw-semibold text-success">${escapeHtml(formatCropName(h.recommended_crop))}</td>
                  <td><span class="as-badge-soft">${h.confidence}%</span></td>
                  <td>${h.nitrogen} / ${h.phosphorus} / ${h.potassium}</td>
                  <td>${h.temperature}°C / ${h.humidity}%</td>
                  <td>${h.ph}</td>
                  <td>${h.rainfall} mm</td>
                  <td class="text-muted">${escapeHtml(formatDateTime(h.created_at))}</td>
                  <td class="text-end">
                    <button class="btn btn-sm btn-outline-danger py-0 px-2" data-del-id="${h.id}" title="Delete">
                      <i class="bi bi-trash"></i>
                    </button>
                  </td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>`;

      wrap.querySelectorAll("[data-del-id]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await AgriAPI.delete(`/crop-recommend/history/${btn.dataset.delId}`);
            showToast("Prediction deleted.");
            await loadHistory();
          } catch (err) {
            showToast(err.message, "danger");
          }
        });
      });
    } catch (err) {
      wrap.textContent = err.message;
    }
  }

  // Optional convenience: prefill live temperature & humidity from farmer's district
  document.getElementById("fill-weather-btn")?.addEventListener("click", async () => {
    const farmer = AgriAPI.getFarmer();
    const city = farmer?.district || farmer?.state || prompt("Enter your city/district name for live weather:");
    if (!city) return;
    try {
      const wx = await AgriAPI.get(`/weather?city=${encodeURIComponent(city)}`);
      document.getElementById("inp-temp").value = wx.temperature_c;
      document.getElementById("inp-humidity").value = wx.humidity_pct;
      showToast(`Filled live weather for ${wx.location_name}: ${wx.temperature_c}°C, ${wx.humidity_pct}%`);
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearError();

    const payload = {
      nitrogen: parseFloat(document.getElementById("inp-n").value),
      phosphorus: parseFloat(document.getElementById("inp-p").value),
      potassium: parseFloat(document.getElementById("inp-k").value),
      temperature: parseFloat(document.getElementById("inp-temp").value),
      humidity: parseFloat(document.getElementById("inp-humidity").value),
      ph: parseFloat(document.getElementById("inp-ph").value),
      rainfall: parseFloat(document.getElementById("inp-rain").value),
    };

    if (Object.values(payload).some((v) => Number.isNaN(v))) {
      showError("Please enter valid numeric values for all 7 soil and weather inputs.");
      return;
    }

    const btn = document.getElementById("rec-submit");
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Analyzing...`;

    try {
      const res = await AgriAPI.post("/crop-recommend", payload);
      document.getElementById("rec-placeholder").classList.add("d-none");
      const out = document.getElementById("rec-output");
      out.classList.remove("d-none");

      const bars = res.top_alternatives
        .map(
          (a) => `
          <div class="mb-2">
            <div class="d-flex justify-content-between small mb-1">
              <span class="fw-medium">${escapeHtml(formatCropName(a.crop))}</span>
              <span class="fw-semibold">${a.probability.toFixed(2)}%</span>
            </div>
            <div class="as-prob-bar">
              <div class="as-prob-fill" style="width:${Math.max(2, Math.min(100, a.probability))}%"></div>
            </div>
          </div>`
        )
        .join("");

      const guideLink = res.crop_guide_slug
        ? `<a href="crops.html?crop=${encodeURIComponent(res.crop_guide_slug)}" class="btn btn-as-outline btn-sm mt-3">
            <i class="bi bi-book me-1"></i>View ${escapeHtml(formatCropName(res.recommended_crop))} Cultivation Guide
           </a>`
        : "";

      out.innerHTML = `
        <div class="d-flex justify-content-between align-items-start flex-wrap gap-2 mb-3">
          <div>
            <div class="small text-uppercase text-muted fw-semibold">Recommended Crop</div>
            <h3 class="display-6 fw-bold text-success mb-0">${escapeHtml(formatCropName(res.recommended_crop))}</h3>
          </div>
          <span class="as-badge-soft fs-6 px-3 py-2">${res.confidence}% match</span>
        </div>
        <div class="small text-muted mb-3">
          Predicted by <strong>${escapeHtml(res.model_name)}</strong> (${res.model_accuracy}% test accuracy)
        </div>
        <h4 class="h6 fw-bold mb-2">Top Candidate Probabilities</h4>
        ${bars}
        ${guideLink}`;

      showToast(`Recommended crop: ${formatCropName(res.recommended_crop)}`);
      await loadHistory();
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
      btn.innerHTML = `<i class="bi bi-cpu me-1"></i>Recommend Best Crop`;
    }
  });

  await Promise.all([loadModelInfo(), loadHistory()]);
})();
