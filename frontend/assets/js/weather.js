/**
 * Module 6: Live Weather Information controller
 */

(async function () {
  renderAppLayout(
    "Live Weather Information",
    "Real-time conditions, 7-day forecast & weather-aware field advisories",
    "weather.html"
  );

  const form = document.getElementById("weather-form");
  const cityInput = document.getElementById("wx-city");
  const errBox = document.getElementById("wx-error");
  const placeholder = document.getElementById("wx-placeholder");
  const results = document.getElementById("wx-results");

  function showError(msg) {
    errBox.textContent = msg;
    errBox.classList.remove("d-none");
  }
  function clearError() {
    errBox.classList.add("d-none");
    errBox.textContent = "";
  }

  function renderWeather(data) {
    placeholder.classList.add("d-none");
    results.classList.remove("d-none");

    document.getElementById("wx-provider").textContent = data.provider;
    const placeParts = [data.location_name, data.region, data.country].filter(Boolean);
    document.getElementById("wx-location").textContent = placeParts.join(", ");
    document.getElementById("wx-meta").textContent = `Lat ${data.latitude}, Lon ${data.longitude} • Observed: ${data.observed_at}`;
    document.getElementById("wx-temp").textContent = `${data.temperature_c}°C`;
    document.getElementById("wx-cond").textContent = data.condition;
    document.getElementById("wx-feels").textContent = data.feels_like_c != null ? `${data.feels_like_c}°C` : "—";
    document.getElementById("wx-humidity").textContent = `${data.humidity_pct}%`;
    document.getElementById("wx-rain").textContent = `${data.precipitation_mm} mm`;
    document.getElementById("wx-wind").textContent = `${data.wind_speed_kmh} km/h`;

    document.getElementById("wx-advisories").innerHTML = (data.farming_advisories || [])
      .map((tip) => `<li class="mb-2">${escapeHtml(tip)}</li>`)
      .join("");

    document.getElementById("wx-forecast").innerHTML = (data.forecast || [])
      .map((day) => {
        const dt = new Date(`${day.date}T00:00:00`);
        const label = Number.isNaN(dt.getTime())
          ? day.date
          : dt.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
        return `
          <div class="col-6 col-md-4 col-lg">
            <div class="as-forecast-tile">
              <div class="small fw-bold text-success mb-1">${escapeHtml(label)}</div>
              <div class="small text-muted mb-2" style="min-height:2.2em;">${escapeHtml(day.condition)}</div>
              <div class="fw-bold">${day.temp_max_c}° <span class="text-muted fw-normal">/ ${day.temp_min_c}°</span></div>
              <div class="small text-muted mt-1">
                <i class="bi bi-droplet text-primary"></i> ${day.precipitation_mm} mm
                ${day.precipitation_prob != null ? `(${day.precipitation_prob}%)` : ""}
              </div>
            </div>
          </div>`;
      })
      .join("");
  }

  async function fetchWeather(queryString) {
    clearError();
    const btn = document.getElementById("wx-submit");
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Loading...`;
    try {
      const data = await AgriAPI.get(`/weather?${queryString}`);
      renderWeather(data);
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
      btn.innerHTML = `<i class="bi bi-search me-1"></i>Get Live Weather`;
    }
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const city = cityInput.value.trim();
    if (!city) {
      showError("Please enter a city or district name.");
      return;
    }
    await fetchWeather(`city=${encodeURIComponent(city)}`);
  });

  document.getElementById("wx-gps").addEventListener("click", () => {
    if (!navigator.geolocation) {
      showError("Geolocation is not supported by your browser.");
      return;
    }
    clearError();
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        await fetchWeather(`lat=${pos.coords.latitude}&lon=${pos.coords.longitude}`);
      },
      () => {
        showError("Location permission denied. Please enter your city or district name instead.");
      }
    );
  });

  // Auto-load farmer's saved district if available
  const farmer = AgriAPI.getFarmer();
  if (farmer?.district || farmer?.state) {
    const initial = farmer.district || farmer.state;
    cityInput.value = initial;
    await fetchWeather(`city=${encodeURIComponent(initial)}`);
  }
})();
