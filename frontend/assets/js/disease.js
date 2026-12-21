/**
 * Module 7: Plant Disease Detection controller
 */

(async function () {
  if (!AgriAPI.requireAuth()) return;
  renderAppLayout(
    "Plant Disease Detection",
    "Local PlantVillage ML classifier (offline) + optional Gemini/OpenAI Vision",
    "disease-detection.html"
  );

  const dropzone = document.getElementById("disease-dropzone");
  const fileInput = document.getElementById("disease-file");
  const preview = document.getElementById("disease-preview");
  const promptBox = document.getElementById("dropzone-prompt");
  const errBox = document.getElementById("disease-error");
  const banner = document.getElementById("disease-status-banner");
  let selectedFile = null;

  function showError(msg) {
    errBox.textContent = msg;
    errBox.classList.remove("d-none");
  }
  function clearError() {
    errBox.classList.add("d-none");
    errBox.textContent = "";
  }

  function handleFile(file) {
    if (!file) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      showError("Please choose a JPG, PNG, or WebP image file.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      showError("Image exceeds the 5 MB upload limit.");
      return;
    }
    clearError();
    selectedFile = file;
    const reader = new FileReader();
    reader.onload = (ev) => {
      preview.src = ev.target.result;
      preview.classList.remove("d-none");
      promptBox.classList.add("d-none");
    };
    reader.readAsDataURL(file);
  }

  dropzone.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", () => handleFile(fileInput.files[0]));
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    handleFile(e.dataTransfer.files[0]);
  });

  function renderList(title, items) {
    if (!items || !items.length) return "";
    return `
      <div class="mb-3">
        <h6 class="fw-bold text-success small text-uppercase mb-1">${escapeHtml(title)}</h6>
        <ul class="small mb-0 ps-3">${items.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
      </div>`;
  }

  function renderResult(res) {
    document.getElementById("disease-placeholder").classList.add("d-none");
    const out = document.getElementById("disease-result");
    out.classList.remove("d-none");

    const badgeClass = res.is_healthy
      ? "text-bg-success"
      : res.severity === "High"
      ? "text-bg-danger"
      : res.severity === "Moderate"
      ? "text-bg-warning"
      : "text-bg-secondary";

    out.innerHTML = `
      <div class="d-flex justify-content-between align-items-start gap-2 mb-3">
        <div>
          <div class="small text-muted">Detected Condition</div>
          <h3 class="h5 fw-bold mb-0">${escapeHtml(res.condition_name)}</h3>
        </div>
        <span class="badge ${badgeClass}">Severity: ${escapeHtml(res.severity)}</span>
      </div>
      <div class="small text-muted mb-3">
        Provider: <strong>${escapeHtml(res.provider)}</strong> &bull; Confidence: ${escapeHtml(res.confidence_note)}
      </div>
      ${renderList("Observed Symptoms", res.observed_symptoms)}
      ${renderList("Likely Causes", res.likely_causes)}
      ${renderList("Recommended Treatment Steps", res.treatment_steps)}
      ${renderList("Prevention Tips", res.prevention_tips)}
      <div class="alert alert-light border small text-muted mb-0">
        <i class="bi bi-info-circle me-1"></i>${escapeHtml(res.disclaimer)}
      </div>`;
  }

  async function loadStatus() {
    try {
      const s = await AgriAPI.get("/disease/status");
      banner.classList.remove("d-none");
      if (s.configured) {
        banner.className = "alert alert-success small";
        banner.innerHTML = `<i class="bi bi-check-circle-fill me-1"></i>Connected to <strong>${escapeHtml(s.provider)}</strong> (${escapeHtml(s.model)}).`;
      } else {
        banner.className = "alert alert-warning small";
        banner.innerHTML = `<i class="bi bi-exclamation-triangle-fill me-1"></i><strong>API Key Required:</strong> ${escapeHtml(s.message)}`;
      }
    } catch (err) {
      banner.classList.remove("d-none");
      banner.className = "alert alert-danger small";
      banner.textContent = err.message;
    }
  }

  async function loadHistory() {
    const host = document.getElementById("disease-history");
    try {
      const rows = await AgriAPI.get("/disease/history");
      if (!rows.length) {
        host.innerHTML = `<div class="text-center py-3 text-muted">No disease checks saved yet.</div>`;
        return;
      }
      host.innerHTML = `
        <div class="table-responsive">
          <table class="table table-sm table-hover align-middle mb-0">
            <thead class="table-light">
              <tr><th>Condition</th><th>Crop</th><th>Severity</th><th>File</th><th>Date</th></tr>
            </thead>
            <tbody>
              ${rows
                .map(
                  (r) => `
                <tr style="cursor:pointer" data-check-id="${r.id}">
                  <td class="fw-semibold text-success">${escapeHtml(r.condition_name)}</td>
                  <td>${escapeHtml(r.crop_name || "—")}</td>
                  <td><span class="as-badge-soft">${escapeHtml(r.severity)}</span></td>
                  <td class="text-muted">${escapeHtml(r.image_filename)}</td>
                  <td class="text-muted">${escapeHtml(formatDateTime(r.created_at))}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>`;

      host.querySelectorAll("[data-check-id]").forEach((tr) => {
        tr.addEventListener("click", async () => {
          try {
            const detail = await AgriAPI.get(`/disease/history/${tr.dataset.checkId}`);
            renderResult(detail);
            window.scrollTo({ top: 0, behavior: "smooth" });
          } catch (err) {
            showToast(err.message, "danger");
          }
        });
      });
    } catch (err) {
      host.textContent = err.message;
    }
  }

  document.getElementById("disease-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    clearError();
    if (!selectedFile) {
      showError("Please select a plant leaf image first.");
      return;
    }
    const fd = new FormData();
    fd.append("image", selectedFile);
    const crop = document.getElementById("disease-crop").value.trim();
    const notes = document.getElementById("disease-notes").value.trim();
    if (crop) fd.append("crop_name", crop);
    if (notes) fd.append("notes", notes);

    const btn = document.getElementById("disease-submit");
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Analyzing Leaf...`;

    try {
      const res = await AgriAPI.post("/disease/analyze", fd);
      renderResult(res);
      showToast("Plant image analysis complete.");
      await loadHistory();
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
      btn.innerHTML = `<i class="bi bi-search-heart me-1"></i>Analyze Plant Leaf`;
    }
  });

  await Promise.all([loadStatus(), loadHistory()]);
})();
