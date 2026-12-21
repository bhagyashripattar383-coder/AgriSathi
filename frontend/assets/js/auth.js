/**
 * Module 1: Farmer Login & Registration client logic
 */

(function () {
  const alertBox = document.getElementById("auth-alert");

  function showError(msg) {
    if (!alertBox) return;
    alertBox.textContent = msg;
    alertBox.classList.remove("d-none");
  }

  function clearError() {
    if (!alertBox) return;
    alertBox.classList.add("d-none");
    alertBox.textContent = "";
  }

  // Redirect already-logged-in farmers straight to dashboard
  if (AgriAPI.isAuthenticated()) {
    window.location.href = "dashboard.html";
    return;
  }

  // Password visibility toggle on login
  const toggleBtn = document.getElementById("toggle-login-pw");
  const loginPw = document.getElementById("login-password");
  toggleBtn?.addEventListener("click", () => {
    const isHidden = loginPw.type === "password";
    loginPw.type = isHidden ? "text" : "password";
    toggleBtn.innerHTML = isHidden ? '<i class="bi bi-eye-slash"></i>' : '<i class="bi bi-eye"></i>';
  });

  // Login form
  const loginForm = document.getElementById("login-form");
  loginForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearError();
    const email = document.getElementById("login-email").value.trim();
    const password = document.getElementById("login-password").value;

    if (!email || !password) {
      showError("Please enter both email address and password.");
      return;
    }

    const btn = document.getElementById("login-submit");
    btn.disabled = true;
    btn.querySelector(".btn-label").textContent = "Signing in...";

    try {
      const res = await AgriAPI.post("/auth/login", { email, password }, { skipAuthRedirect: true });
      AgriAPI.setSession(res.access_token, res.farmer);
      window.location.href = "dashboard.html";
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
      btn.querySelector(".btn-label").textContent = "Sign In to Dashboard";
    }
  });

  // Register form
  const regForm = document.getElementById("register-form");
  regForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearError();

    const full_name = document.getElementById("reg-name").value.trim();
    const email = document.getElementById("reg-email").value.trim();
    const phone = document.getElementById("reg-phone").value.trim() || null;
    const password = document.getElementById("reg-password").value;
    const confirm = document.getElementById("reg-confirm").value;
    const state = document.getElementById("reg-state").value.trim() || null;
    const district = document.getElementById("reg-district").value.trim() || null;
    const village = document.getElementById("reg-village").value.trim() || null;
    const sizeVal = document.getElementById("reg-size").value;
    const farm_size_acres = sizeVal !== "" ? parseFloat(sizeVal) : null;
    const primary_soil_type = document.getElementById("reg-soil").value || null;

    if (full_name.length < 2) {
      showError("Please enter your full name (at least 2 characters).");
      return;
    }
    if (!email || !email.includes("@")) {
      showError("Please enter a valid email address.");
      return;
    }
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      showError("Password must be at least 8 characters and include both a letter and a number.");
      return;
    }
    if (password !== confirm) {
      showError("Passwords do not match.");
      return;
    }

    const btn = document.getElementById("register-submit");
    btn.disabled = true;
    btn.querySelector(".btn-label").textContent = "Creating account...";

    try {
      const res = await AgriAPI.post(
        "/auth/register",
        {
          full_name,
          email,
          phone,
          password,
          state,
          district,
          village,
          farm_size_acres,
          primary_soil_type,
        },
        { skipAuthRedirect: true }
      );
      AgriAPI.setSession(res.access_token, res.farmer);
      window.location.href = "dashboard.html";
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
      btn.querySelector(".btn-label").textContent = "Register & Go to Dashboard";
    }
  });
})();
