/* Infinity — administration: accounts, providers, keys, and models. */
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
  const providerForm = document.getElementById("provider-form");
  const providerFormHeading = document.getElementById("provider-form-heading");
  const providerFormCancel = document.getElementById("provider-form-cancel");
  const modelGrid = document.getElementById("model-grid");
  const modelForm = document.getElementById("model-form");
  const modelCount = document.getElementById("model-count");
  const modelSuccess = document.getElementById("model-success");
  const modelError = document.getElementById("model-error");
  const modelFormHeading = document.getElementById("model-form-heading");
  const modelFormCancel = document.getElementById("model-form-cancel");

  const esc = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));

  const gemStyle = (item) =>
    `--gem:${esc(item?.color || "#c8dcff")};--gem-deep:${esc(item?.color_deep || item?.color || "#8fb1ff")}`;

  const PROVIDER_ICONS = {
    openai:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M12 3.5a4 4 0 0 1 3.6 5.7"/><path d="M19.8 8.2a4 4 0 0 1-2.2 6.4"/><path d="M18.6 16.9a4 4 0 0 1-6.5 2.6"/><path d="M12 20.5a4 4 0 0 1-3.6-5.7"/><path d="M4.2 15.8a4 4 0 0 1 2.2-6.4"/><path d="M5.4 7.1A4 4 0 0 1 11.9 4.5"/></svg>',
    anthropic:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 19 10.5 5h3L19 19"/><path d="M7.4 14.2h9.2"/></svg>',
    google:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor"><path d="M12 2c.7 5.2 4.8 9.3 10 10-5.2.7-9.3 4.8-10 10-.7-5.2-4.8-9.3-10-10 5.2-.7 9.3-4.8 10-10Z"/></svg>',
    deepseek:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 14.5c3-5.2 7.5-8.2 13.2-6.8 2 .5 3.8 2 4.8 4.1-2.4-.5-4 .2-5.4 1.7-2 2.1-4.6 3.4-8.2 3.4-2.1 0-3.6-.7-4.4-2.4Z"/><circle cx="16.4" cy="11.2" r=".8" fill="currentColor" stroke="none"/></svg>',
    mistral:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M4 19V6h3l5 6 5-6h3v13"/><path d="M4 11.5h3M17 11.5h3"/></svg>',
    xai:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M4 4.5 20 19.5M20 4.5 4 19.5"/><path d="M7 19.5h4"/></svg>',
    groq:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="m13.5 2-7.2 11h5L10.5 22l7.2-11h-5l.8-9Z"/></svg>',
    openrouter:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="5" cy="12" r="2"/><circle cx="19" cy="6" r="2"/><circle cx="19" cy="18" r="2"/><path d="M7 12h4l6-5M11 12l6 5"/></svg>',
    together:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="9" cy="12" r="6"/><circle cx="15" cy="12" r="6"/></svg>',
    ollama:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M7 20v-6c-1.8-1.2-2.2-4.7-.4-7.4L8 4.5l1.3 3.3c1.7-.7 3.7-.7 5.4 0L16 4.5l1.4 2.1c1.8 2.7 1.4 6.2-.4 7.4v6"/><path d="M9 13.5h.1M15 13.5h.1"/></svg>',
    cohere:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5h6v14H5M13 5h6M13 12h6M13 19h6"/></svg>',
    perplexity:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v18M5 8 12 3l7 5M5 8v9l7 4 7-4V8M5 8l7 4 7-4"/></svg>',
    azure:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M13 3 4 20h7l2-5 7-3-7-9Z"/><path d="m11 15 2 5 7-3"/></svg>',
    bedrock:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 13 9 5 9-5M3 17l9 5 9-5"/></svg>',
    qwen:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M12 3a9 9 0 1 0 9 9"/><path d="M12 7a5 5 0 1 0 5 5M12 12h9"/></svg>',
    moonshot:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M19 15.5A8 8 0 0 1 8.5 5a8 8 0 1 0 10.5 10.5Z"/></svg>',
    zhipu:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Z"/><path d="M8 9.5h8M8 14.5h8M12 3v18"/></svg>',
    meta:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M3 12c0-4 2.2-6.5 5-6.5 3.6 0 5.2 13 8.8 13 2.8 0 5-2.5 5-6.5s-2.2-6.5-5-6.5C13.2 5.5 11.6 18.5 8 18.5 5.2 18.5 3 16 3 12Z"/></svg>',
    generic:
      '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2.5v3.5M15 2.5v3.5M9 18v3.5M15 18v3.5M2.5 9H6M2.5 15H6M18 9h3.5M18 15h3.5"/></svg>',
  };
  const LENS_LABELS = {
    strategy: "Incident command",
    ir: "Containment & response",
    osint: "OSINT & exposure",
    code: "Code & exploit analysis",
    network: "Network forensics",
    adversary: "Adversary tradecraft",
    privacy: "Privacy & evidence",
  };
  let modelsPayload = { models: [], providers: [] };
  let providersPayload = { providers: [], protocols: [], icons: [] };

  function providerIcon(providerId) {
    const key = String(providerId || "generic").toLowerCase();
    return `<span class="model-glyph provider-${esc(key)}">${PROVIDER_ICONS[key] || PROVIDER_ICONS.generic}</span>`;
  }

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

  function modelFail(message) {
    modelSuccess.hidden = true;
    modelError.textContent = message;
    modelError.hidden = false;
  }

  function modelOk(message) {
    modelError.hidden = true;
    modelSuccess.textContent = message;
    modelSuccess.hidden = false;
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

  function gemChip(gem, providerId) {
    return `<span class="provider-gem" style="${gemStyle(gem)}"><span class="mini-gem">${providerIcon(providerId)}</span>${esc(gem.name)}</span>`;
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
    const usedBy = (provider.used_by || []).map((gem) => gemChip(gem, provider.id)).join("");
    const providerActions = provider.builtin
      ? `<span class="model-builtin-note">Built-in provider</span>`
      : `<div class="provider-actions">
          <button class="btn btn-ghost btn-tiny" type="button" data-provider-edit="${esc(provider.id)}">Edit provider</button>
          ${provider.can_delete ? `<button class="btn btn-ghost btn-tiny" type="button" data-provider-delete="${esc(provider.id)}">Remove provider</button>` : ""}
        </div>`;
    return `<article class="provider-card" data-provider="${esc(provider.id)}">
      <div class="provider-head">
        <div class="provider-title"><span class="provider-icon-small">${providerIcon(provider.icon || provider.id)}</span><div><h3>${esc(provider.label)}</h3><code>${esc(provider.key_env)}</code></div></div>
        ${statusBadge}
      </div>
      <div class="provider-used"><span class="provider-used-label">Used by</span>${usedBy}</div>
      <p class="provider-endpoint"><b>Official API · ${esc(provider.protocol || "openai")}</b><code>${esc(provider.official_base_url)}</code></p>
      ${provider.fallback_target ? `<p class="provider-extra">Also powers automatic fallback for models whose official key is missing.</p>` : ""}
      <form class="provider-form" data-provider-form="${esc(provider.id)}">
        <input type="text" name="username" value="${esc(provider.id)}" autocomplete="username" hidden />
        <label class="sr-only" for="provider-key-${esc(provider.id)}">New ${esc(provider.label)} API key</label>
        <input class="input provider-input" id="provider-key-${esc(provider.id)}" name="key" type="password" autocomplete="new-password" spellcheck="false" placeholder="${esc(placeholder)}" ${disabled} />
        <button class="btn btn-ghost btn-tiny" type="submit" ${disabled}>Save key</button>
      </form>
      ${provider.can_clear ? `<button class="provider-clear" type="button" data-provider-clear="${esc(provider.id)}">Remove saved key</button>` : ""}
      ${providerActions}
      <p class="provider-hint">${provider.source === "environment" ? "An environment variable supplies this key. It takes precedence over any saved key." : "Saved keys stay on this server, are never shown again, and never override an environment variable."}</p>
    </article>`;
  }

  function renderProviders(payload) {
    providersPayload = { ...providersPayload, ...payload };
    const fallback = payload.fallback || {};
    if (fallbackBadge) {
      fallbackBadge.textContent = fallback.enabled
        ? `${fallback.provider_label} fallback · ${fallback.configured ? "ready" : "key missing"}`
        : "Fallback off";
      fallbackBadge.className = `badge ${fallback.enabled && fallback.configured ? "badge-fallback" : ""}`;
    }
    providerGrid.innerHTML = (payload.providers || []).map(providerCard).join("");
    const iconSelect = document.getElementById("provider-icon");
    if (iconSelect && (payload.icons || []).length) {
      const current = iconSelect.value;
      iconSelect.innerHTML = payload.icons
        .map((icon) => `<option value="${esc(icon)}">${esc(icon)}</option>`)
        .join("");
      if (payload.icons.includes(current)) iconSelect.value = current;
    }
    ensureModelSelects({ providers: payload.providers || [] });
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

  function resetProviderForm() {
    if (!providerForm) return;
    providerForm.reset();
    delete providerForm.dataset.editing;
    const idInput = document.getElementById("provider-id");
    if (idInput) idInput.disabled = false;
    if (providerFormHeading) providerFormHeading.textContent = "Add a provider";
    const submit = document.getElementById("provider-submit");
    if (submit) submit.textContent = "Add provider";
    if (providerFormCancel) providerFormCancel.hidden = true;
  }

  function editProvider(providerId) {
    const provider = (providersPayload.providers || []).find((item) => item.id === providerId);
    if (!provider || !providerForm) return;
    providerForm.dataset.editing = provider.id;
    providerForm.elements.label.value = provider.label || "";
    const idInput = document.getElementById("provider-id");
    idInput.value = provider.id || "";
    idInput.disabled = true;
    providerForm.elements.protocol.value = provider.protocol || "openai";
    providerForm.elements.base_url.value = provider.official_base_url || "";
    providerForm.elements.key_env.value = provider.key_env || "";
    providerForm.elements.icon.value = provider.icon || "generic";
    if (providerFormHeading) providerFormHeading.textContent = `Edit ${provider.label}`;
    const submit = document.getElementById("provider-submit");
    if (submit) submit.textContent = "Save provider";
    if (providerFormCancel) providerFormCancel.hidden = false;
    providerForm.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  if (providerForm) {
    providerForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const elements = providerForm.elements;
      const payload = {
        label: elements.label.value.trim(),
        id: elements.id.value.trim(),
        protocol: elements.protocol.value,
        base_url: elements.base_url.value.trim(),
        key_env: elements.key_env.value.trim(),
        icon: elements.icon.value || "generic",
      };
      if (payload.label.length < 2 || !payload.base_url) {
        providerFail("A provider name and base URL are required.");
        return;
      }
      const editing = providerForm.dataset.editing;
      const submit = document.getElementById("provider-submit");
      if (submit) submit.disabled = true;
      try {
        const result = await adminFetch(
          editing ? `api/admin/providers/${encodeURIComponent(editing)}/config` : "api/admin/providers",
          {
            method: editing ? "PUT" : "POST",
            body: JSON.stringify(payload),
          },
        );
        renderProviders(result);
        providerOk(editing ? `${payload.label} updated.` : `${payload.label} added. Add a model from it below.`);
        resetProviderForm();
        const models = await adminFetch("api/admin/models");
        renderModels(models);
      } catch (error) {
        providerFail(error.message || "Could not save the provider.");
      } finally {
        if (submit) submit.disabled = false;
      }
    });
  }

  if (providerFormCancel) {
    providerFormCancel.addEventListener("click", () => {
      resetProviderForm();
      providerError.hidden = true;
      providerSuccess.hidden = true;
    });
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
    const button = event.target instanceof Element
      ? event.target.closest("[data-provider-clear],[data-provider-edit],[data-provider-delete]")
      : null;
    if (!button) return;
    if (button.dataset.providerEdit) {
      editProvider(button.dataset.providerEdit);
      return;
    }
    if (button.dataset.providerDelete) {
      button.disabled = true;
      try {
        const payload = await adminFetch(`api/admin/providers/${encodeURIComponent(button.dataset.providerDelete)}/config`, {
          method: "DELETE",
        });
        renderProviders(payload);
        providerOk(`${button.dataset.providerDelete} provider removed.`);
        renderModels(await adminFetch("api/admin/models"));
      } catch (error) {
        providerFail(error.message || "Could not remove the provider.");
        button.disabled = false;
      }
      return;
    }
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

  function modelChip(providerId) {
    return providerIcon(providerId);
  }

  function modelCard(item) {
    const badges = `<span class="badge ${item.official_configured ? "badge-mode-live" : item.live_ready ? "badge-fallback" : ""}">${item.official_configured ? "Official live" : item.live_ready ? "Fallback live" : "Drill"}</span>`;
    const actions = item.builtin
      ? `<span class="model-builtin-note">Built-in · override with <code>GEMS_${esc(String(item.id).toUpperCase())}_MODEL</code></span>`
      : `<button class="btn btn-ghost btn-tiny" type="button" data-model-edit="${esc(item.id)}">Edit</button><button class="btn btn-ghost btn-tiny" type="button" data-model-delete="${esc(item.id)}">Remove</button>`;
    return `<article class="model-admin-card" data-model-card="${esc(item.id)}">
      <div class="model-admin-head">
        <span class="model-admin-icon">${modelChip(item.provider_icon || item.provider)}</span>
        <div>
          <h3>${esc(item.name)}</h3>
          <p>${esc(item.provider_label)} · <code>${esc(item.model)}</code></p>
        </div>
        ${badges}
      </div>
      <p class="model-admin-lens"><b>${esc(LENS_LABELS[item.lens] || item.lens)}</b> · ${esc(item.role)}</p>
      <div class="model-admin-actions">${actions}</div>
    </article>`;
  }

  function ensureModelSelects(payload) {
    const providerSelect = document.getElementById("model-provider");
    if (providerSelect && payload.providers) {
      const current = providerSelect.value;
      providerSelect.innerHTML = (payload.providers || [])
        .map((provider) => `<option value="${esc(provider.id)}">${esc(provider.label)}</option>`)
        .join("");
      if (current && (payload.providers || []).some((provider) => provider.id === current)) {
        providerSelect.value = current;
      }
    }
    const lensSelect = document.getElementById("model-lens");
    if (lensSelect && !lensSelect.options.length) {
      lensSelect.innerHTML = Object.entries(LENS_LABELS)
        .map(([id, label]) => `<option value="${esc(id)}">${esc(label)}</option>`)
        .join("");
    }
  }

  function renderModels(payload) {
    modelsPayload = payload;
    ensureModelSelects(payload);
    const models = payload.models || [];
    if (modelCount) {
      modelCount.textContent = `${payload.custom_count || 0} custom · ${payload.builtin_count || 0} built-in`;
    }
    modelGrid.innerHTML = models.map(modelCard).join("");
  }

  async function loadModels() {
    try {
      const payload = await adminFetch("api/admin/models");
      renderModels(payload);
    } catch (error) {
      modelFail(error.message || "Could not load council models.");
    }
  }

  function resetModelForm() {
    if (!modelForm) return;
    modelForm.reset();
    delete modelForm.dataset.editing;
    if (modelFormHeading) modelFormHeading.textContent = "New council expert";
    const submit = document.getElementById("model-submit");
    if (submit) submit.textContent = "Add model";
    if (modelFormCancel) modelFormCancel.hidden = true;
  }

  function editModel(modelId) {
    const item = (modelsPayload.models || []).find((model) => model.id === modelId);
    if (!item || !modelForm) return;
    modelForm.dataset.editing = item.id;
    modelForm.elements.name.value = item.name || "";
    modelForm.elements.provider.value = item.provider || "";
    modelForm.elements.model.value = item.model || "";
    modelForm.elements.lens.value = item.lens || "strategy";
    modelForm.elements.role.value = item.role || "";
    modelForm.elements.general_role.value = item.general_role || "";
    modelForm.elements.specialty.value = item.specialty || "";
    modelForm.elements.tagline.value = item.tagline || "";
    if (modelFormHeading) modelFormHeading.textContent = `Edit ${item.name}`;
    const submit = document.getElementById("model-submit");
    if (submit) submit.textContent = "Save model";
    if (modelFormCancel) modelFormCancel.hidden = false;
    modelForm.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  modelGrid.addEventListener("click", async (event) => {
    const target = event.target instanceof Element ? event.target.closest("[data-model-edit],[data-model-delete]") : null;
    if (!target) return;
    if (target.dataset.modelEdit) {
      editModel(target.dataset.modelEdit);
      return;
    }
    const modelId = target.dataset.modelDelete;
    target.disabled = true;
    try {
      const payload = await adminFetch(`api/admin/models/${encodeURIComponent(modelId)}`, { method: "DELETE" });
      renderModels(payload);
      resetModelForm();
      modelOk(`${modelId} removed from the council.`);
    } catch (error) {
      modelFail(error.message || "Could not remove the model.");
      target.disabled = false;
    }
  });

  modelForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const elements = modelForm.elements;
    const payload = {
      name: elements.name.value.trim(),
      provider: elements.provider.value,
      model: elements.model.value.trim(),
      lens: elements.lens.value,
      role: elements.role.value.trim(),
      general_role: elements.general_role.value.trim(),
      specialty: elements.specialty.value.trim(),
      tagline: elements.tagline.value.trim(),
    };
    if (payload.name.length < 2 || !payload.model) {
      modelFail("A display name and a model id are required.");
      return;
    }
    const editing = modelForm.dataset.editing;
    const submit = document.getElementById("model-submit");
    if (submit) submit.disabled = true;
    try {
      const result = await adminFetch(
        editing ? `api/admin/models/${encodeURIComponent(editing)}` : "api/admin/models",
        {
          method: editing ? "PUT" : "POST",
          body: JSON.stringify(payload),
        },
      );
      renderModels(result);
      modelOk(editing ? `${payload.name} updated.` : `${payload.name} added to the council.`);
      resetModelForm();
    } catch (error) {
      modelFail(error.message || "Could not save the model.");
    } finally {
      if (submit) submit.disabled = false;
    }
  });

  if (modelFormCancel) {
    modelFormCancel.addEventListener("click", () => {
      resetModelForm();
      modelError.hidden = true;
      modelSuccess.hidden = true;
    });
  }

  loadAccounts();
  loadProviders();
  loadModels();
})();
