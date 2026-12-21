/**
 * Module 8: AI Farming Assistant controller
 */

(async function () {
  if (!AgriAPI.requireAuth()) return;
  renderAppLayout(
    "AI Farming Assistant",
    "Offline TF-IDF knowledge search + optional live Gemini/OpenAI chat",
    "assistant.html"
  );

  const chatWindow = document.getElementById("ai-chat-window");
  const input = document.getElementById("ai-input");
  const form = document.getElementById("ai-chat-form");
  const errBox = document.getElementById("ai-error");
  const banner = document.getElementById("ai-status-banner");

  function showError(msg) {
    errBox.textContent = msg;
    errBox.classList.remove("d-none");
  }
  function clearError() {
    errBox.classList.add("d-none");
    errBox.textContent = "";
  }

  function appendMessage(msg) {
    const empty = document.getElementById("ai-empty-state");
    if (empty) empty.remove();

    const div = document.createElement("div");
    div.className = `as-msg ${msg.role === "user" ? "as-msg-user" : "as-msg-assistant"}`;
    div.innerHTML = `
      <div>${escapeHtml(msg.content)}</div>
      <div class="as-msg-meta">${
        msg.role === "assistant" && msg.provider ? `${escapeHtml(msg.provider)} • ` : ""
      }${escapeHtml(formatDateTime(msg.created_at))}</div>
    `;
    chatWindow.appendChild(div);
    chatWindow.scrollTop = chatWindow.scrollHeight;
  }

  async function loadStatus() {
    try {
      const s = await AgriAPI.get("/assistant/status");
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
    try {
      const rows = await AgriAPI.get("/assistant/history");
      if (rows.length) {
        chatWindow.innerHTML = "";
        rows.forEach(appendMessage);
      }
    } catch (err) {
      showError(err.message);
    }
  }

  document.querySelectorAll(".quick-prompt").forEach((btn) => {
    btn.addEventListener("click", () => {
      input.value = btn.textContent.trim();
      input.focus();
    });
  });

  document.getElementById("ai-clear-btn").addEventListener("click", async () => {
    if (!confirm("Clear all saved chat messages?")) return;
    try {
      await AgriAPI.delete("/assistant/history");
      chatWindow.innerHTML = `
        <div class="text-center text-muted small my-auto" id="ai-empty-state">
          <i class="bi bi-robot fs-1 text-success opacity-50 d-block mb-2"></i>
          Chat cleared. Ask a new farming question below.
        </div>`;
      showToast("Conversation cleared.");
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearError();
    const message = input.value.trim();
    if (message.length < 2) {
      showError("Please enter a farming question.");
      return;
    }

    const sendBtn = document.getElementById("ai-send");
    sendBtn.disabled = true;
    input.disabled = true;
    sendBtn.innerHTML = `<span class="spinner-border spinner-border-sm"></span>`;

    try {
      const res = await AgriAPI.post("/assistant/chat", { message });
      appendMessage(res.user_message);
      appendMessage(res.assistant_message);
      input.value = "";
    } catch (err) {
      showError(err.message);
    } finally {
      sendBtn.disabled = false;
      input.disabled = false;
      sendBtn.innerHTML = `<i class="bi bi-send-fill"></i>`;
      input.focus();
    }
  });

  await Promise.all([loadStatus(), loadHistory()]);
})();
