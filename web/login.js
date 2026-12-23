/* Gems of Destiny — sign-in screen. No framework, no build step. */
(() => {
  "use strict";

  const form = document.getElementById("login-form");
  const username = document.getElementById("login-username");
  const password = document.getElementById("login-password");
  const errorNode = document.getElementById("login-error");
  const submit = document.getElementById("login-submit");

  function showError(message) {
    errorNode.textContent = message;
    errorNode.hidden = false;
  }

  function clearError() {
    errorNode.hidden = true;
    errorNode.textContent = "";
  }

  async function submitLogin(event) {
    event.preventDefault();
    clearError();
    if (!username.value.trim() || !password.value) {
      showError("Enter both your username and password.");
      return;
    }
    submit.disabled = true;
    submit.querySelector("span").textContent = "Signing in…";
    try {
      const response = await fetch("api/auth/login", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ username: username.value.trim(), password: password.value }),
      });
      let payload = null;
      try {
        payload = await response.json();
      } catch (_error) {
        payload = null;
      }
      if (!response.ok) {
        const detail = payload && typeof payload.detail === "string" ? payload.detail : "";
        showError(detail || `Sign-in failed (${response.status}). Try again.`);
        password.select();
        return;
      }
      window.location.replace("./");
    } catch (_error) {
      showError("Could not reach the sign-in service. Check your connection and try again.");
    } finally {
      submit.disabled = false;
      submit.querySelector("span").textContent = "Sign in";
    }
  }

  form.addEventListener("submit", submitLogin);
})();
