/**
 * AgriSathi – Centralized Frontend API Client & Helpers
 * Handles JWT authentication, error formatting, XSS escaping, and toast alerts.
 */

const DEFAULT_API_BASE =
  window.AGRISATHI_API_BASE ||
  localStorage.getItem("agrisathi_api_base") ||
  "http://127.0.0.1:8000/api";

const TOKEN_KEY = "agrisathi_token";
const USER_KEY = "agrisathi_farmer";

const AgriAPI = {
  baseUrl: DEFAULT_API_BASE.replace(/\/+$/, ""),

  getToken() {
    return localStorage.getItem(TOKEN_KEY);
  },

  getFarmer() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  },

  setSession(token, farmer) {
    localStorage.setItem(TOKEN_KEY, token);
    if (farmer) {
      localStorage.setItem(USER_KEY, JSON.stringify(farmer));
    }
  },

  clearSession() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },

  isAuthenticated() {
    return Boolean(this.getToken());
  },

  requireAuth() {
    if (!this.isAuthenticated()) {
      window.location.href = "login.html";
      return false;
    }
    return true;
  },

  async request(path, options = {}) {
    const url = `${this.baseUrl}${path.startsWith("/") ? path : `/${path}`}`;
    const headers = new Headers(options.headers || {});
    const token = this.getToken();

    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const isFormData = options.body instanceof FormData;
    if (!isFormData && options.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    let response;
    try {
      response = await fetch(url, { ...options, headers });
    } catch {
      throw new Error(
        "Cannot connect to the AgriSathi backend server. Make sure FastAPI is running on http://127.0.0.1:8000."
      );
    }

    if (response.status === 204) {
      return null;
    }

    let data = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      data = await response.json();
    } else {
      data = await response.text();
    }

    if (response.status === 401 && !options.skipAuthRedirect) {
      this.clearSession();
      if (
        !window.location.pathname.endsWith("login.html") &&
        !window.location.pathname.endsWith("register.html") &&
        !window.location.pathname.endsWith("index.html")
      ) {
        window.location.href = "login.html";
      }
    }

    if (!response.ok) {
      const detail =
        data && typeof data === "object" && data.detail
          ? data.detail
          : `Request failed (HTTP ${response.status}).`;
      const err = new Error(detail);
      err.status = response.status;
      err.data = data;
      throw err;
    }

    return data;
  },

  get(path, opts = {}) {
    return this.request(path, { ...opts, method: "GET" });
  },

  post(path, body, opts = {}) {
    return this.request(path, {
      ...opts,
      method: "POST",
      body: body instanceof FormData ? body : JSON.stringify(body),
    });
  },

  put(path, body, opts = {}) {
    return this.request(path, {
      ...opts,
      method: "PUT",
      body: JSON.stringify(body),
    });
  },

  delete(path, opts = {}) {
    return this.request(path, { ...opts, method: "DELETE" });
  },
};

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatDateTime(isoString) {
  if (!isoString) return "—";
  try {
    const dt = new Date(isoString);
    return dt.toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return isoString;
  }
}

function formatCropName(name) {
  if (!name) return "";
  return String(name)
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function showToast(message, variant = "success") {
  let container = document.getElementById("as-toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "as-toast-container";
    container.className = "as-toast-container";
    document.body.appendChild(container);
  }

  const bgClass =
    variant === "danger"
      ? "bg-danger text-white"
      : variant === "warning"
      ? "bg-warning text-dark"
      : "bg-success text-white";

  const el = document.createElement("div");
  el.className = `toast align-items-center show border-0 shadow ${bgClass}`;
  el.setAttribute("role", "alert");
  el.innerHTML = `
    <div class="d-flex">
      <div class="toast-body fw-medium">${escapeHtml(message)}</div>
      <button type="button" class="btn-close ${variant === "warning" ? "" : "btn-close-white"} me-2 m-auto" aria-label="Close"></button>
    </div>
  `;
  el.querySelector(".btn-close").addEventListener("click", () => el.remove());
  container.appendChild(el);
  setTimeout(() => el.remove(), 4500);
}
