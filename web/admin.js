/* Gems of Destiny — administration: accounts and live provider keys. */
(() => {
  "use strict";

  const accountsBody = document.getElementById("admin-accounts");
  const meta = document.getElementById("admin-meta");
  const errorNode = document.getElementById("admin-error");
  const providerGrid = document.getElementById("provider-grid");
  const providerNote = document.getElementById("provider-note");
  const providerSuccess = document.getElementById("provider-success");
  const providerError = document.getElementById("provider-error");
  const fallbackBadge = document.getElementById("fallback-badge");

  const esc = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));

  const gemStyle = (item) =>
    `--gem:${esc(item?.color || "#c8dcff")};--gem-deep:${esc(item?.color_deep || item?.color || "#8fb1ff")}`;

  function fail(message) {
    errorNode.textContent = message;
    errorNode.hidden = false;
  }

  function providerFail(message) {
    providerSuccess.hidden = true;
    providerError.textContent = message;
    providerError.hidden = false;
  }

  function providerOk(message) {
    providerError.hidden = true;
    providerSuccess.textContent = message;
    providerSuccess.hidden = false;
  }

  async function adminFetch(path, options = {}) {
    const headers = { Accept: "application/json" };
    if (options.body) headers["Content-Type"] = "application/json";
    const response = await fetch(path, {
      ...options,
      credentials: "same-origin",
      headers,
    });
    if (response.status === 401 || response.status === 403) {
      window.location.replace("./");
      throw new Error("Administrator access is required.");
    }
    let payload = null;
    try {
      payload = await response.json();
    } catch (_error) {
      payload = null;
    }
    if (!response.ok) {
      const detail = payload?.detail;
      throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status}).`);
    }
    return payload;
  }

  async function loadAccounts() {
    try {
      const payload = await adminFetch("api/admin/accounts");
      const accounts = Array.isArray(payload.accounts) ? payload.accounts : [];
      accountsBody.innerHTML = accounts
        .map(
          (account) => `<tr>
            <td><strong>${esc(account.username)}</strong></td>
            <td><span class="badge">${esc(account.role)}</span></td>
            <td>${account.role === "admin" ? "Full council access and administration" : "Council access"}</td>
          </tr>`,
        )
        .join("");
      meta.innerHTML = `
        <span class="badge">Signed in as ${esc(payload.session?.username || "")}</span>
        <span class="badge">Session lifetime ${esc(payload.session_ttl_hours)} h</span>
        <span class="badge">${accounts.length} account${accounts.length === 1 ? "" : "s"}</span>`;
      if (payload.auth_disabled) {
        fail("Authentication is currently disabled by GEMS_AUTH_DISABLED. Do not use this in production.");
      }
    } catch (error) {
      fail(error.message || "Could not load accounts.");
    }
  }

  function gemChip(gem) {
    return `<span class="provider-gem" style="${gemStyle(gem)}"><span class="mini-gem" aria-hidden="true"><span class="gem-facet"></span></span>${esc(gem.name)}</span>`;
  }

  function providerCard(provider) {
    const sourceLabel =
      provider.source === "environment" ? "Environment" : provider.source === "stored" ? "Saved" : "Not set";
    const statusBadge = provider.configured
      ? `<span class="badge ${provider.source === "environment" ? "badge-mode-hybrid" : "badge-mode-demo"}">${esc(sourceLabel)}${provider.last4 ? ` ····${esc(provider.last4)}` : ""}</span>`
      : `<span class="badge">Not set</span>`;
    const disabled = provider.source === "environment" ? "disabled" : "";
    const placeholder =
      provider.source === "environment"
        ? "Provided by environment — takes precedence"
        : `Paste ${provider.label} API key`;
    const usedBy = (provider.used_by || []).map(gemChip).join("");
    return `<article class="provider-card" data-provider="${esc(provider.id)}">
      <div class="provider-head">
        <div><h3>${esc(provider.label)}</h3><code>${esc(provider.key_env)}</code></div>
        ${statusBadge}
      </div>
      <div class="provider-used"><span class="provider-used-label">Used by</span>${usedBy}</div>
      <p class="provider-endpoint"><b>Official API</b><code>${esc(provider.official_base_url)}</code></p>
      ${provider.fallback_target ? `<p class="provider-extra">Also powers automatic fallback for gems whose official key is missing.</p>` : ""}
      <form class="provider-form" data-provider-form="${esc(provider.id)}">
        <input type="text" name="username" value="${esc(provider.id)}" autocomplete="username" hidden />
        <label class="sr-only" for="provider-key-${esc(provider.id)}">New ${esc(provider.label)} API key</label>
        <input class="input provider-input" id="provider-key-${esc(provider.id)}" name="key" type="password" autocomplete="new-password" spellcheck="false" placeholder="${esc(placeholder)}" ${disabled} />
        <button class="btn btn-ghost btn-tiny" type="submit" ${disabled}>Save key</button>
      </form>
      ${provider.can_clear ? `<button class="provider-clear" type="button" data-provider-clear="${esc(provider.id)}">Remove saved key</button>` : ""}
      <p class="provider-hint">${provider.source === "environment" ? "An environment variable supplies this key. It takes precedence over any saved key." : "Saved keys stay on this server, are never shown again, and never override an environment variable."}</p>
    </article>`;
  }

  function renderProviders(payload) {
    const fallback = payload.fallback || {};
    if (fallbackBadge) {
      fallbackBadge.textContent = fallback.enabled
        ? `${fallback.provider_label} fallback · ${fallback.configured ? "ready" : "key missing"}`
        : "Fallback off";
      fallbackBadge.className = `badge ${fallback.enabled && fallback.configured ? "badge-fallback" : ""}`;
    }
    providerGrid.innerHTML = (payload.providers || []).map(providerCard).join("");
    if (fallback.enabled) {
      providerNote.textContent =
        `Fallback route: ${fallback.provider_label} · ${fallback.model} · ` +
        (fallback.configured
          ? `ready via ${fallback.source === "environment" ? "environment" : "saved"} key.`
          : `${fallback.key_env} is not set.`);
    } else {
      providerNote.textContent = "Fallback is disabled by GEMS_FALLBACK_PROVIDER.";
    }
  }

  async function loadProviders() {
    try {
      const payload = await adminFetch("api/admin/providers");
      renderProviders(payload);
    } catch (error) {
      providerFail(error.message || "Could not load provider keys.");
    }
  }

  providerGrid.addEventListener("submit", async (event) => {
    const form = event.target instanceof HTMLFormElement ? event.target.closest("[data-provider-form]") : null;
    if (!form) return;
    event.preventDefault();
    const providerId = form.dataset.providerForm;
    const input = form.elements.key;
    const key = String(input?.value || "").trim();
    if (key.length < 8) {
      providerFail("Enter an API key of at least 8 characters.");
      input?.focus();
      return;
    }
    const button = form.querySelector('button[type="submit"]');
    if (button) button.disabled = true;
    try {
      const payload = await adminFetch(`api/admin/providers/${encodeURIComponent(providerId)}`, {
        method: "PUT",
        body: JSON.stringify({ key }),
      });
      renderProviders(payload);
      providerOk(`${providerId} key saved. It will be used on the next council run.`);
    } catch (error) {
      providerFail(error.message || "Could not save the provider key.");
      if (button) button.disabled = false;
    }
  });

  providerGrid.addEventListener("click", async (event) => {
    const button = event.target instanceof Element ? event.target.closest("[data-provider-clear]") : null;
    if (!button) return;
    const providerId = button.dataset.providerClear;
    button.disabled = true;
    try {
      const payload = await adminFetch(`api/admin/providers/${encodeURIComponent(providerId)}`, {
        method: "DELETE",
      });
      renderProviders(payload);
      providerOk(`Saved ${providerId} key removed.`);
    } catch (error) {
      providerFail(error.message || "Could not remove the saved key.");
      button.disabled = false;
    }
  });

  loadAccounts();
  loadProviders();
})();
