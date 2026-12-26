/* Infinity — a no-build, dependency-free front end. */
(() => {
  "use strict";

  /* ── constants ───────────────────────────────────────────────────────── */

  const APP_ROOT = (() => {
    const path = window.location.pathname || "/";
    if (path.endsWith("/")) return path;
    const last = path.slice(path.lastIndexOf("/") + 1);
    if (!last.includes(".")) return `${path}/`;
    return path.slice(0, path.lastIndexOf("/") + 1);
  })();
  const API_ROOT = `${APP_ROOT}api/`;

  const KIND_LABELS = {
    phishing: "Phishing / BEC",
    malware: "Malware",
    ransomware: "Ransomware",
    intrusion: "Network intrusion",
    "data-exfiltration": "Data exfiltration",
    vulnerability: "Critical vulnerability",
    "supply-chain": "Supply chain",
    insider: "Insider threat",
    ddos: "Denial of service",
    other: "Unclassified signal",
  };
  const SEVERITIES = ["low", "medium", "high", "critical"];
  const SENSITIVITIES = ["low", "medium", "high"];
  const STATUSES = ["open", "triaging", "contained", "closed"];
  const PRIORITY_LABELS = { immediate: "Immediate", high: "High", medium: "Medium", low: "Low" };
  const PHASE_CLASS = { now: "immediate", next: "high", later: "medium", consider: "low" };
  const VIEW_META = {
    overview: { eyebrow: "Command deck", title: "Overview", nav: "overview" },
    council: { eyebrow: "Council chamber", title: "Convene the council", nav: "council" },
    deliberate: { eyebrow: "Open council", title: "Bring any question", nav: "deliberate" },
    deliberation: { eyebrow: "Coalition plan", title: "Coalition plan", nav: "deliberate" },
    incidents: { eyebrow: "Incident queue", title: "Incident queue", nav: "incidents" },
    tester: { eyebrow: "Tester", title: "Review a target", nav: "tester" },
    testerRun: { eyebrow: "Tester report", title: "Review report", nav: "tester" },
    models: { eyebrow: "Council models", title: "Models", nav: "models", view: "gems" },
    gems: { eyebrow: "Council models", title: "Models", nav: "models", view: "gems" },
    run: { eyebrow: "Council record", title: "Verdict", nav: "council" },
  };

  const state = {
    booted: false,
    route: { name: "overview", id: null },
    gems: [],
    capabilityLabels: {},
    overview: null,
    incidents: [],
    runs: [],
    samples: [],
    coalitionMeta: { domains: [], intents: [], phases: {}, samples: [] },
    deliberations: [],
    coalitionRuns: [],
    testerMeta: { kinds: [], scopes: [], samples: [] },
    testerTargets: [],
    testerRuns: [],
    testerDraft: null,
    testerSubmitting: false,
    testerRun: null,
    testerRunLoading: false,
    testerRunError: null,
    user: null,
    incidentFilter: "all",
    incidentSearch: "",
    expandedIncident: null,
    councilDraft: null,
    councilSubmitting: false,
    deliberationDraft: null,
    deliberationSubmitting: false,
    run: null,
    runLoading: false,
    runError: null,
    deliberationRun: null,
    deliberationRunLoading: false,
    deliberationRunError: null,
  };

  /* ── tiny DOM and formatting helpers ──────────────────────────────────── */

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ESCAPES[char]);

  const safeDecode = (value) => {
    try {
      return decodeURIComponent(value);
    } catch (_error) {
      return value;
    }
  };

  const cap = (value) => {
    const text = String(value ?? "");
    return text ? text.charAt(0).toUpperCase() + text.slice(1) : "";
  };

  const pct = (value, fallback = 0) => {
    const number = Number(value);
    return Math.round((Number.isFinite(number) ? number : fallback) * 100);
  };

  const clip = (value, max = 180) => {
    const text = String(value ?? "");
    return text.length > max ? `${text.slice(0, max - 1).trimEnd()}…` : text;
  };

  const modeMeta = {
    live: { label: "Live", cls: "live" },
    demo: { label: "Drill mode", cls: "demo" },
    hybrid: { label: "Hybrid", cls: "hybrid" },
  };

  function formatCount(value) {
    const number = Number(value);
    return Number.isFinite(number) ? number.toLocaleString("en-US") : "—";
  }

  function formatTimeAgo(iso) {
    const then = new Date(iso).getTime();
    if (!Number.isFinite(then)) return "";
    const seconds = Math.max(0, Math.round((Date.now() - then) / 1000));
    if (seconds < 45) return "just now";
    if (seconds < 3600) return `${Math.max(1, Math.round(seconds / 60))}m ago`;
    if (seconds < 86400) return `${Math.round(seconds / 3600)}h ago`;
    return `${Math.round(seconds / 86400)}d ago`;
  }

  function formatDateTime(iso) {
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return "Unknown";
    return date.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function formatDuration(ms) {
    const number = Number(ms);
    if (!Number.isFinite(number) || number <= 0) return "—";
    if (number < 1000) return `${Math.round(number)} ms`;
    return `${(number / 1000).toFixed(number < 10000 ? 1 : 0)} s`;
  }

  function severityBadge(severity) {
    const value = String(severity || "medium");
    return `<span class="badge badge-sev-${esc(value)}">${esc(cap(value))}</span>`;
  }

  function modeBadge(mode) {
    const meta = modeMeta[mode] || modeMeta.demo;
    return `<span class="badge badge-mode-${meta.cls}">${esc(meta.label)}</span>`;
  }

  function statusBadge(status) {
    return `<span class="badge badge-status-${esc(status)}">${esc(cap(status))}</span>`;
  }

  function kindBadge(kind) {
    return `<span class="badge">${esc(KIND_LABELS[kind] || cap(kind))}</span>`;
  }

  function priorityBadge(priority) {
    const value = String(priority || "medium");
    return `<span class="priority priority-${esc(value)}">${esc(PRIORITY_LABELS[value] || cap(value))}</span>`;
  }

  function gemStyle(item) {
    const color = item?.color || "#c8dcff";
    const deep = item?.color_deep || color;
    return `--gem:${esc(color)};--gem-deep:${esc(deep)}`;
  }

  function providerKey(item) {
    const raw = String(
      item?.provider_icon || item?.icon_provider || item?.provider_id || item?.provider || item?.official_provider || "",
    )
      .trim()
      .toLowerCase();
    if (PROVIDER_ALIASES[raw]) return PROVIDER_ALIASES[raw];
    const known = state.gems.find((gem) => gem.id === item?.gem_id || gem.name === item?.name);
    if (known?.provider_icon) return PROVIDER_ALIASES[String(known.provider_icon).toLowerCase()] || known.provider_icon;
    if (known?.provider) return PROVIDER_ALIASES[String(known.provider).toLowerCase()] || known.provider;
    return "generic";
  }

  function providerGlyph(item) {
    const key = providerKey(item);
    const label = item?.provider_label || item?.provider || key;
    return `<span class="model-glyph provider-${esc(key)}" style="${gemStyle(item)}" title="${esc(label)}" aria-hidden="true">${PROVIDER_ICONS[key] || PROVIDER_ICONS.generic}</span>`;
  }

  function miniGem(item) {
    return `<span class="mini-gem">${providerGlyph(item)}</span>`;
  }

  function gemFacet(item, className = "gem-facet") {
    return providerGlyph(item);
  }

  function consensusBar(value) {
    const percent = Math.max(0, Math.min(100, pct(value)));
    return `<span class="consensus"><span class="consensus-track"><span class="consensus-fill" style="width:${percent}%"></span></span>${percent}%</span>`;
  }

  function ring(percent, label, color) {
    const safePercent = Math.max(0, Math.min(100, Number(percent) || 0));
    return `<div class="ring" style="--value:${safePercent.toFixed(1)};--ring-color:${esc(color)}" role="img" aria-label="${esc(label)} ${Math.round(safePercent)} percent"><span class="ring-inner"><strong>${Math.round(safePercent)}%</strong><small>${esc(label)}</small></span></div>`;
  }

  function domainLabel(id) {
    return state.coalitionMeta.domains?.find((item) => item.id === id)?.label || cap(String(id || "other").replace(/-/g, " "));
  }

  function intentLabel(id) {
    return state.coalitionMeta.intents?.find((item) => item.id === id)?.label || cap(id || "decide");
  }

  function phaseLabels() {
    return state.coalitionMeta.phases || { now: "Now", next: "Next", later: "Later", consider: "Consider" };
  }

  function phaseBadge(phase, label) {
    const phaseId = phaseLabels()[phase] ? phase : "now";
    return `<span class="priority priority-${PHASE_CLASS[phaseId] || "medium"}">${esc(label || phaseLabels()[phaseId])}</span>`;
  }

  function indicatorChip(indicator) {
    const verdict = String(indicator?.verdict || "unknown").toLowerCase();
    return `<span class="indicator-chip"><b>${esc(indicator?.type || "other")}</b>${esc(indicator?.value || "")}${verdict !== "unknown" ? ` · ${esc(verdict)}` : ""}</span>`;
  }

  function emptyState(title, text) {
    return `<div class="empty-state"><strong>${esc(title)}</strong>${esc(text)}</div>`;
  }

  const ICON_ARROW = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>`;
  const ICON_PLUS = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>`;

  /* Provider marks used instead of gem facets. The map is keyed by provider id
     so a newly added model automatically gets its provider's icon. */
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
  const PROVIDER_ALIASES = {
    openai: "openai",
    anthropic: "anthropic",
    google: "google",
    "google gemini": "google",
    gemini: "google",
    deepseek: "deepseek",
    mistral: "mistral",
    "mistral ai": "mistral",
    xai: "xai",
    grok: "xai",
    groq: "groq",
    openrouter: "openrouter",
    together: "together",
    ollama: "ollama",
    cohere: "cohere",
    perplexity: "perplexity",
    azure: "azure",
    bedrock: "bedrock",
    qwen: "qwen",
    moonshot: "moonshot",
    zhipu: "zhipu",
    meta: "meta",
    "meta llama via groq": "groq",
    llama: "groq",
  };

  /* ── toast + network ──────────────────────────────────────────────────── */

  function toast(message, type = "") {
    const region = $("#toast-region");
    if (!region) return;
    while (region.children.length >= 3) region.firstElementChild.remove();
    const item = document.createElement("div");
    item.className = `toast${type ? ` ${type}` : ""}`;
    item.textContent = String(message || "Something went wrong.");
    region.appendChild(item);
    window.setTimeout(() => {
      item.classList.add("leaving");
      window.setTimeout(() => item.remove(), 230);
    }, 4600);
  }

  async function api(path, options = {}) {
    const headers = { Accept: "application/json" };
    if (options.body) headers["Content-Type"] = "application/json";
    let response;
    try {
      response = await fetch(`${API_ROOT}${path}`, { ...options, headers });
    } catch (_error) {
      throw new Error("Could not reach the council service. Check that the app is running.");
    }
    let payload = null;
    try {
      payload = await response.json();
    } catch (_error) {
      payload = null;
    }
    if (response.status === 401 && !path.startsWith("auth/")) {
      window.location.assign(`${APP_ROOT}login`);
      throw new Error("Your session has ended. Redirecting to sign in.");
    }
    if (!response.ok) {
      const detail = payload?.detail;
      let message = `Request failed (${response.status}).`;
      if (typeof detail === "string") message = detail;
      else if (Array.isArray(detail) && detail.length) {
        message = detail
          .map((item) => {
            const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : "";
            return `${field ? `${field}: ` : ""}${item.msg || "invalid value"}`;
          })
          .join("; ");
      }
      throw new Error(message);
    }
    return payload;
  }

  async function refreshCore() {
    const [meRes, overviewRes, incidentsRes, runsRes, gemsRes, samplesRes, metaRes, deliberationsRes, coalitionRunsRes, testerMetaRes, testerTargetsRes, testerRunsRes] = await Promise.all([
      api("auth/me"),
      api("overview"),
      api("incidents"),
      api("runs?limit=100"),
      api("models"),
      api("samples"),
      api("coalition-meta"),
      api("deliberations"),
      api("coalition-runs?limit=100"),
      api("tester/meta"),
      api("tester/targets"),
      api("tester/runs?limit=100"),
    ]);
    state.user = meRes.user || null;
    state.overview = overviewRes;
    state.incidents = incidentsRes.incidents || [];
    state.runs = runsRes.runs || [];
    state.gems = gemsRes.gems || [];
    state.capabilityLabels = gemsRes.capability_labels || {};
    state.samples = samplesRes.samples || [];
    state.coalitionMeta = metaRes;
    state.deliberations = deliberationsRes.deliberations || [];
    state.coalitionRuns = coalitionRunsRes.runs || [];
    state.testerMeta = testerMetaRes || state.testerMeta;
    state.testerTargets = testerTargetsRes.targets || [];
    state.testerRuns = testerRunsRes.runs || [];
    renderUserChip();
    updateChrome();
  }

  function renderUserChip() {
    const chip = $("#user-chip");
    if (!chip) return;
    const user = state.user;
    if (!user) {
      chip.hidden = true;
      return;
    }
    chip.hidden = false;
    const name = $("#user-name");
    const role = $("#user-role");
    const avatar = $("#user-avatar");
    const adminLink = $("#admin-link");
    if (name) name.textContent = user.username;
    if (role) role.textContent = user.role === "admin" ? "Administrator" : "Member";
    if (avatar) avatar.textContent = String(user.username || "?").slice(0, 1).toUpperCase();
    if (adminLink) adminLink.hidden = user.role !== "admin";
  }

  /* ── chrome, routing, navigation ──────────────────────────────────────── */

  function liveReady(gem) {
    return Boolean(gem?.live_ready ?? gem?.configured);
  }

  function officialReady(gem) {
    return Boolean(gem?.official_configured ?? gem?.configured);
  }

  function fallbackName() {
    return state.gems.find((gem) => gem.fallback?.enabled)?.fallback?.provider_label || "fallback";
  }

  function updateChrome() {
    const total = state.gems.length || 7;
    const live = state.gems.filter((gem) => liveReady(gem)).length;
    const official = state.gems.filter((gem) => officialReady(gem)).length;
    const mode = live === 0 ? "demo" : live === total ? "live" : "hybrid";
    $$("#live-pill .status-dot, #global-mode .status-dot").forEach((dot) => {
      dot.className = `status-dot ${mode}`;
    });
    const liveText = $("#live-pill-text");
    if (liveText) {
      if (mode === "demo") liveText.textContent = `Drill mode · ${total} models`;
      else if (mode === "hybrid") liveText.textContent = `${live}/${total} models live`;
      else if (official < total) liveText.textContent = "Live via fallback";
      else liveText.textContent = "Full council live";
    }
    const modeText = $("#global-mode-text");
    if (modeText) {
      if (mode === "demo") modeText.textContent = "Drill mode";
      else if (mode === "hybrid") modeText.textContent = `Hybrid · ${live}/${total} live`;
      else if (official < total) modeText.textContent = "Fallback live";
      else modeText.textContent = "Live council";
    }
    const activeCount = state.incidents.filter((item) => item.status === "open" || item.status === "triaging").length;
    const badge = $("#nav-incident-count");
    if (badge) {
      badge.textContent = String(activeCount);
      badge.hidden = activeCount === 0;
    }
  }

  function showView(name) {
    const boot = $("#boot-screen");
    if (boot) boot.hidden = true;
    const viewId = VIEW_META[name]?.view || name;
    $$(".view").forEach((view) => {
      view.hidden = view.id !== `view-${viewId}`;
    });
  }

  function updateNav(route) {
    const activeName = VIEW_META[route.name]?.nav || "overview";
    $$("[data-nav]").forEach((link) => {
      link.classList.toggle("active", link.dataset.nav === activeName);
      if (link.dataset.nav === activeName) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  }

  function setPageMeta(route) {
    const meta = VIEW_META[route.name] || VIEW_META.overview;
    const title = $("#page-title");
    const eyebrow = $("#page-eyebrow");
    if (title) title.textContent = meta.title;
    if (eyebrow) eyebrow.textContent = meta.eyebrow;
    document.title = `${meta.title} — Infinity`;
    const cta = $(".topbar-cta");
    if (cta) cta.hidden = ["council", "deliberate", "deliberation"].includes(route.name);
  }

  function closeSidebar() {
    document.body.classList.remove("nav-open");
    const backdrop = $("#sidebar-backdrop");
    if (backdrop) backdrop.hidden = true;
    const menu = $("#menu-btn");
    if (menu) menu.setAttribute("aria-expanded", "false");
  }

  function parseRoute() {
    let raw = (window.location.hash || "#/overview").replace(/^#\/?/, "");
    const [pathPart, queryPart = ""] = raw.split("?");
    const parts = pathPart.split("/").filter(Boolean).map(safeDecode);
    return {
      name: parts[0] || "overview",
      id: parts[1] || null,
      query: new URLSearchParams(queryPart),
    };
  }

  function handleRoute() {
    if (!state.booted) return;
    const route = parseRoute();
    // "gems" is the historical route name; the canonical route is "models".
    if (route.name === "gems") route.name = "models";
    if (!VIEW_META[route.name] || (["run", "deliberation", "testerRun"].includes(route.name) && !route.id)) {
      window.location.replace("#/overview");
      return;
    }
    state.route = route;
    closeSidebar();
    updateNav(route);
    setPageMeta(route);
    showView(route.name);
    if (route.name === "overview") renderOverview();
    if (route.name === "council") renderCouncil(route);
    if (route.name === "deliberate") renderDeliberate(route);
    if (route.name === "incidents") renderIncidents();
    if (route.name === "tester") renderTester(route);
    if (route.name === "models") renderGems();
    if (route.name === "run") loadRun(route.id);
    if (route.name === "deliberation") loadDeliberationRun(route.id);
    if (route.name === "testerRun") loadTesterRun(route.id);
    window.scrollTo(0, 0);
  }

  /* ── orbit visual ─────────────────────────────────────────────────────── */

  function orbitMarkup(gems, coreLabel = "Fusion core", coreStrong = "Council") {
    const count = gems.length || 7;
    const nodes = gems
      .map((gem, index) => {
        const angle = ((-90 + index * (360 / Math.max(1, gems.length))) * Math.PI) / 180;
        const radius = 40.5;
        const x = 50 + radius * Math.cos(angle);
        const y = 50 + radius * Math.sin(angle);
        return `<div class="orbit-node" style="left:${x.toFixed(2)}%;top:${y.toFixed(2)}%;${gemStyle(gem)};--delay:-${(index * 0.85).toFixed(2)}s;--pulse-delay:-${(index * 0.28).toFixed(2)}s">${providerGlyph(gem)}<span class="orbit-name">${esc(gem.name)}</span></div>`;
      })
      .join("");
    return `<span class="orbit-ring ring-one"></span><span class="orbit-ring ring-two"></span><span class="orbit-ring ring-three"></span><span class="orbit-ring ring-four"></span><div class="orbit-core"><span>${esc(coreLabel)}</span><strong>${esc(coreStrong)}</strong></div><span class="sr-only">${count} specialists orbiting the fusion core</span>${nodes}`;
  }

  function renderOrbit(container, gems, coreLabel, coreStrong) {
    if (!container) return;
    container.innerHTML = orbitMarkup(gems, coreLabel, coreStrong);
  }

  function renderHeroOrbit() {
    renderOrbit($("#hero-orbit"), state.gems, "Fusion core", "Council");
  }

  /* ── overview ─────────────────────────────────────────────────────────── */

  function renderOverview() {
    renderHeroOrbit();
    const stats = state.overview?.stats || {};
    const cards = [
      {
        label: "Active signals",
        value: formatCount(stats.active_incidents ?? 0),
        note: stats.critical_incidents ? `${stats.critical_incidents} critical · needs attention` : "Nothing critical on the board",
      },
      {
        label: "Council sessions",
        value: formatCount(stats.council_runs ?? state.runs.length),
        note: state.runs[0] ? `Last verdict ${formatTimeAgo(state.runs[0].created_at)}` : "No verdicts yet",
      },
      {
        label: "Coalition topics",
        value: formatCount(stats.deliberation_topics ?? state.deliberations.length),
        note: `${formatCount(stats.coalition_runs ?? state.coalitionRuns.length)} plans · ${formatCount(stats.open_deliberations ?? 0)} open`,
      },
      {
        label: "Avg consensus",
        value: stats.avg_consensus == null ? "—" : `${pct(stats.avg_consensus)}%`,
        note: "Routing weight behind the winning verdict",
      },
      {
        label: "Live experts",
        value: `${stats.live_gems ?? state.gems.filter((gem) => liveReady(gem)).length}/${stats.total_gems ?? state.gems.length}`,
        note:
          (stats.live_gems ?? 0) === 0
            ? "Drill mode · add an official or fallback key"
            : (stats.live_gems ?? 0) === (stats.total_gems ?? state.gems.length)
              ? (stats.official_gems ?? 0) === (stats.total_gems ?? state.gems.length)
                ? "Full live council"
                : `${stats.official_gems ?? 0} official · ${(stats.live_gems ?? 0) - (stats.official_gems ?? 0)} via ${fallbackName()}`
              : "Hybrid · some models still need a key",
      },
    ];
    $("#stat-strip").innerHTML = cards
      .map(
        (card) =>
          `<div class="stat-card"><span class="stat-label">${esc(card.label)}</span><div class="stat-value">${esc(card.value)}</div><span class="stat-note">${esc(card.note)}</span></div>`,
      )
      .join("");

    const active = (state.overview?.active_incidents || state.incidents.filter((item) => item.status === "open" || item.status === "triaging")).slice(0, 4);
    $("#active-signals").innerHTML = active.length
      ? active
          .map(
            (incident) => `<div class="signal-row">
              <div class="signal-main">
                <div class="signal-topline">${severityBadge(incident.severity)}${kindBadge(incident.kind)}${statusBadge(incident.status)}</div>
                <p class="signal-title">${esc(incident.title)}</p>
                <div class="signal-meta"><span class="signal-asset">${esc(incident.asset || "No asset recorded")}</span><span>Opened ${esc(formatTimeAgo(incident.created_at))}</span></div>
              </div>
              <div class="signal-side">
                <span class="signal-time">${esc(String(incident.id || "").replace(/^inc_/, "#"))}</span>
                <a class="btn btn-ghost btn-tiny" href="#/council/${encodeURIComponent(incident.id)}">Convene ${ICON_ARROW}</a>
              </div>
            </div>`,
          )
          .join("")
      : emptyState("The board is clear", "No open or triaging signals. Bring a new one to the council chamber.");

    const recent = (state.overview?.recent_runs || state.runs).slice(0, 4);
    $("#recent-runs").innerHTML = recent.length
      ? recent.map(renderRunRow).join("")
      : emptyState("No council sessions yet", "Convene the models on an incident and the verdict will be recorded here.");

    const recentDeliberations = (state.overview?.recent_deliberations || state.coalitionRuns).slice(0, 4);
    const deliberationsSlot = $("#recent-deliberations");
    if (deliberationsSlot) {
      deliberationsSlot.innerHTML = recentDeliberations.length
        ? recentDeliberations.map(renderDeliberationRow).join("")
        : emptyState("No coalition plans yet", "Bring any question to the open council. All models will work on one shared approach.");
    }

    $("#roster-list").innerHTML = state.gems
      .map(
        (gem) => `<div class="roster-row">
          <span class="roster-gem" aria-hidden="true">${providerGlyph(gem)}</span>
          <div class="roster-info"><div class="roster-name">${esc(gem.name)}</div><div class="roster-role">${esc(gem.general_role || gem.role)}</div></div>
          <span class="roster-mode ${liveReady(gem) ? "live" : ""}">${liveReady(gem) ? (officialReady(gem) ? "Live" : "Fallback") : "Drill"}</span>
        </div>`,
      )
      .join("");
  }

  function renderRunRow(run) {
    const weight = run.fusion?.verdict_label || run.verdict_label || "Verdict";
    const incidentTitle = run.incident_title || "Incident";
    const mode = run.mode || "demo";
    const gem = state.gems[0] || { color: "#c8dcff", color_deep: "#8fb1ff" };
    return `<a class="run-row" href="#/run/${encodeURIComponent(run.id)}">
      <span class="mini-gem">${providerGlyph(gem)}</span>
      <div class="run-main">
        <div class="run-title">${esc(incidentTitle)}</div>
        <div class="run-verdict">${esc(weight)}</div>
        <div class="run-meta"><span>${esc(run.kind_label || KIND_LABELS[run.incident_kind] || "Signal")}</span><span>${esc(formatTimeAgo(run.created_at))}</span><span>${esc(cap(run.severity || "medium"))}</span></div>
      </div>
      <div class="run-side">${modeBadge(mode)}${consensusBar(run.consensus)}</div>
    </a>`;
  }

  function renderDeliberationRow(run) {
    const title = run.topic_title || "Open question";
    const headline = run.headline || "Coalition plan";
    const mode = run.mode || "demo";
    const gem = state.gems[0] || { color: "#c8dcff", color_deep: "#8fb1ff" };
    return `<a class="run-row deliberation-row" href="#/deliberation/${encodeURIComponent(run.id)}">
      <span class="mini-gem">${providerGlyph(gem)}</span>
      <div class="run-main">
        <div class="run-title">${esc(title)}</div>
        <div class="run-verdict">${esc(clip(headline, 150))}</div>
        <div class="run-meta"><span>${esc(run.domain_label || domainLabel(run.domain))}</span><span>${esc(run.contributors ?? 7)} contributors · ${esc(run.round2_contributions ?? 7)} second-round additions</span><span>${esc(formatTimeAgo(run.created_at))}</span></div>
      </div>
      <div class="run-side">${modeBadge(mode)}<span class="badge">${esc(run.step_count ?? 0)} moves</span></div>
    </a>`;
  }

  /* ── gems view ────────────────────────────────────────────────────────── */

  function renderGems() {
    const total = state.gems.length;
    const live = state.gems.filter((gem) => liveReady(gem)).length;
    const official = state.gems.filter((gem) => officialReady(gem)).length;
    const fallback = fallbackName();
    const banner = $("#gem-banner");
    if (banner) {
      const copy =
        live === 0
          ? `No official or fallback keys detected. All ${total} models answer through the built-in drill engine, and every result is labelled as such.`
          : live === total && official === total
            ? "Every model has its official provider key and answers through its official API."
            : live === total
              ? `${official} models use their official provider; the rest answer through ${fallback} fallback. Both official and fallback calls are live.`
              : `${official} official and ${live - official} fallback routes are ready; the remaining models stay in drill mode and the run is labelled hybrid.`;
      banner.innerHTML = `<div class="gem-banner">
        <div class="gem-banner-copy"><strong>${live} of ${total} models have a live route</strong><span>${esc(copy)}</span></div>
        <div class="gem-banner-meter"><span class="consensus"><span class="consensus-track"><span class="consensus-fill" style="width:${pct(live / Math.max(1, total))}%"></span></span></span><span class="badge badge-mode-${live === 0 ? "demo" : live === total ? "live" : "hybrid"}">${live}/${total} live</span>${live > official ? `<span class="badge badge-fallback">${live - official} fallback</span>` : ""}</div>
      </div>`;
    }

    $("#gem-grid").innerHTML = state.gems
      .map((gem) => {
        const caps = Object.entries(gem.capabilities || {})
          .sort((a, b) => Number(b[1]) - Number(a[1]))
          .slice(0, 4);
        const capRows = caps
          .map(
            ([key, value]) => `<div class="cap-row"><span class="cap-label">${esc(state.capabilityLabels[key] || gem.capability_labels?.[key] || cap(key))}</span><span class="cap-track"><span class="cap-fill" style="width:${pct(value)}%"></span></span><span class="cap-value">${pct(value)}%</span></div>`,
          )
          .join("");
        const ready = liveReady(gem);
        const official = officialReady(gem);
        const routeBadges = ready
          ? `${modeBadge("live")}${official ? "" : `<span class="badge badge-fallback">${esc(fallback)} fallback</span>`}`
          : modeBadge("demo");
        const footerText = official
          ? `Official ${gem.provider_label} key detected`
          : ready
            ? `${gem.fallback?.provider_label || fallback} fallback ready`
            : `Set ${gem.api_key_env}${gem.fallback?.key_env ? ` or ${gem.fallback.key_env}` : ""} to go live`;
        return `<article class="gem-card" style="${gemStyle(gem)}">
          <div class="gem-card-head">
            <span class="gem-orb" aria-hidden="true">${providerGlyph(gem)}</span>
            <div class="gem-card-title">
              <h2 class="gem-name">${esc(gem.name)}</h2>
              <div class="gem-model">${esc(gem.provider_label)} · ${esc(gem.model)}</div>
            </div>
          </div>
          <div class="gem-lenses">
            <div class="gem-lens-block">
              <span class="gem-lens-label">Security council</span>
              <div class="gem-role">${esc(gem.role)}</div>
              <p class="gem-specialty">${esc(gem.specialty)}</p>
              <p class="gem-tagline">“${esc(gem.tagline)}”</p>
            </div>
            <div class="gem-lens-block">
              <span class="gem-lens-label">Open council</span>
              <div class="gem-role">${esc(gem.general_role)}</div>
              <p class="gem-specialty">${esc(gem.general_specialty)}</p>
              <p class="gem-tagline">“${esc(gem.general_tagline)}”</p>
            </div>
          </div>
          <span class="eyebrow">Security focus weights</span>
          <div class="gem-caps" aria-label="Security focus weights for ${esc(gem.name)}">${capRows}</div>
          <div class="gem-card-foot">${routeBadges}<span class="model-chip">${esc(footerText)}</span></div>
        </article>`;
      })
      .join("");
  }

  /* ── council form ─────────────────────────────────────────────────────── */

  function optionTags(values, labels, current) {
    return values.map((value) => `<option value="${esc(value)}"${value === current ? " selected" : ""}>${esc(labels[value] || cap(value))}</option>`).join("");
  }

  function renderCouncil(route) {
    const slot = $("#council-form-slot");
    const existing = route.id ? state.incidents.find((item) => item.id === route.id) : null;
    if (route.id && !existing) {
      slot.innerHTML = emptyState("Incident not found", "It may have been removed, or the link is incorrect. Return to the incident queue to choose another signal.");
      return;
    }
    const data = existing || state.councilDraft || {
      title: "",
      kind: "phishing",
      severity: "medium",
      sensitivity: "medium",
      asset: "",
      description: "",
      indicators: [],
    };
    if (!existing) state.councilDraft = null;
    const disabled = existing ? "disabled" : "";
    const liveCount = state.gems.filter((gem) => liveReady(gem)).length;
    const fallbackReady = state.gems.some((gem) => gem.fallback?.enabled);
    const fallback = fallbackName();
    const total = state.gems.length || 7;
    const readonly = existing
      ? `<div class="readonly-banner"><span class="status-dot"></span><span><strong>Existing incident · ${esc(existing.id)}</strong> — the evidence is read-only here. Choose a mode and reconvene the council. Need to change the facts? Start a new analysis.</span></div>`
      : "";
    slot.innerHTML = `
      <div class="form-intro">
        <div>
          <span class="eyebrow">${existing ? "Reconvene" : "Session setup"}</span>
          <h2>${existing ? "Bring this signal back to the council" : "Describe the signal"}</h2>
          <p>${existing ? "The evidence below will be sent to all models again, with fresh analysis." : "Give the council enough signal to reason about. The models will not fetch external telemetry or run actions on their own."}</p>
        </div>
      </div>
      ${readonly}
      <form id="council-form" class="council-form" data-existing="${existing ? "true" : "false"}" novalidate>
        <div class="form-grid">
          <div class="field span-2">
            <label for="incident-title">Incident title</label>
            <input class="input" id="incident-title" name="title" type="text" maxlength="140" minlength="3" required placeholder="e.g. Supplier payment diversion via lookalike domain" value="${esc(data.title)}" ${disabled} />
          </div>
          <div class="field">
            <label for="incident-kind">Signal type</label>
            <select class="select" id="incident-kind" name="kind" ${disabled}>${optionTags(Object.keys(KIND_LABELS), KIND_LABELS, data.kind || "other")}</select>
          </div>
          <div class="field">
            <label for="incident-asset">Affected asset <span aria-hidden="true">· optional</span></label>
            <input class="input" id="incident-asset" name="asset" type="text" maxlength="140" placeholder="e.g. Microsoft 365 · Finance" value="${esc(data.asset || "")}" ${disabled} />
          </div>
          <div class="field">
            <label for="incident-severity">Severity</label>
            <select class="select" id="incident-severity" name="severity" ${disabled}>${optionTags(SEVERITIES, { low: "Low", medium: "Medium", high: "High", critical: "Critical" }, data.severity || "medium")}</select>
          </div>
          <div class="field">
            <label for="incident-sensitivity">Data sensitivity</label>
            <select class="select" id="incident-sensitivity" name="sensitivity" ${disabled}>${optionTags(SENSITIVITIES, { low: "Low", medium: "Medium", high: "High" }, data.sensitivity || "medium")}</select>
          </div>
          <div class="field span-2">
            <label for="incident-description">What happened?</label>
            <textarea class="textarea" id="incident-description" name="description" maxlength="6000" minlength="12" required placeholder="Describe the evidence, who or what is affected, and what you have already checked. Avoid pasting credentials or secrets." ${disabled}>${esc(data.description || "")}</textarea>
            <p class="field-hint">Keep it factual. The models will separate what is known from what is still a hypothesis.</p>
          </div>
          <div class="field span-2">
            <label for="incident-indicators">Indicators <span aria-hidden="true">· optional</span></label>
            <textarea class="textarea" id="incident-indicators" name="indicators" placeholder="One per line: domain, URL, IP, hash, email, or account" ${disabled}>${esc((data.indicators || []).join("\n"))}</textarea>
            <p class="field-hint">Up to 30 indicators. These are stored as evidence, not automatically blocked.</p>
          </div>
          <div class="field span-2">
            <span class="label">Analysis mode</span>
            <div class="mode-options" role="radiogroup" aria-label="Analysis mode">
              <label class="mode-option">
                <input type="radio" name="mode" value="auto" checked />
                <span><strong>Best available</strong><small>Use each model's official provider first${fallbackReady ? `, then ${fallback} fallback` : ""}; otherwise the drill engine. ${liveCount} of ${total} models have a live route.</small></span>
              </label>
              <label class="mode-option">
                <input type="radio" name="mode" value="demo" />
                <span><strong>Drill only</strong><small>Run the local simulator. No external model provider is contacted. Every result is labelled drill mode.</small></span>
              </label>
            </div>
          </div>
        </div>
        <div class="form-actions">
          <div class="form-note"><span class="status-dot"></span><span>Advisory only. The council will not isolate hosts, block traffic, or execute any playbook step.</span></div>
          <button class="btn btn-primary" id="council-submit" type="submit"><span>${existing ? "Reconvene the council" : "Convene the council"}</span>${ICON_ARROW}</button>
        </div>
      </form>`;

    const samplesSlot = $("#sample-list");
    samplesSlot.innerHTML = state.samples.length
      ? state.samples
          .map(
            (sample, index) => `<button class="sample-btn" type="button" data-action="load-sample" data-sample-index="${index}">
              <strong>${esc(sample.label)}</strong><span>${esc(KIND_LABELS[sample.kind] || "Signal")} · ${esc(cap(sample.severity))}</span>
            </button>`,
          )
          .join("")
      : emptyState("No samples available", "Describe your own signal in the form instead.");
  }

  function readForm(form) {
    const elements = form.elements;
    return {
      title: elements.title.value.trim(),
      kind: elements.kind.value,
      asset: elements.asset.value.trim(),
      severity: elements.severity.value,
      sensitivity: elements.sensitivity.value,
      description: elements.description.value.trim(),
      indicators: elements.indicators.value
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean),
      mode: elements.mode.value,
    };
  }

  function fillSample(form, sample) {
    const elements = form.elements;
    elements.title.value = sample.title || "";
    elements.kind.value = sample.kind || "other";
    elements.asset.value = sample.asset || "";
    elements.severity.value = sample.severity || "medium";
    elements.sensitivity.value = sample.sensitivity || "medium";
    elements.description.value = sample.description || "";
    elements.indicators.value = (sample.indicators || []).join("\n");
    form.querySelector('input[name="mode"][value="auto"]')?.focus();
    const title = $("#incident-title");
    if (title) {
      title.focus({ preventScroll: true });
      title.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }

  let overlayTimer = null;

  function showCouncilOverlay(incidentTitle, mode, variant = "security") {
    const overlay = $("#council-overlay");
    const isCoalition = variant === "coalition";
    const isTester = variant === "tester";
    const modeText =
      mode === "demo"
        ? "Drill-only session · no external providers"
        : "Best available · official provider → fallback → drill";
    overlay.innerHTML = `<div class="overlay-card">
      <div class="overlay-orbit" id="overlay-orbit" aria-hidden="true"></div>
      <h2 class="overlay-title">${isCoalition ? "The coalition is <em>building.</em>" : isTester ? "The tester is <em>reviewing.</em>" : "The council is <em>deliberating.</em>"}</h2>
      <p class="overlay-status" id="overlay-status"></p>
      <div class="overlay-bar" aria-hidden="true"><span></span></div>
      <p class="overlay-hint">${esc(modeText)} · ${esc(incidentTitle)}</p>
    </div>`;
    overlay.hidden = false;
    document.body.style.overflow = "hidden";
    renderOrbit($("#overlay-orbit"), state.gems, ...(isCoalition ? ["Building", "Plan"] : isTester ? ["Reviewing", "Report"] : ["Weighing", "Verdict"]));
    const messages = isCoalition
      ? [
          "Models are preparing their best offers…",
          "Everyone is reading the whole council now…",
          "The second round is adding, combining, and sharpening…",
          "The fusion core is weaving one shared plan…",
        ]
      : [
          "Routing the signal across every lens…",
          "Every model is testing the evidence through its own specialty…",
          "The fusion core is weighing agreement and preserving dissent…",
          "Writing the playbook and sealing the record…",
        ];
    const testerMessages = [
      "Collecting passive evidence from the target…",
      "Every model is reviewing the evidence through its own lens…",
      "The fusion core is merging findings and keeping dissent…",
      "Writing the safe test plan and sealing the report…",
    ];
    let index = 0;
    const status = $("#overlay-status");
    const activeMessages = isTester ? testerMessages : messages;
    if (status) status.textContent = activeMessages[0];
    window.clearInterval(overlayTimer);
    overlayTimer = window.setInterval(() => {
      index = (index + 1) % messages.length;
      const current = $("#overlay-status");
      if (current) current.textContent = activeMessages[index];
    }, 1700);
  }

  function hideCouncilOverlay() {
    window.clearInterval(overlayTimer);
    overlayTimer = null;
    const overlay = $("#council-overlay");
    if (overlay) overlay.hidden = true;
    document.body.style.overflow = "";
  }

  async function submitCouncil(form) {
    if (state.councilSubmitting) return;
    const data = readForm(form);
    const existing = form.dataset.existing === "true" && state.route.id;
    if (!existing) {
      if (data.title.length < 3) {
        toast("Give the incident a title of at least 3 characters.", "error");
        $("#incident-title")?.focus();
        return;
      }
      if (data.description.length < 12) {
        toast("Add a description of at least 12 characters so the council has evidence to reason about.", "error");
        $("#incident-description")?.focus();
        return;
      }
      if (data.indicators.length > 30) {
        toast("Please supply no more than 30 indicators at a time.", "error");
        return;
      }
    }
    const submitButton = $("#council-submit");
    state.councilSubmitting = true;
    if (submitButton) submitButton.disabled = true;
    showCouncilOverlay(data.title || "Existing incident", data.mode);
    try {
      let incidentId = existing;
      if (!incidentId) {
        const created = await api("incidents", {
          method: "POST",
          body: JSON.stringify({
            title: data.title,
            kind: data.kind,
            asset: data.asset,
            severity: data.severity,
            sensitivity: data.sensitivity,
            description: data.description,
            indicators: data.indicators,
          }),
        });
        incidentId = created.incident.id;
      }
      const result = await api(`incidents/${encodeURIComponent(incidentId)}/analyze`, {
        method: "POST",
        body: JSON.stringify({ mode: data.mode }),
      });
      hideCouncilOverlay();
      await refreshCore().catch(() => {});
      toast("The council has reached a verdict.", "success");
      window.location.hash = `#/run/${encodeURIComponent(result.run.id)}`;
    } catch (error) {
      hideCouncilOverlay();
      toast(error.message || "The council could not complete its session.", "error");
    } finally {
      state.councilSubmitting = false;
      const currentButton = $("#council-submit");
      if (currentButton) currentButton.disabled = false;
    }
  }

  /* ── open council: form, history and coalition submissions ───────────── */

  function labelsFrom(entries) {
    return Object.fromEntries((entries || []).map((item) => [item.id, item.label]));
  }

  function renderDeliberationHistory() {
    const slot = $("#deliberation-history");
    if (!slot) return;
    const topics = state.deliberations.slice(0, 6);
    slot.innerHTML = topics.length
      ? topics
          .map((topic) => {
            const latest = topic.latest_run;
            const target = latest
              ? `#/deliberation/${encodeURIComponent(latest.id)}`
              : `#/deliberate/${encodeURIComponent(topic.id)}`;
            const meta = latest
              ? `${latest.contributors ?? 7} contributors · ${formatTimeAgo(latest.created_at)}`
              : "Open · not convened yet";
            return `<a class="history-row" href="${target}">
              <span class="history-dot"></span>
              <span class="history-main"><strong>${esc(topic.title)}</strong><small>${esc(labelsFrom(state.coalitionMeta.domains)[topic.domain] || domainLabel(topic.domain))} · ${esc(meta)}</small></span>
              <span class="history-arrow" aria-hidden="true">→</span>
            </a>`;
          })
          .join("")
      : `<p class="panel-hint">No questions yet. Bring the first one.</p>`;
  }

  function renderDeliberate(route) {
    const slot = $("#deliberate-form-slot");
    const existing = route.id ? state.deliberations.find((item) => item.id === route.id) : null;
    if (route.id && !existing) {
      slot.innerHTML = emptyState("Question not found", "It may have been removed, or the link is incorrect. Start a new question instead.");
      renderDeliberationHistory();
      return;
    }
    const data = existing || state.deliberationDraft || {
      title: "",
      domain: "other",
      intent: "decide",
      question: "",
      context: "",
    };
    if (!existing) state.deliberationDraft = null;
    const disabled = existing ? "disabled" : "";
    const liveCount = state.gems.filter((gem) => liveReady(gem)).length;
    const fallbackReady = state.gems.some((gem) => gem.fallback?.enabled);
    const fallback = fallbackName();
    const total = state.gems.length || 7;
    const domains = labelsFrom(state.coalitionMeta.domains);
    const intents = labelsFrom(state.coalitionMeta.intents);
    const readonly = existing
      ? `<div class="readonly-banner"><span class="status-dot"></span><span><strong>Existing question · ${esc(existing.id)}</strong> — the wording is read-only here. Choose a mode and reconvene the coalition, or start a new question from the Open council page.</span></div>`
      : "";
    slot.innerHTML = `
      <div class="form-intro">
        <div>
          <span class="eyebrow">${existing ? "Reconvene" : "Question setup"}</span>
          <h2>${existing ? "Bring this question back to the coalition" : "What should the council work through?"}</h2>
          <p>${existing ? "The same question will go through both rounds again, with fresh contributions." : "Every model will make independent offers, read each other's thinking, and refine one shared plan. The more context you give, the less they have to guess."}</p>
        </div>
      </div>
      ${readonly}
      <form id="deliberate-form" class="council-form" data-existing="${existing ? "true" : "false"}" novalidate>
        <div class="form-grid">
          <div class="field span-2">
            <label for="topic-title">Topic or question in one line</label>
            <input class="input" id="topic-title" name="title" type="text" maxlength="160" minlength="3" required placeholder="e.g. Should we rewrite the billing service or refactor it?" value="${esc(data.title)}" ${disabled} />
          </div>
          <div class="field">
            <label for="topic-intent">What kind of help?</label>
            <select class="select" id="topic-intent" name="intent" ${disabled}>${optionTags(Object.keys(intents), intents, data.intent || "decide")}</select>
          </div>
          <div class="field">
            <label for="topic-domain">Area</label>
            <select class="select" id="topic-domain" name="domain" ${disabled}>${optionTags(Object.keys(domains), domains, data.domain || "other")}</select>
          </div>
          <div class="field span-2">
            <label for="topic-question">What should the council work through?</label>
            <textarea class="textarea" id="topic-question" name="question" maxlength="6000" minlength="12" required placeholder="Explain the question, what a good answer would need to achieve, and where you feel stuck." ${disabled}>${esc(data.question || "")}</textarea>
            <p class="field-hint">State the real question, not just the first solution that came to mind. The council works better when the goal is clear.</p>
          </div>
          <div class="field span-2">
            <label for="topic-context">Context and constraints <span aria-hidden="true">· optional</span></label>
            <textarea class="textarea" id="topic-context" name="context" maxlength="4000" placeholder="Time, budget, people, values, what you have tried, what must not change…" ${disabled}>${esc(data.context || "")}</textarea>
          </div>
          <div class="field span-2">
            <span class="label">Council mode</span>
            <div class="mode-options" role="radiogroup" aria-label="Council mode">
              <label class="mode-option">
                <input type="radio" name="mode" value="auto" checked />
                <span><strong>Best available</strong><small>Use each model's official provider first${fallbackReady ? `, then ${fallback} fallback` : ""}; otherwise the drill engine. ${liveCount} of ${total} models have a live route.</small></span>
              </label>
              <label class="mode-option">
                <input type="radio" name="mode" value="demo" />
                <span><strong>Drill only</strong><small>Run the local coalition simulator. No external model provider is contacted. Every result is labelled drill mode.</small></span>
              </label>
            </div>
          </div>
        </div>
        <div class="form-actions">
          <div class="form-note"><span class="status-dot"></span><span>Two rounds · all models · no winner. The result is advice; the decision stays yours.</span></div>
          <button class="btn btn-primary" id="deliberate-submit" type="submit"><span>${existing ? "Reconvene the coalition" : "Convene the open council"}</span>${ICON_ARROW}</button>
        </div>
      </form>`;

    const sampleSlot = $("#deliberation-sample-list");
    const samples = state.coalitionMeta.samples || [];
    sampleSlot.innerHTML = samples.length
      ? samples
          .map(
            (sample, index) => `<button class="sample-btn" type="button" data-action="load-deliberation-sample" data-sample-index="${index}">
              <strong>${esc(sample.label)}</strong><span>${esc(domains[sample.domain] || domainLabel(sample.domain))} · ${esc(intents[sample.intent] || intentLabel(sample.intent))}</span>
            </button>`,
          )
          .join("")
      : emptyState("No sample questions", "Describe your own question in the form instead.");
    renderDeliberationHistory();
  }

  function readDeliberationForm(form) {
    const elements = form.elements;
    return {
      title: elements.title.value.trim(),
      intent: elements.intent.value,
      domain: elements.domain.value,
      question: elements.question.value.trim(),
      context: elements.context.value.trim(),
      mode: elements.mode.value,
    };
  }

  function fillDeliberationSample(form, sample) {
    const elements = form.elements;
    elements.title.value = sample.title || "";
    elements.intent.value = sample.intent || "decide";
    elements.domain.value = sample.domain || "other";
    elements.question.value = sample.question || "";
    elements.context.value = sample.context || "";
    form.querySelector('input[name="mode"][value="auto"]')?.focus();
    const title = $("#topic-title");
    if (title) {
      title.focus({ preventScroll: true });
      title.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }

  async function submitDeliberation(form) {
    if (state.deliberationSubmitting) return;
    const data = readDeliberationForm(form);
    const existing = form.dataset.existing === "true" && state.route.id;
    if (!existing) {
      if (data.title.length < 3) {
        toast("Give the question a title of at least 3 characters.", "error");
        $("#topic-title")?.focus();
        return;
      }
      if (data.question.length < 12) {
        toast("Add a question of at least 12 characters so the coalition has something to work through.", "error");
        $("#topic-question")?.focus();
        return;
      }
    }
    const submitButton = $("#deliberate-submit");
    state.deliberationSubmitting = true;
    if (submitButton) submitButton.disabled = true;
    showCouncilOverlay(data.title || "Existing question", data.mode, "coalition");
    try {
      let topicId = existing;
      if (!topicId) {
        const created = await api("deliberations", {
          method: "POST",
          body: JSON.stringify({
            title: data.title,
            intent: data.intent,
            domain: data.domain,
            question: data.question,
            context: data.context,
          }),
        });
        topicId = created.deliberation.id;
      }
      const result = await api(`deliberations/${encodeURIComponent(topicId)}/convene`, {
        method: "POST",
        body: JSON.stringify({ mode: data.mode }),
      });
      hideCouncilOverlay();
      await refreshCore().catch(() => {});
      toast("The coalition has returned one shared plan.", "success");
      window.location.hash = `#/deliberation/${encodeURIComponent(result.run.id)}`;
    } catch (error) {
      hideCouncilOverlay();
      toast(error.message || "The coalition could not complete its session.", "error");
    } finally {
      state.deliberationSubmitting = false;
      const currentButton = $("#deliberate-submit");
      if (currentButton) currentButton.disabled = false;
    }
  }

  /* ── tester: review repos, websites, and apps ─────────────────────────── */

  function testerLabel(entries, id) {
    return (entries || []).find((item) => item.id === id)?.label || cap(String(id || "other").replace(/-/g, " "));
  }

  function renderTesterHistory() {
    const slot = $("#tester-history");
    if (!slot) return;
    const runs = state.testerRuns.slice(0, 6);
    slot.innerHTML = runs.length
      ? runs
          .map((run) => {
            return `<a class="history-row" href="#/tester-run/${encodeURIComponent(run.id)}">
              <span class="history-dot"></span>
              <span class="history-main"><strong>${esc(run.target_title || "Untitled target")}</strong><small>${esc(run.kind_label || testerLabel(state.testerMeta.kinds, run.kind))} · ${esc(run.findings ?? 0)} findings · ${esc(formatTimeAgo(run.created_at))}</small></span>
              <span class="history-arrow" aria-hidden="true">→</span>
            </a>`;
          })
          .join("")
      : `<p class="panel-hint">No reviews yet. Point the tester at your first target.</p>`;
  }

  function renderTester(route) {
    const slot = $("#tester-form-slot");
    if (!slot) return;
    const existing = route.id ? state.testerTargets.find((item) => item.id === route.id) : null;
    if (route.id && !existing) {
      slot.innerHTML = emptyState("Target not found", "It may have been removed, or the link is incorrect. Start a new review instead.");
      renderTesterHistory();
      return;
    }
    const data = existing || state.testerDraft || {
      title: "",
      kind: "website",
      target: "",
      scope: "all",
      description: "",
      source: "",
      fetch: true,
    };
    if (!existing) state.testerDraft = null;
    const disabled = existing ? "disabled" : "";
    const kinds = labelsFrom(state.testerMeta.kinds);
    const scopes = labelsFrom(state.testerMeta.scopes);
    const liveCount = state.gems.filter((gem) => liveReady(gem)).length;
    const fallbackReady = state.gems.some((gem) => gem.fallback?.enabled);
    const fallback = fallbackName();
    const total = state.gems.length || 7;
    const readonly = existing
      ? `<div class="readonly-banner"><span class="status-dot"></span><span><strong>Existing target · ${esc(existing.id)}</strong> — the target details are read-only here. Choose a mode and review it again, or start a new target.</span></div>`
      : "";
    const checked = data.fetch ? "checked" : "";
    slot.innerHTML = `
      <div class="form-intro">
        <div>
          <span class="eyebrow">${existing ? "Review again" : "Tester setup"}</span>
          <h2>${existing ? "Bring this target back to the tester" : "What should the council review?"}</h2>
          <p>${existing ? "The same evidence will be reviewed again with fresh findings and tests." : "Name the target and describe what matters. A public URL is fetched passively; private hosts are never fetched."}</p>
        </div>
      </div>
      ${readonly}
      <form id="tester-form" class="council-form" data-existing="${existing ? "true" : "false"}" novalidate>
        <div class="form-grid">
          <div class="field span-2">
            <label for="tester-title">Review title</label>
            <input class="input" id="tester-title" name="title" type="text" maxlength="160" minlength="3" required placeholder="e.g. Customer portal security review" value="${esc(data.title || "")}" ${disabled} />
          </div>
          <div class="field">
            <label for="tester-kind">What is the target?</label>
            <select class="select" id="tester-kind" name="kind" ${disabled}>${optionTags(Object.keys(kinds), kinds, data.kind || "website")}</select>
          </div>
          <div class="field">
            <label for="tester-scope">Focus</label>
            <select class="select" id="tester-scope" name="scope" ${disabled}>${optionTags(Object.keys(scopes), scopes, data.scope || "all")}</select>
          </div>
          <div class="field span-2">
            <label for="tester-target">Target URL or identifier <span aria-hidden="true">· optional</span></label>
            <input class="input" id="tester-target" name="target" type="text" maxlength="500" placeholder="https://example.com or github.com/org/repo" value="${esc(data.target || "")}" ${disabled} />
            <p class="field-hint">Only public http(s) URLs can be fetched. Add a URL with a private or reserved address and the tester refuses to fetch it.</p>
          </div>
          <div class="field span-2">
            <label for="tester-description">What should the review focus on?</label>
            <textarea class="textarea" id="tester-description" name="description" maxlength="6000" minlength="12" required placeholder="Describe the target, its users, what is sensitive, and what you want to learn." ${disabled}>${esc(data.description || "")}</textarea>
          </div>
          <div class="field span-2">
            <label for="tester-source">Source or artifact <span aria-hidden="true">· optional</span></label>
            <textarea class="textarea" id="tester-source" name="source" maxlength="20000" placeholder="Paste selected code, config, README, or requirements. Do not paste secrets or production credentials." ${disabled}>${esc(data.source || "")}</textarea>
            <p class="field-hint">The source is treated as untrusted evidence. Keep secrets out of this field.</p>
          </div>
          <div class="field span-2">
            <label class="mode-option tester-fetch-option">
              <input type="checkbox" name="fetch" ${checked} ${disabled} />
              <span><strong>Passively fetch a public URL</strong><small>When the target is a public http(s) URL, collect response headers, visible page text, and deterministic checks. No crawling or active probing.</small></span>
            </label>
          </div>
          <div class="field span-2">
            <span class="label">Review mode</span>
            <div class="mode-options" role="radiogroup" aria-label="Review mode">
              <label class="mode-option">
                <input type="radio" name="mode" value="auto" checked />
                <span><strong>Best available</strong><small>Use each model's official provider first${fallbackReady ? `, then ${fallback} fallback` : ""}; otherwise the drill engine. ${liveCount} of ${total} models have a live route.</small></span>
              </label>
              <label class="mode-option">
                <input type="radio" name="mode" value="demo" />
                <span><strong>Drill only</strong><small>Run the local tester simulation without fetching the target or contacting any model provider.</small></span>
              </label>
            </div>
          </div>
        </div>
        <div class="form-actions">
          <div class="form-note"><span class="status-dot"></span><span>Passive, advisory review. No exploitation, scan, or write action is performed.</span></div>
          <button class="btn btn-primary" id="tester-submit" type="submit"><span>${existing ? "Review again" : "Run the tester"}</span>${ICON_ARROW}</button>
        </div>
      </form>`;

    const samples = state.testerMeta.samples || [];
    $("#tester-sample-list").innerHTML = samples.length
      ? samples
          .map(
            (sample, index) => `<button class="sample-btn" type="button" data-action="load-tester-sample" data-sample-index="${index}">
              <strong>${esc(sample.label)}</strong><span>${esc(kinds[sample.kind] || testerLabel(state.testerMeta.kinds, sample.kind))} · ${esc(scopes[sample.scope] || testerLabel(state.testerMeta.scopes, sample.scope))}</span>
            </button>`,
          )
          .join("")
      : emptyState("No sample targets", "Describe your own target in the form instead.");
    renderTesterHistory();
  }

  function readTesterForm(form) {
    const elements = form.elements;
    return {
      title: elements.title.value.trim(),
      kind: elements.kind.value,
      target: elements.target.value.trim(),
      scope: elements.scope.value,
      description: elements.description.value.trim(),
      source: elements.source.value.trim(),
      fetch: Boolean(elements.fetch?.checked),
      mode: elements.mode.value,
    };
  }

  function fillTesterSample(form, sample) {
    const elements = form.elements;
    elements.title.value = sample.title || "";
    elements.kind.value = sample.kind || "website";
    elements.target.value = sample.target || "";
    elements.scope.value = sample.scope || "all";
    elements.description.value = sample.description || "";
    elements.source.value = sample.source || "";
    if (elements.fetch) elements.fetch.checked = Boolean(sample.fetch);
    form.querySelector('input[name="mode"][value="auto"]')?.focus();
    $("#tester-title")?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  async function submitTester(form) {
    if (state.testerSubmitting) return;
    const data = readTesterForm(form);
    const existing = form.dataset.existing === "true" && state.route.id;
    if (!existing) {
      if (data.title.length < 3) {
        toast("Give the review a title of at least 3 characters.", "error");
        $("#tester-title")?.focus();
        return;
      }
      if (data.description.length < 12) {
        toast("Add a description of at least 12 characters so the models have something to review.", "error");
        $("#tester-description")?.focus();
        return;
      }
    }
    const submitButton = $("#tester-submit");
    state.testerSubmitting = true;
    if (submitButton) submitButton.disabled = true;
    showCouncilOverlay(data.title || "Existing target", data.mode, "tester");
    try {
      let targetId = existing;
      if (!targetId) {
        const created = await api("tester/targets", {
          method: "POST",
          body: JSON.stringify({
            title: data.title,
            kind: data.kind,
            target: data.target,
            scope: data.scope,
            description: data.description,
            source: data.source,
            fetch: data.fetch,
          }),
        });
        targetId = created.target.id;
      }
      const result = await api(`tester/targets/${encodeURIComponent(targetId)}/review`, {
        method: "POST",
        body: JSON.stringify({ mode: data.mode }),
      });
      hideCouncilOverlay();
      await refreshCore().catch(() => {});
      toast("The tester has returned a review.", "success");
      window.location.hash = `#/tester-run/${encodeURIComponent(result.run.id)}`;
    } catch (error) {
      hideCouncilOverlay();
      toast(error.message || "The tester could not complete the review.", "error");
    } finally {
      state.testerSubmitting = false;
      const currentButton = $("#tester-submit");
      if (currentButton) currentButton.disabled = false;
    }
  }

  function findingSeverityBadge(severity) {
    return `<span class="badge badge-sev-${esc(severity || "medium")}">${esc(cap(severity || "medium"))}</span>`;
  }

  function renderTesterRun(run) {
    const target = run.target || {};
    const evidence = run.evidence || {};
    const synthesis = run.synthesis || {};
    const stats = synthesis.stats || {};
    const findings = synthesis.findings || [];
    const tests = synthesis.tests || [];
    const improvements = synthesis.improvements || [];
    const contributions = run.contributions || [];
    const checks = evidence.checks || {};
    const mode = run.mode || "demo";
    const missingHeaders = checks.missing_security_headers || [];
    const evidenceFacts = evidence.fetched
      ? `<span><b>Fetched</b> ${esc(evidence.final_url || evidence.url)}</span>
         <span><b>Status</b> ${esc(evidence.status ?? "—")}</span>
         <span><b>Title</b> ${esc(evidence.title || "—")}</span>`
      : `<span><b>Evidence</b> ${esc(evidence.error || "No passive fetch was performed.")}</span>`;
    const evidenceDetail = evidence.fetched
      ? `<div class="tester-evidence-grid">
          <div><h4>Missing security headers</h4>${missingHeaders.length ? `<ul class="caveat-list">${missingHeaders.map((item) => `<li>${esc(item)}</li>`).join("")}</ul>` : `<p>All tracked headers were present.</p>`}</div>
          <div><h4>Cookie notes</h4>${(checks.cookie_notes || []).length ? `<ul class="caveat-list">${checks.cookie_notes.map((item) => `<li>${esc(item)}</li>`).join("")}</ul>` : `<p>No cookie issues were observed.</p>`}</div>
          <div><h4>Page signals</h4><p>${esc(checks.forms ?? 0)} forms · ${esc(checks.images ?? 0)} images · ${esc(checks.images_without_alt ?? 0)} without alt text · ${esc(checks.insecure_resources?.length ?? 0)} insecure resources.</p></div>
        </div>
        ${evidence.text_excerpt ? `<details class="expert-more"><summary>Visible page text</summary><div class="expert-body"><p>${esc(evidence.text_excerpt)}</p></div></details>` : ""}`
      : "";
    const findingRows = findings.length
      ? findings
          .map(
            (item) => `<div class="finding-item">
              <div class="finding-top"><h3 class="finding-title">${esc(item.title || "Finding")}</h3>${findingSeverityBadge(item.severity)}</div>
              ${item.detail ? `<p class="finding-detail">${esc(item.detail)}</p>` : ""}
              ${item.recommendation ? `<p class="finding-detail"><b>Recommendation:</b> ${esc(item.recommendation)}</p>` : ""}
              ${supporterChips(item.supporters, "Raised by")}
            </div>`,
          )
          .join("")
      : `<p class="finding-detail">No findings were merged.</p>`;
    const testRows = tests.length
      ? tests
          .map(
            (item) => `<li class="playbook-item">
              <span class="playbook-num">${esc((item.category || "test").slice(0, 2).toUpperCase())}</span>
              <div>
                <div class="playbook-top"><p class="playbook-action">${esc(item.name || "Test")}</p><span class="priority priority-${esc(item.priority || "medium")}">${esc(cap(item.priority || "medium"))}</span></div>
                <p class="playbook-rationale">${esc(item.how_to_test || "")}</p>
                ${item.expected ? `<p class="playbook-rationale"><b>Healthy result:</b> ${esc(item.expected)}</p>` : ""}
                ${supporterChips(item.supporters, "From")}
              </div>
            </li>`,
          )
          .join("")
      : `<li class="playbook-item"><span class="playbook-num">—</span><p class="playbook-action">No safe tests were proposed.</p></li>`;
    const improvementRows = improvements.length
      ? improvements
          .map(
            (item) => `<div class="finding-item">
              <div class="finding-top"><h3 class="finding-title">${esc(item.title || "Improvement")}</h3><span class="priority priority-${esc(item.priority || "medium")}">${esc(cap(item.priority || "medium"))}</span></div>
              ${item.detail ? `<p class="finding-detail">${esc(item.detail)}</p>` : ""}
              ${supporterChips(item.supporters, "From")}
            </div>`,
          )
          .join("")
      : `<p class="finding-detail">No improvement opportunities were recorded.</p>`;
    const contributionCards = contributions
      .map((item) => {
        const review = item.review || {};
        const badge = item.status === "error" ? `<span class="badge">Unavailable</span>` : `${modeBadge(item.mode || "demo")}${item.fallback ? `<span class="badge badge-fallback">${esc(item.provider || "Fallback")} fallback</span>` : ""}`;
        const body = item.status === "ok" && review.summary
          ? `<p class="expert-summary">${esc(review.summary)}</p>
             <div class="expert-stats"><span><b>${esc((review.findings || []).length)}</b> findings</span><span><b>${esc((review.tests || []).length)}</b> tests</span><span><b>${esc((review.improvements || []).length)}</b> improvements</span></div>
             ${item.note ? `<p class="expert-note">${esc(item.note)}</p>` : ""}
             <details class="expert-more"><summary>Read this model's review</summary><div class="expert-body">
               ${(review.findings || []).map((finding) => `<div><h4>${esc(finding.category)} · ${esc(finding.title)}</h4><p>${esc(finding.detail || "")}</p></div>`).join("")}
               ${(review.caveats || []).length ? `<div><h4>Caveats</h4><ul class="caveat-list">${review.caveats.map((caveat) => `<li>${esc(caveat)}</li>`).join("")}</ul></div>` : ""}
             </div></details>`
          : `<div class="expert-error">${esc(item.error || "This model did not return a review.")}</div>`;
        return `<article class="expert-card" style="${gemStyle(item)}">
          <div class="expert-head">
            <span class="expert-gem" aria-hidden="true">${providerGlyph(item)}</span>
            <div><h3 class="expert-name">${esc(item.name)}</h3><div class="expert-role">${esc(item.role)}</div></div>
            <div class="expert-head-badges">${badge}</div>
          </div>
          ${body}
        </article>`;
      })
      .join("");
    const caveatsHtml = (synthesis.caveats || []).length
      ? `<details class="run-caveats"><summary>Assumptions &amp; caveats · ${synthesis.caveats.length}</summary><ul class="caveat-list">${synthesis.caveats.map((caveat) => `<li>${esc(caveat)}</li>`).join("")}</ul></details>`
      : "";
    $("#tester-run-detail").innerHTML = `
      <div class="run-topline">
        <a class="back-link" href="#/tester"><span aria-hidden="true">←</span> Tester</a>
        <div class="badge-row">${modeBadge(mode)}<span class="badge">${esc(formatDateTime(run.created_at))}</span>${run.failed_count ? `<span class="badge">${esc(run.failed_count)} unavailable</span>` : ""}</div>
      </div>
      <header class="run-head">
        <span class="eyebrow">Tester report · ${esc(target.kind_label || testerLabel(state.testerMeta.kinds, target.kind))} · ${esc(target.scope_label || testerLabel(state.testerMeta.scopes, target.scope))}</span>
        <h1 class="run-verdict-title" id="tester-run-heading">${esc(target.title || "Review report")}</h1>
        <div class="run-meta-row">
          <span class="badge">${esc(stats.reviewers ?? 0)} reviewers</span>
          <span class="badge">${esc(stats.findings ?? 0)} findings</span>
          <span class="badge">${esc(stats.tests ?? 0)} safe tests</span>
          <span class="badge">${esc(stats.improvements ?? 0)} improvements</span>
        </div>
      </header>
      <div class="run-grid tester-run-grid">
        <section class="panel fusion-panel" aria-label="Tester synthesis">
          <div class="fusion-label"><span class="status-dot"></span><span>Council synthesis · passive and advisory</span></div>
          <div class="coalition-first">${esc(synthesis.headline || "Review report")}</div>
          <p class="run-narrative coalition-narrative">${esc(synthesis.narrative || "")}</p>
          <div class="coalition-facts">
            <span><b>${esc(stats.security ?? 0)}</b> security</span>
            <span><b>${esc(stats.quality ?? 0)}</b> quality</span>
            <span><b>${esc(stats.improvements ?? 0)}</b> improvements</span>
            <span><b>${esc(stats.tests ?? 0)}</b> tests</span>
          </div>
        </section>
        <aside class="panel">
          <div class="panel-head"><div><span class="eyebrow">The target</span><h2>What the council reviewed</h2></div></div>
          <p class="question-copy">${esc(target.description || "")}</p>
          ${target.target ? `<p class="question-context"><b>Target</b>${esc(target.target)}</p>` : ""}
          ${target.source ? `<details class="expert-more"><summary>Supplied source · ${esc(target.source.length)} chars</summary><div class="expert-body"><p>${esc(target.source)}</p></div></details>` : ""}
        </aside>
      </div>
      <section class="panel tester-evidence" aria-label="Passive evidence">
        <div class="panel-head"><div><span class="eyebrow">Evidence</span><h2>What was collected passively</h2></div><span class="badge">${evidence.fetched ? "Fetched" : "Not fetched"}</span></div>
        <p class="tester-evidence-facts">${evidenceFacts}</p>
        ${evidenceDetail}
      </section>
      <div class="run-grid">
        <section class="panel" aria-label="Findings">
          <div class="panel-head"><div><span class="eyebrow">Findings</span><h2>What the council sees</h2></div><span class="badge">${findings.length} merged</span></div>
          <div class="finding-list">${findingRows}</div>
        </section>
        <section class="panel" aria-label="Safe test plan">
          <div class="panel-head"><div><span class="eyebrow">Test plan</span><h2>Safe tests a human can run</h2></div><span class="badge">${tests.length} tests</span></div>
          <ol class="playbook-list">${testRows}</ol>
        </section>
      </div>
      <section class="panel" aria-label="Improvements">
        <div class="panel-head"><div><span class="eyebrow">Improvements</span><h2>Opportunities worth pursuing</h2></div><span class="badge">${improvements.length} merged</span></div>
        <div class="finding-list">${improvementRows}</div>
      </section>
      <section class="expert-section" aria-labelledby="tester-models-heading">
        <div class="section-head">
          <div><span class="eyebrow">Every model contributed</span><h2 id="tester-models-heading">${contributions.length} independent reviews</h2></div>
          <p>Each card shows the review that model returned before the fusion core merged it. Nothing was discarded to make the report look unanimous.</p>
        </div>
        <div class="expert-grid">${contributionCards}</div>
        ${caveatsHtml}
      </section>
      <div class="advisory-strip"><span class="status-dot"></span><span>${esc(target.title || "Review report")} · Tester record ${esc(run.id || "")}. Passive, advisory review only. Verify findings before changing production systems.</span></div>
    `;
  }

  async function loadTesterRun(runId) {
    state.testerRunLoading = true;
    state.testerRun = null;
    state.testerRunError = null;
    $("#tester-run-detail").innerHTML = `<div class="loading-block">Merging the tester report…</div>`;
    try {
      const response = await api(`tester/runs/${encodeURIComponent(runId)}`);
      if (state.route.name !== "testerRun" || state.route.id !== runId) return;
      state.testerRunLoading = false;
      state.testerRun = response.run;
      renderTesterRun(response.run);
      const target = response.run.target || {};
      const eyebrow = $("#page-eyebrow");
      const title = $("#page-title");
      if (eyebrow) eyebrow.textContent = "Tester report";
      if (title) title.textContent = clip(target.title || "Review report", 46);
      document.title = `${target.title || "Review report"} — Infinity`;
    } catch (error) {
      if (state.route.name !== "testerRun" || state.route.id !== runId) return;
      state.testerRunLoading = false;
      state.testerRunError = error.message;
      $("#tester-run-detail").innerHTML = `<div class="run-topline"><a class="back-link" href="#/tester"><span aria-hidden="true">←</span> Tester</a></div>${emptyState("Tester report unavailable", error.message || "The review could not be loaded.")}`;
    }
  }

  /* ── incidents view ───────────────────────────────────────────────────── */

  function latestRunForIncident(incidentId) {
    return state.runs.find((run) => run.incident_id === incidentId) || null;
  }

  function renderIncidents() {
    const counts = { all: state.incidents.length };
    STATUSES.forEach((status) => {
      counts[status] = state.incidents.filter((item) => item.status === status).length;
    });
    $("#incident-filters").innerHTML = ["all", ...STATUSES]
      .map((filter) => {
        const label = filter === "all" ? "All" : cap(filter);
        return `<button class="filter-chip${state.incidentFilter === filter ? " active" : ""}" type="button" data-action="filter-incidents" data-filter="${esc(filter)}" aria-pressed="${state.incidentFilter === filter}">${esc(label)} · ${counts[filter]}</button>`;
      })
      .join("");
    renderIncidentList();
  }

  function renderIncidentList() {
    const query = state.incidentSearch.trim().toLowerCase();
    const items = state.incidents.filter((incident) => {
      if (state.incidentFilter !== "all" && incident.status !== state.incidentFilter) return false;
      if (!query) return true;
      return [incident.title, incident.asset, incident.kind_label, KIND_LABELS[incident.kind], ...(incident.indicators || [])]
        .filter(Boolean)
        .some((value) => String(value).toLowerCase().includes(query));
    });
    const list = $("#incident-list");
    if (!items.length) {
      list.innerHTML = emptyState(
        state.incidentSearch ? "No matching signals" : "Nothing in this view",
        state.incidentSearch ? "Try a different search term or clear the filter." : "Try another status filter, or start a new analysis.",
      );
      return;
    }
    list.innerHTML = items
      .map((incident) => {
        const latest = latestRunForIncident(incident.id);
        const expanded = state.expandedIncident === incident.id;
        const indicators = incident.indicators || [];
        const description = String(incident.description || "");
        const truncated = description.length > 280;
        const excerpt = truncated ? `${description.slice(0, 280).trimEnd()}…` : description;
        return `<article class="incident-card">
          <div class="incident-card-top">
            <div class="badge-row">${severityBadge(incident.severity)}${kindBadge(incident.kind)}${latest ? `<span class="badge">${esc(cap(latest.mode || "demo"))} run</span>` : ""}</div>
            <label class="sr-only" for="status-${esc(incident.id)}">Status for ${esc(incident.title)}</label>
            <select class="status-select" id="status-${esc(incident.id)}" data-incident-status="${esc(incident.id)}">${optionTags(STATUSES, { open: "Open", triaging: "Triaging", contained: "Contained", closed: "Closed" }, incident.status)}</select>
          </div>
          <h3 class="incident-title">${esc(incident.title)}</h3>
          <p class="incident-asset">${esc(incident.asset || "No asset recorded")}</p>
          <p class="incident-desc">${esc(excerpt)}</p>
          <div class="incident-actions">
            <a class="btn btn-primary btn-tiny" href="#/council/${encodeURIComponent(incident.id)}">Convene council ${ICON_ARROW}</a>
            <button class="btn btn-ghost btn-tiny" type="button" data-action="toggle-incident" data-incident="${esc(incident.id)}" aria-expanded="${expanded}">${expanded ? "Hide details" : "Details"}</button>
            ${latest ? `<a class="btn btn-ghost btn-tiny" href="#/run/${encodeURIComponent(latest.id)}">Latest verdict ${ICON_ARROW}</a>` : ""}
          </div>
          ${
            expanded
              ? `<div class="incident-detail">
                  <div><h4>Created</h4><p>${esc(formatDateTime(incident.created_at))} · ${esc(formatTimeAgo(incident.created_at))}</p></div>
                  ${truncated ? `<div><h4>Full description</h4><p>${esc(description)}</p></div>` : ""}
                  <div><h4>Indicators</h4>${indicators.length ? `<div class="indicator-chips">${indicators.map((value) => `<span class="indicator-chip">${esc(value)}</span>`).join("")}</div>` : `<p>No indicators supplied.</p>`}</div>
                  <div><h4>Latest council</h4>${latest ? `<p>${esc(latest.verdict_label || "Verdict")} · ${pct(latest.confidence)}% confidence · ${esc(modeMeta[latest.mode]?.label || cap(latest.mode || "demo"))} · ${esc(formatTimeAgo(latest.created_at))}</p>` : `<p>No council session has been convened on this signal yet.</p>`}</div>
                </div>`
              : ""
          }
        </article>`;
      })
      .join("");
  }

  async function updateIncidentStatus(select, incidentId) {
    const previous = state.incidents.find((item) => item.id === incidentId)?.status;
    const nextStatus = select.value;
    select.disabled = true;
    try {
      await api(`incidents/${encodeURIComponent(incidentId)}`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });
      toast(`Incident marked ${nextStatus}.`, "success");
      await refreshCore();
      if (state.route.name === "incidents") renderIncidents();
    } catch (error) {
      toast(error.message || "Could not update the incident.", "error");
      if (previous) select.value = previous;
      select.disabled = false;
    }
  }

  /* ── run detail ───────────────────────────────────────────────────────── */

  function renderExpert(expert, fusion) {
    const style = gemStyle(expert);
    const mode = expert.mode || "demo";
    const badges =
      expert.status === "error"
        ? `<span class="badge">Unavailable</span>`
        : `${modeBadge(mode)}${expert.fallback ? `<span class="badge badge-fallback">${esc(expert.provider || "Fallback")} fallback</span>` : ""}`;
    const head = `<div class="expert-head">
      <span class="expert-gem" aria-hidden="true">${providerGlyph(expert)}</span>
      <div><h3 class="expert-name">${esc(expert.name)}</h3><div class="expert-role">${esc(expert.role)}</div></div>
      <div class="expert-head-badges">${badges}</div>
    </div>`;
    if (expert.status === "error" || !expert.analysis) {
      return `<article class="expert-card" style="${style}">${head}<div class="expert-error">${esc(expert.error || "This model did not return an analysis.")}</div></article>`;
    }
    const analysis = expert.analysis;
    const findings = analysis.findings || [];
    const actions = analysis.recommended_actions || [];
    const indicators = analysis.indicators || [];
    const caveats = analysis.caveats || [];
    const dissenting = analysis.verdict && fusion.verdict && analysis.verdict !== fusion.verdict;
    const usage = expert.usage || {};
    const tokenCount = (Number(usage.input_tokens) || 0) + (Number(usage.output_tokens) || 0);
    const stats = [
      `<span><b>Provider</b> ${esc(expert.provider || "")}</span>`,
      `<span><b>Weight</b> ${pct(expert.weight)}%</span>`,
      `<span><b>Confidence</b> ${pct(analysis.confidence)}%</span>`,
      `<span><b>Latency</b> ${esc(formatDuration(expert.latency_ms))}</span>`,
      tokenCount > 0 ? `<span><b>Tokens</b> ${formatCount(tokenCount)}</span>` : "",
    ]
      .filter(Boolean)
      .join("");
    const findingsHtml = findings.length
      ? findings.map((finding) => `<div class="expert-finding"><strong>${esc(finding.title || "Finding")}</strong><p>${esc(finding.detail || "")}</p></div>`).join("")
      : `<p>No findings supplied.</p>`;
    const actionsHtml = actions.length
      ? `<div><h4>Recommended actions</h4><ul class="expert-actions">${actions.map((action) => `<li><b>${esc(PRIORITY_LABELS[action.priority] || cap(action.priority || "medium"))}</b>${esc(action.action || "")}</li>`).join("")}</ul></div>`
      : "";
    const indicatorsHtml = indicators.length
      ? `<div><h4>Indicators</h4><div class="indicator-chips">${indicators.map(indicatorChip).join("")}</div></div>`
      : "";
    const caveatsHtml = caveats.length
      ? `<div><h4>Assumptions & caveats</h4><ul class="caveat-list">${caveats.map((caveat) => `<li>${esc(caveat)}</li>`).join("")}</ul></div>`
      : "";
    return `<article class="expert-card" style="${style}">
      ${head}
      <div class="expert-verdict-line">
        <p class="expert-verdict">${esc(analysis.verdict_label || analysis.verdict || "Verdict")}</p>
        ${dissenting ? `<span class="badge badge-dissent">Dissent</span>` : ""}
      </div>
      <p class="expert-summary">${esc(analysis.summary || "No summary supplied.")}</p>
      <div class="expert-stats">${stats}<span><b>Model</b> ${esc(expert.model || "")}</span></div>
      ${expert.note ? `<p class="expert-note">${esc(expert.note)}</p>` : ""}
      <details class="expert-more">
        <summary>Read the full analysis</summary>
        <div class="expert-body">
          <div><h4>Reasoning</h4><p>${esc(analysis.reasoning || "No reasoning supplied.")}</p></div>
          <div><h4>Findings</h4>${findingsHtml}</div>
          ${actionsHtml}
          ${indicatorsHtml}
          ${caveatsHtml}
        </div>
      </details>
    </article>`;
  }

  function renderRun(run) {
    const fusion = run.fusion || {};
    const routing = run.routing || {};
    const incident = run.incident || {};
    const experts = run.experts || [];
    const confidence = pct(fusion.confidence);
    const consensus = pct(fusion.consensus);
    const mode = run.mode || "demo";
    const usage = run.usage || {};
    const tokens = (Number(usage.input_tokens) || 0) + (Number(usage.output_tokens) || 0);
    const weights = routing.weights || [];
    const findings = fusion.findings || [];
    const actions = fusion.recommended_actions || [];
    const disagreements = fusion.disagreements || [];

    const weightRows = weights
      .map(
        (weight) => `<div class="weight-row" title="${esc(weight.reason || "")}">
          <span class="weight-gem" aria-hidden="true">${providerGlyph(weight)}</span>
          <div class="weight-main">
            <div class="weight-line"><span class="weight-name">${esc(weight.name)}</span><span class="weight-fit">${esc(weight.matched_capability_label || "")} · fit ${pct(weight.fit)}%</span></div>
            <span class="weight-track"><span class="weight-fill" style="width:${Math.max(2, pct(weight.weight))}%"></span></span>
          </div>
          <span class="weight-value">${pct(weight.weight)}%</span>
        </div>`,
      )
      .join("");

    const findingRows = findings.length
      ? findings
          .map(
            (finding) => `<div class="finding-item">
              <div class="finding-top"><h3 class="finding-title">${esc(finding.title || "Finding")}</h3><span class="finding-confidence">${pct(finding.confidence)}% confidence</span></div>
              <p class="finding-detail">${esc(finding.detail || "")}</p>
              ${(finding.supporters || []).length ? `<div class="support-row"><span class="support-label">Supported by</span>${finding.supporters.map((supporter) => `<span class="support-chip" style="${gemStyle(supporter)}">${miniGem(supporter)}${esc(supporter.name)}</span>`).join("")}</div>` : ""}
            </div>`,
          )
          .join("")
      : `<p class="finding-detail">No findings were returned.</p>`;

    const actionRows = actions.length
      ? actions
          .map(
            (action, index) => `<li class="playbook-item">
              <span class="playbook-num">${String(index + 1).padStart(2, "0")}</span>
              <div>
                <div class="playbook-top"><p class="playbook-action">${esc(action.action || "")}</p>${priorityBadge(action.priority)}</div>
                ${action.rationale ? `<p class="playbook-rationale">${esc(action.rationale)}</p>` : ""}
                ${(action.supporters || []).length ? `<div class="support-row"><span class="support-label">From</span>${action.supporters.slice(0, 5).map((supporter) => `<span class="support-chip" style="${gemStyle(supporter)}">${miniGem(supporter)}${esc(supporter.name)}</span>`).join("")}</div>` : ""}
              </div>
            </li>`,
          )
          .join("")
      : `<li class="playbook-item"><span class="playbook-num">—</span><p class="playbook-action">No playbook steps were proposed.</p></li>`;

    const disagreementHtml = disagreements.length
      ? `<div class="disagreement-list">${disagreements
          .map(
            (item) => `<article class="disagreement-card" style="${gemStyle(item)}">
              <div class="disagreement-head">${miniGem(item)}<span class="disagreement-name">${esc(item.name)}</span><span class="badge" style="margin-left:auto">${pct(item.confidence)}% confident</span></div>
              <p class="disagreement-verdict">${esc(item.verdict_label || item.verdict || "Different verdict")}</p>
              <p>${esc(item.summary || "")}</p>
            </article>`,
          )
          .join("")}</div>`
      : `<div class="unanimous-note"><span class="status-dot"></span><span>All ${fusion.analyst_count ?? experts.length} analysts landed on the same verdict. Their caveats and confidence still differ — read those before acting.</span></div>`;

    const caveats = fusion.caveats || [];
    const caveatsHtml = caveats.length
      ? `<details class="run-caveats"><summary>Assumptions &amp; caveats · ${caveats.length}</summary><ul class="caveat-list">${caveats.map((caveat) => `<li>${esc(caveat)}</li>`).join("")}</ul></details>`
      : "";

    $("#run-detail").innerHTML = `
      <div class="run-topline">
        <a class="back-link" href="#/incidents"><span aria-hidden="true">←</span> Incident queue</a>
        <div class="badge-row">${severityBadge(fusion.severity || incident.severity)}${modeBadge(mode)}<span class="badge">${esc(formatDateTime(run.created_at))}</span></div>
      </div>
      <header class="run-head">
        <span class="eyebrow">Council verdict · ${esc(routing.kind_label || KIND_LABELS[incident.kind] || "Signal")}</span>
        <h1 class="run-verdict-title" id="run-heading">${esc(fusion.verdict_label || "Verdict")}</h1>
        <div class="run-meta-row">
          <span class="badge">${esc(incident.asset || "No asset recorded")}</span>
          <span class="badge">${esc(incident.title || "Incident")}</span>
          <span class="badge">${esc(incident.id || "")}</span>
        </div>
      </header>

      <div class="run-grid">
        <section class="panel fusion-panel" aria-label="Fusion core verdict">
          <div class="fusion-label"><span class="status-dot"></span><span>Fusion core · ${fusion.analyst_count ?? experts.length} analysts · ${esc(formatDuration(run.duration_ms))}</span></div>
          <p class="run-narrative">${esc(fusion.narrative || "The council returned a verdict.")}</p>
          <div class="ring-row">
            ${ring(confidence, "Confidence", "var(--accent)")}
            ${ring(consensus, "Consensus", "var(--accent-2)")}
            <div class="ring-copy">
              <strong>${esc(fusion.aligned_count ?? "—")} of ${esc(fusion.analyst_count ?? "—")} models behind this verdict</strong>
              <p>Confidence is the weighted average of each model's confidence, discounted when the council is split. Consensus is the routing weight that agrees on the verdict.${fusion.contested ? " This verdict is contested — read the dissent before acting." : ""}</p>
            </div>
          </div>
        </section>

        <aside class="run-aside">
          <section class="panel" aria-label="Incident facts">
            <div class="panel-head"><div><span class="eyebrow">At a glance</span><h2>What the council sees</h2></div></div>
            <div class="fact-grid">
              <div class="fact"><span class="fact-label">Attack stage</span><span class="fact-value">${esc(fusion.attack_stage || "Unclear")}</span></div>
              <div class="fact"><span class="fact-label">Severity</span><span class="fact-value">${esc(cap(fusion.severity || incident.severity || "medium"))}</span></div>
              <div class="fact"><span class="fact-label">Data sensitivity</span><span class="fact-value">${esc(cap(routing.sensitivity || incident.sensitivity || "medium"))}</span></div>
              <div class="fact"><span class="fact-label">Run mode</span><span class="fact-value">${esc(modeMeta[mode]?.label || "Drill mode")}</span></div>
              <div class="fact"><span class="fact-label">Failed experts</span><span class="fact-value">${esc(run.failed_count ?? 0)}</span></div>
              <div class="fact"><span class="fact-label">Usage</span><span class="fact-value">${tokens > 0 ? `${formatCount(tokens)} tokens` : "Drill · no provider tokens"}</span></div>
            </div>
            <p class="root-cause"><b>Likely root cause</b>${esc(fusion.root_cause || "Not established from the supplied evidence.")}</p>
          </section>

          <section class="panel" aria-label="Mixture weights">
            <div class="panel-head"><div><span class="eyebrow">Mixture weights</span><h2>Who carried the signal</h2></div></div>
            <p class="panel-hint">All models responded. These weights show influence on the fusion, not certainty. ${esc(routing.mixture || "")}</p>
            <div class="weight-list">${weightRows}</div>
          </section>
        </aside>
      </div>

      <div class="run-grid">
        <section class="panel" aria-label="Merged findings">
          <div class="panel-head"><div><span class="eyebrow">Shared evidence</span><h2>What holds up across the council</h2></div><span class="badge">${findings.length} merged</span></div>
          <div class="finding-list">${findingRows}</div>
        </section>
        <section class="panel" aria-label="Recommended playbook">
          <div class="panel-head"><div><span class="eyebrow">Human decision required</span><h2>Recommended playbook</h2></div><span class="badge">${actions.length} steps</span></div>
          <ol class="playbook-list">${actionRows}</ol>
          <div class="advisory-strip"><span class="status-dot"></span><span>Advisory only. No containment action has been executed. Approve, adapt, or reject each step through your own incident process.</span></div>
        </section>
      </div>

      <section class="panel disagreement-panel" aria-label="Disagreements">
        <div class="panel-head"><div><span class="eyebrow">Dissent, preserved</span><h2>Where the models disagree</h2></div><span class="badge">${disagreements.length ? `${disagreements.length} dissenting` : "Unanimous"}</span></div>
        ${disagreementHtml}
      </section>

      <section class="expert-section" aria-labelledby="experts-heading">
        <div class="section-head">
          <div><span class="eyebrow">Every read</span><h2 id="experts-heading">Every model, in its own words</h2></div>
          <p>Expand a card for the full reasoning, individual findings, action recommendations, and caveats. Dissent is a feature, not a bug.</p>
        </div>
        <div class="expert-grid">${experts.map((expert) => renderExpert(expert, fusion)).join("")}</div>
        ${caveatsHtml}
      </section>

      <div class="advisory-strip"><span class="status-dot"></span><span>${esc(incident.title || "Incident")} · ${esc(incident.id || "")} · Council record ${esc(run.id || "")}. This assessment is advisory; validate it against your own telemetry, change records, and response plan.</span></div>
    `;
  }

  async function loadRun(runId) {
    state.runLoading = true;
    state.run = null;
    state.runError = null;
    $("#run-detail").innerHTML = `<div class="loading-block">Opening the council record…</div>`;
    try {
      const response = await api(`runs/${encodeURIComponent(runId)}`);
      if (state.route.name !== "run" || state.route.id !== runId) return;
      state.run = response.run;
      state.runLoading = false;
      renderRun(response.run);
      const eyebrow = $("#page-eyebrow");
      const title = $("#page-title");
      if (eyebrow) eyebrow.textContent = "Council verdict";
      if (title) title.textContent = response.run.fusion?.verdict_label || "Verdict";
      document.title = `${response.run.fusion?.verdict_label || "Verdict"} — Infinity`;
    } catch (error) {
      if (state.route.name !== "run" || state.route.id !== runId) return;
      state.runLoading = false;
      state.runError = error.message;
      $("#run-detail").innerHTML = `<div class="run-topline"><a class="back-link" href="#/incidents"><span aria-hidden="true">←</span> Incident queue</a></div>${emptyState("Council record unavailable", error.message || "The run could not be loaded.")}`;
    }
  }

  /* ── open council: coalition plan view ────────────────────────────────── */

  function supporterChips(supporters, label = "Reinforced by") {
    if (!Array.isArray(supporters) || !supporters.length) return "";
    return `<div class="support-row"><span class="support-label">${esc(label)}</span>${supporters
      .map((supporter) => `<span class="support-chip" style="${gemStyle(supporter)}">${miniGem(supporter)}${esc(supporter.name)}</span>`)
      .join("")}</div>`;
  }

  function coalitionBand(contributions, stats) {
    const usable = (contributions || []).filter((item) => item.offer_status === "ok");
    const members = usable
      .map(
        (item) => `<span class="coalition-member" style="${gemStyle(item)}" title="${esc(item.role)}"><span class="mini-gem">${providerGlyph(item)}</span><span>${esc(item.name)}</span></span>`,
      )
      .join("");
    return `<div class="coalition-band" aria-label="Every contributor, one shared plan">
      <div class="coalition-members">${members}</div>
      <span class="coalition-band-arrow" aria-hidden="true">→</span>
      <div class="coalition-target"><span>One shared plan</span><strong>${esc(stats.steps ?? 0)} moves · ${esc(stats.round2_contributions ?? 0)} second-round additions</strong></div>
    </div>`;
  }

  function renderCoalitionContribution(contribution) {
    const style = gemStyle(contribution);
    const offer = contribution.offer;
    const integration = contribution.integration;
    const integrationOk = contribution.integration_status === "ok" && integration;
    const offerBadge = modeBadge(contribution.offer_mode || "demo");
    const integrationBadge =
      integrationOk && contribution.integration_mode !== contribution.offer_mode ? modeBadge(contribution.integration_mode) : "";
    const offerProvider = contribution.offer_provider || contribution.provider || "";
    const offerModel = contribution.offer_model || contribution.model || "";
    const integrationProvider = contribution.integration_provider || contribution.provider || "";
    const integrationModel = contribution.integration_model || contribution.model || "";
    const offerFallback = Boolean(contribution.offer_fallback);
    const integrationFallback = Boolean(integrationOk && contribution.integration_fallback);
    const fallbackBadge =
      offerFallback || integrationFallback
        ? `<span class="badge badge-fallback">${esc(offerFallback ? offerProvider : integrationProvider)} fallback</span>`
        : "";
    const head = `<div class="expert-head">
      <span class="expert-gem" aria-hidden="true">${providerGlyph(contribution)}</span>
      <div><h3 class="expert-name">${esc(contribution.name)}</h3><div class="expert-role">${esc(contribution.role)}</div></div>
      <div class="expert-head-badges">${offerBadge}${integrationBadge}${fallbackBadge}</div>
    </div>`;
    if (contribution.offer_status !== "ok" || !offer) {
      return `<article class="expert-card" style="${style}">${head}<div class="expert-error">${esc(contribution.offer_error || "This model did not return a round-one offer.")}</div></article>`;
    }

    const insights = offer.insights || [];
    const recommendations = offer.recommendations || [];
    const tradeoffs = offer.tradeoffs || [];
    const risks = offer.risks || [];
    const openQuestions = offer.open_questions || [];
    const caveats = offer.caveats || [];
    const integrationRefinements = integrationOk ? integration.refinements || [] : [];
    const integrationSafeguards = integrationOk ? integration.safeguards || [] : [];
    const integrationQuestions = integrationOk ? integration.open_questions || [] : [];
    const buildsOn = integrationOk ? integration.builds_on || [] : [];
    const stats = [
      `<span><b>Round one</b> ${esc(offerProvider)} · ${esc(offerModel)}${offerFallback ? " (fallback)" : ""}</span>`,
      integrationOk
        ? `<span><b>Round two</b> ${esc(integrationProvider)} · ${esc(integrationModel)}${integrationFallback ? " (fallback)" : ""}</span>`
        : "",
    ]
      .filter(Boolean)
      .join("");

    const insightsHtml = insights.length
      ? insights.map((item) => `<div class="expert-finding"><strong>${esc(item.title || "Insight")}</strong><p>${esc(item.detail || "")}</p></div>`).join("")
      : `<p>No separate insights were offered.</p>`;
    const recommendationsHtml = recommendations.length
      ? `<ul class="expert-actions">${recommendations.map((item) => `<li><b>${esc(phaseLabels()[item.phase] || cap(item.phase || "now"))}</b>${esc(item.step || "")}</li>`).join("")}</ul>`
      : "";
    const tradeoffsHtml = tradeoffs.length
      ? tradeoffs.map((item) => `<div class="expert-finding"><strong>${esc(item.choice || "Trade-off")}</strong><p>${esc(item.cost || "")}</p></div>`).join("")
      : "";
    const listHtml = (items) => (items.length ? `<ul class="caveat-list">${items.map((item) => `<li>${esc(item)}</li>`).join("")}</ul>` : "");
    const roundTwoHtml = integrationOk
      ? `<div class="round-two-block">
          <span class="round-two-label">Round two · building on the council</span>
          <p>${esc(integration.contribution || "")}</p>
          ${buildsOn.length ? `<div class="build-on-row">${buildsOn.map((item) => `<span class="build-on-chip"><b>${esc(item.gem || "Council")}</b>${esc(item.idea || "")}</span>`).join("")}</div>` : ""}
        </div>`
      : `<p class="expert-note">Round two was unavailable: ${esc(contribution.integration_error || "this model did not return a second-round contribution.")}</p>`;

    return `<article class="expert-card coalition-contribution" style="${style}">
      ${head}
      <div class="expert-verdict-line"><span class="round-two-label">Round one offer</span></div>
      <p class="expert-verdict">${esc(offer.headline || "Offer")}</p>
      <p class="expert-summary">${esc(offer.summary || "")}</p>
      <div class="expert-stats">${stats}</div>
      ${contribution.offer_note ? `<p class="expert-note">${esc(contribution.offer_note)}</p>` : ""}
      ${roundTwoHtml}
      <details class="expert-more">
        <summary>Read both rounds</summary>
        <div class="expert-body">
          <div><h4>Round-one reasoning</h4><p>${esc(offer.reasoning || "No reasoning supplied.")}</p></div>
          <div><h4>Round-one insights</h4>${insightsHtml}</div>
          ${recommendationsHtml ? `<div><h4>Recommended moves</h4>${recommendationsHtml}</div>` : ""}
          ${tradeoffsHtml ? `<div><h4>Trade-offs</h4>${tradeoffsHtml}</div>` : ""}
          ${risks.length ? `<div><h4>Risks</h4>${listHtml(risks)}</div>` : ""}
          ${openQuestions.length ? `<div><h4>Open questions</h4>${listHtml(openQuestions)}</div>` : ""}
          ${integrationOk && integrationRefinements.length ? `<div><h4>Round-two refinements</h4>${listHtml(integrationRefinements)}</div>` : ""}
          ${integrationOk && integrationSafeguards.length ? `<div><h4>Round-two safeguards</h4>${listHtml(integrationSafeguards)}</div>` : ""}
          ${integrationOk && integrationQuestions.length ? `<div><h4>Round-two open questions</h4>${listHtml(integrationQuestions)}</div>` : ""}
          ${caveats.length ? `<div><h4>Assumptions &amp; caveats</h4>${listHtml(caveats)}</div>` : ""}
        </div>
      </details>
    </article>`;
  }

  function renderDeliberationRun(run) {
    const synthesis = run.synthesis || {};
    const topic = run.deliberation || {};
    const contributions = run.contributions || [];
    const stats = synthesis.stats || {};
    const mode = run.mode || "demo";
    const domainText = topic.domain_label || domainLabel(topic.domain);
    const intentText = topic.intent_label || intentLabel(topic.intent);
    const steps = synthesis.steps || [];
    const insights = synthesis.insights || [];
    const tradeoffs = synthesis.tradeoffs || [];
    const risks = synthesis.risks || [];
    const refinements = synthesis.refinements || [];
    const safeguards = synthesis.safeguards || [];
    const openQuestions = synthesis.open_questions || [];
    const builds = synthesis.builds || [];
    const caveats = synthesis.caveats || [];

    const stepRows = steps.length
      ? steps
          .map(
            (item, index) => `<li class="playbook-item">
              <span class="playbook-num">${String(index + 1).padStart(2, "0")}</span>
              <div>
                <div class="playbook-top"><p class="playbook-action">${esc(item.step || "")}</p>${phaseBadge(item.phase, item.phase_label)}</div>
                ${item.rationale ? `<p class="playbook-rationale">${esc(item.rationale)}</p>` : ""}
                ${supporterChips(item.supporters, "Carried by")}
              </div>
            </li>`,
          )
          .join("")
      : `<li class="playbook-item"><span class="playbook-num">—</span><p class="playbook-action">The coalition did not agree on any concrete moves.</p></li>`;

    const insightRows = insights.length
      ? insights
          .map(
            (item) => `<div class="finding-item">
              <div class="finding-top"><h3 class="finding-title">${esc(item.text || "Insight")}</h3><span class="finding-confidence">${pct(item.confidence)}% confidence</span></div>
              ${item.detail ? `<p class="finding-detail">${esc(item.detail)}</p>` : ""}
              ${supporterChips(item.supporters, "From")}
            </div>`,
          )
          .join("")
      : `<p class="finding-detail">No separate insights were merged.</p>`;

    const buildRows = builds.length
      ? `<div class="build-list">${builds
          .map(
            (item) => `<div class="build-row">
              <div class="build-pair">
                <span class="build-gem" style="${gemStyle(item.from)}">${miniGem(item.from)}${esc(item.from?.name || "Model")}</span>
                <span class="build-link" aria-hidden="true">→</span>
                <span class="build-gem" style="${gemStyle(item.to)}">${miniGem(item.to)}${esc(item.to?.name || "Council")}</span>
              </div>
              <p>${esc(item.idea || "")}</p>
            </div>`,
          )
          .join("")}</div>`
      : `<p class="finding-detail">The coalition did not record explicit cross-model builds.</p>`;

    const pointRows = (items, label = "From") =>
      items.length
        ? `<div class="finding-list">${items.map((item) => `<div class="finding-item"><p class="finding-detail">${esc(item.text || "")}</p>${supporterChips(item.supporters, label)}</div>`).join("")}</div>`
        : `<p class="finding-detail">Nothing was recorded here.</p>`;

    const tradeoffRows = tradeoffs.length
      ? `<div class="tradeoff-list">${tradeoffs
          .map(
            (item) => `<div class="tradeoff-item">
              <strong>${esc(item.text || item.choice || "Trade-off")}</strong>
              ${item.detail ? `<p>${esc(item.detail)}</p>` : ""}
              ${supporterChips(item.supporters, "Raised by")}
            </div>`,
          )
          .join("")}</div>`
      : `<p class="finding-detail">No trade-offs were surfaced.</p>`;

    const caveatsHtml = caveats.length
      ? `<details class="run-caveats"><summary>Assumptions &amp; caveats · ${caveats.length}</summary><ul class="caveat-list">${caveats.map((caveat) => `<li>${esc(caveat)}</li>`).join("")}</ul></details>`
      : "";
    const contributionCards = contributions.map(renderCoalitionContribution).join("");
    $("#deliberation-detail").innerHTML = `
      <div class="run-topline">
        <a class="back-link" href="#/deliberate"><span aria-hidden="true">←</span> Open council</a>
        <div class="badge-row">${modeBadge(mode)}<span class="badge">2 rounds</span><span class="badge">${esc(formatDateTime(run.created_at))}</span></div>
      </div>
      <header class="run-head">
        <span class="eyebrow">Coalition plan · ${esc(domainText)} · ${esc(intentText)}</span>
        <h1 class="run-verdict-title" id="deliberation-heading">${esc(topic.title || "Open question")}</h1>
        <div class="run-meta-row">
          <span class="badge">${esc(stats.contributors ?? 7)} contributors</span>
          <span class="badge">${esc(stats.round2_contributions ?? 0)} second-round additions</span>
          <span class="badge">Coalition, not contest</span>
        </div>
      </header>

      ${coalitionBand(contributions, stats)}

      <div class="run-grid">
        <section class="panel fusion-panel" aria-label="Coalition synthesis">
          <div class="fusion-label"><span class="status-dot"></span><span>Coalition synthesis · no winner, one plan</span></div>
          <div class="coalition-first">${esc(synthesis.headline || "A shared approach")}</div>
          <p class="run-narrative coalition-narrative">${esc(synthesis.narrative || "The coalition returned one shared approach.")}</p>
          <div class="coalition-facts">
            <span><b>${esc(stats.contributors ?? 7)}</b> contributors</span>
            <span><b>2</b> rounds</span>
            <span><b>${esc(stats.steps ?? 0)}</b> connected moves</span>
            <span><b>${esc(builds.length)}</b> cross-model builds</span>
          </div>
        </section>

        <aside class="run-aside">
          <section class="panel" aria-label="The question">
            <div class="panel-head"><div><span class="eyebrow">The question</span><h2>What the coalition worked on</h2></div></div>
            <p class="question-copy">${esc(topic.question || "")}</p>
            ${topic.context ? `<p class="question-context"><b>Context &amp; constraints</b>${esc(topic.context)}</p>` : ""}
          </section>
        </aside>
      </div>

      <div class="run-grid">
        <section class="panel" aria-label="Shared plan">
          <div class="panel-head"><div><span class="eyebrow">The shared plan</span><h2>What the coalition would actually do</h2></div><span class="badge">${steps.length} moves</span></div>
          <ol class="playbook-list">${stepRows}</ol>
        </section>
        <section class="panel" aria-label="Shared insights">
          <div class="panel-head"><div><span class="eyebrow">Shared thinking</span><h2>Ideas worth keeping in view</h2></div><span class="badge">${insights.length} merged</span></div>
          <div class="finding-list">${insightRows}</div>
        </section>
      </div>

      <div class="run-grid">
        <section class="panel" aria-label="How the models build on each other">
          <div class="panel-head"><div><span class="eyebrow">Cross-pollination</span><h2>How the models build on each other</h2></div><span class="badge">${builds.length} connections</span></div>
          ${buildRows}
        </section>
        <section class="panel" aria-label="Round-two refinements">
          <div class="panel-head"><div><span class="eyebrow">The second round</span><h2>What changed after reading the council</h2></div></div>
          <div class="round-two-panel">
            <div><h4>Refinements</h4>${pointRows(refinements, "From")}</div>
            <div><h4>Safeguards</h4>${pointRows(safeguards, "From")}</div>
          </div>
        </section>
      </div>

      <div class="coalition-triptych">
        <section class="panel" aria-label="Trade-offs">
          <div class="panel-head"><div><span class="eyebrow">Choose knowingly</span><h2>Trade-offs to own</h2></div></div>
          ${tradeoffRows}
        </section>
        <section class="panel" aria-label="Risks">
          <div class="panel-head"><div><span class="eyebrow">Watch these</span><h2>Risks &amp; failure modes</h2></div></div>
          ${pointRows(risks, "Raised by")}
        </section>
        <section class="panel" aria-label="Open questions">
          <div class="panel-head"><div><span class="eyebrow">Do not pretend to know</span><h2>Keep open</h2></div></div>
          ${pointRows(openQuestions, "From")}
        </section>
      </div>

      <section class="expert-section" aria-labelledby="contributors-heading">
        <div class="section-head">
          <div><span class="eyebrow">Every model contributed</span><h2 id="contributors-heading">Every offer, then one shared plan</h2></div>
          <p>Each card shows the model's independent offer, the contribution it made after reading the whole council, and the full reasoning behind both. Nothing was discarded to produce a winner.</p>
        </div>
        <div class="expert-grid">${contributionCards}</div>
        ${caveatsHtml}
      </section>

      <div class="advisory-strip"><span class="status-dot"></span><span>${esc(topic.title || "Open question")} · Coalition record ${esc(run.id || "")}. This plan is advice, not a decision. Validate facts, constraints, and high-stakes questions with the people and professionals who know them.</span></div>
    `;
  }

  async function loadDeliberationRun(runId) {
    state.deliberationRunLoading = true;
    state.deliberationRun = null;
    state.deliberationRunError = null;
    $("#deliberation-detail").innerHTML = `<div class="loading-block">Weaving the coalition plan…</div>`;
    try {
      const response = await api(`coalition-runs/${encodeURIComponent(runId)}`);
      if (state.route.name !== "deliberation" || state.route.id !== runId) return;
      state.deliberationRunLoading = false;
      state.deliberationRun = response.run;
      renderDeliberationRun(response.run);
      const topic = response.run.deliberation || {};
      const eyebrow = $("#page-eyebrow");
      const title = $("#page-title");
      if (eyebrow) eyebrow.textContent = "Coalition plan";
      if (title) title.textContent = clip(topic.title || "Coalition plan", 46);
      document.title = `${topic.title || "Coalition plan"} — Infinity`;
    } catch (error) {
      if (state.route.name !== "deliberation" || state.route.id !== runId) return;
      state.deliberationRunLoading = false;
      state.deliberationRunError = error.message;
      $("#deliberation-detail").innerHTML = `<div class="run-topline"><a class="back-link" href="#/deliberate"><span aria-hidden="true">←</span> Open council</a></div>${emptyState("Coalition record unavailable", error.message || "The plan could not be loaded.")}`;
    }
  }

  /* ── events and boot ──────────────────────────────────────────────────── */

  document.addEventListener("click", (event) => {
    const target = event.target instanceof Element ? event.target.closest("[data-action]") : null;
    if (!target) return;
    const action = target.dataset.action;
    if (action === "load-sample") {
      const index = Number(target.dataset.sampleIndex);
      const sample = state.samples[index];
      if (!sample) return;
      if (state.route.name === "council" && state.route.id) {
        state.councilDraft = sample;
        toast(`Loaded “${sample.label}” into a new session.`);
        window.location.hash = "#/council";
        return;
      }
      const form = $("#council-form");
      if (form) {
        fillSample(form, sample);
        toast(`Loaded “${sample.label}” into the form.`);
      }
      return;
    }
    if (action === "load-deliberation-sample") {
      const index = Number(target.dataset.sampleIndex);
      const sample = (state.coalitionMeta.samples || [])[index];
      if (!sample) return;
      if (state.route.name === "deliberate" && state.route.id) {
        state.deliberationDraft = sample;
        toast(`Loaded “${sample.label}” into a new question.`);
        window.location.hash = "#/deliberate";
        return;
      }
      const form = $("#deliberate-form");
      if (form) {
        fillDeliberationSample(form, sample);
        toast(`Loaded “${sample.label}” into the form.`);
      }
      return;
    }
    if (action === "load-tester-sample") {
      const index = Number(target.dataset.sampleIndex);
      const sample = (state.testerMeta.samples || [])[index];
      if (!sample) return;
      if (state.route.name === "tester" && state.route.id) {
        state.testerDraft = sample;
        toast(`Loaded “${sample.label}” into a new target.`);
        window.location.hash = "#/tester";
        return;
      }
      const form = $("#tester-form");
      if (form) {
        fillTesterSample(form, sample);
        toast(`Loaded “${sample.label}” into the form.`);
      }
      return;
    }
    if (action === "filter-incidents") {
      state.incidentFilter = target.dataset.filter || "all";
      renderIncidents();
      return;
    }
    if (action === "toggle-incident") {
      const incidentId = target.dataset.incident;
      state.expandedIncident = state.expandedIncident === incidentId ? null : incidentId;
      renderIncidentList();
    }
  });

  document.addEventListener("change", (event) => {
    const target = event.target instanceof Element ? event.target.closest("[data-incident-status]") : null;
    if (!target) return;
    updateIncidentStatus(target, target.dataset.incidentStatus);
  });

  document.addEventListener("submit", (event) => {
    if (event.target instanceof HTMLFormElement && event.target.id === "council-form") {
      event.preventDefault();
      submitCouncil(event.target);
      return;
    }
    if (event.target instanceof HTMLFormElement && event.target.id === "deliberate-form") {
      event.preventDefault();
      submitDeliberation(event.target);
      return;
    }
    if (event.target instanceof HTMLFormElement && event.target.id === "tester-form") {
      event.preventDefault();
      submitTester(event.target);
    }
  });

  document.addEventListener("input", (event) => {
    if (event.target instanceof HTMLInputElement && event.target.id === "incident-search") {
      state.incidentSearch = event.target.value || "";
      if (state.route.name === "incidents") renderIncidentList();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeSidebar();
  });

  window.addEventListener("hashchange", handleRoute);

  function initEvents() {
    const menu = $("#menu-btn");
    const backdrop = $("#sidebar-backdrop");
    if (menu) {
      menu.addEventListener("click", () => {
        const open = !document.body.classList.contains("nav-open");
        document.body.classList.toggle("nav-open", open);
        if (backdrop) backdrop.hidden = !open;
        menu.setAttribute("aria-expanded", String(open));
      });
    }
    if (backdrop) backdrop.addEventListener("click", closeSidebar);
    $$(".nav a").forEach((link) => link.addEventListener("click", closeSidebar));
    const logout = $("#logout-btn");
    if (logout) {
      logout.addEventListener("click", async () => {
        logout.disabled = true;
        try {
          await fetch(`${API_ROOT}auth/logout`, { method: "POST", credentials: "same-origin" });
        } catch (_error) {
          /* Clear the local screen even if the request failed. */
        }
        window.location.assign(`${APP_ROOT}login`);
      });
    }
  }

  async function init() {
    initEvents();
    if (!window.location.hash) window.history.replaceState(null, "", "#/overview");
    try {
      await refreshCore();
      renderHeroOrbit();
      state.booted = true;
      handleRoute();
    } catch (error) {
      const boot = $("#boot-screen");
      if (boot) {
        boot.innerHTML = `<div class="empty-state" style="max-width:520px"><strong>The council could not be assembled</strong>${esc(error.message || "The service did not respond.")}<div style="margin-top:14px"><a class="btn btn-ghost btn-tiny" href="">Reload</a></div></div>`;
      }
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
