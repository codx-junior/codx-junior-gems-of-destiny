/* Gems of Destiny — a no-build, dependency-free front end. */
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
  const VIEW_META = {
    overview: { eyebrow: "Command deck", title: "Overview", nav: "overview" },
    council: { eyebrow: "Council chamber", title: "Convene the council", nav: "council" },
    incidents: { eyebrow: "Incident queue", title: "Incident queue", nav: "incidents" },
    gems: { eyebrow: "Specialists", title: "The seven gems", nav: "gems" },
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
    incidentFilter: "all",
    incidentSearch: "",
    expandedIncident: null,
    councilDraft: null,
    councilSubmitting: false,
    run: null,
    runLoading: false,
    runError: null,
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

  function miniGem(item) {
    return `<span class="mini-gem" style="${gemStyle(item)}" aria-hidden="true"><span class="gem-facet"></span></span>`;
  }

  function gemFacet(item, className = "gem-facet") {
    return `<span class="${className}"></span>`;
  }

  function consensusBar(value) {
    const percent = Math.max(0, Math.min(100, pct(value)));
    return `<span class="consensus"><span class="consensus-track"><span class="consensus-fill" style="width:${percent}%"></span></span>${percent}%</span>`;
  }

  function ring(percent, label, color) {
    const safePercent = Math.max(0, Math.min(100, Number(percent) || 0));
    return `<div class="ring" style="--value:${safePercent.toFixed(1)};--ring-color:${esc(color)}" role="img" aria-label="${esc(label)} ${Math.round(safePercent)} percent"><span class="ring-inner"><strong>${Math.round(safePercent)}%</strong><small>${esc(label)}</small></span></div>`;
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
    const [overviewRes, incidentsRes, runsRes, gemsRes, samplesRes] = await Promise.all([
      api("overview"),
      api("incidents"),
      api("runs?limit=100"),
      api("gems"),
      api("samples"),
    ]);
    state.overview = overviewRes;
    state.incidents = incidentsRes.incidents || [];
    state.runs = runsRes.runs || [];
    state.gems = gemsRes.gems || [];
    state.capabilityLabels = gemsRes.capability_labels || {};
    state.samples = samplesRes.samples || [];
    updateChrome();
  }

  /* ── chrome, routing, navigation ──────────────────────────────────────── */

  function updateChrome() {
    const total = state.gems.length || 7;
    const live = state.gems.filter((gem) => gem.configured).length;
    const mode = live === 0 ? "demo" : live === total ? "live" : "hybrid";
    $$("#live-pill .status-dot, #global-mode .status-dot").forEach((dot) => {
      dot.className = `status-dot ${mode}`;
    });
    const liveText = $("#live-pill-text");
    if (liveText) {
      liveText.textContent =
        mode === "live" ? "Full council live" : mode === "hybrid" ? `${live}/${total} gems live` : "Drill mode · 7 specialists";
    }
    const modeText = $("#global-mode-text");
    if (modeText) {
      modeText.textContent =
        mode === "live" ? "Live council" : mode === "hybrid" ? `Hybrid · ${live}/${total} live` : "Drill mode";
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
    $$(".view").forEach((view) => {
      view.hidden = view.id !== `view-${name}`;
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
    document.title = `${meta.title} — Gems of Destiny`;
    const cta = $(".topbar-cta");
    if (cta) cta.hidden = route.name === "council";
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
    if (!VIEW_META[route.name] || (route.name === "run" && !route.id)) {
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
    if (route.name === "incidents") renderIncidents();
    if (route.name === "gems") renderGems();
    if (route.name === "run") loadRun(route.id);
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
        return `<div class="orbit-node" style="left:${x.toFixed(2)}%;top:${y.toFixed(2)}%;${gemStyle(gem)};--delay:-${(index * 0.85).toFixed(2)}s;--pulse-delay:-${(index * 0.28).toFixed(2)}s"><span class="gem-facet"></span><span class="orbit-name">${esc(gem.name)}</span></div>`;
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
        label: "Avg consensus",
        value: stats.avg_consensus == null ? "—" : `${pct(stats.avg_consensus)}%`,
        note: "Routing weight behind the winning verdict",
      },
      {
        label: "Live experts",
        value: `${stats.live_gems ?? state.gems.filter((gem) => gem.configured).length}/${stats.total_gems ?? state.gems.length}`,
        note:
          (stats.live_gems ?? 0) === 0
            ? "Drill mode · add provider keys to go live"
            : (stats.live_gems ?? 0) === (stats.total_gems ?? state.gems.length)
              ? "Full live council"
              : "Hybrid · keys detected for some gems",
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
      : emptyState("No council sessions yet", "Convene the seven gems on an incident and the verdict will be recorded here.");

    $("#roster-list").innerHTML = state.gems
      .map(
        (gem) => `<div class="roster-row">
          <span class="roster-gem" style="${gemStyle(gem)}" aria-hidden="true"><span class="gem-facet"></span></span>
          <div class="roster-info"><div class="roster-name">${esc(gem.name)}</div><div class="roster-role">${esc(gem.role)}</div></div>
          <span class="roster-mode ${gem.configured ? "live" : ""}">${gem.configured ? "Live" : "Drill"}</span>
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
      <span class="mini-gem" style="${gemStyle(gem)}" aria-hidden="true"><span class="gem-facet"></span></span>
      <div class="run-main">
        <div class="run-title">${esc(incidentTitle)}</div>
        <div class="run-verdict">${esc(weight)}</div>
        <div class="run-meta"><span>${esc(run.kind_label || KIND_LABELS[run.incident_kind] || "Signal")}</span><span>${esc(formatTimeAgo(run.created_at))}</span><span>${esc(cap(run.severity || "medium"))}</span></div>
      </div>
      <div class="run-side">${modeBadge(mode)}${consensusBar(run.consensus)}</div>
    </a>`;
  }

  /* ── gems view ────────────────────────────────────────────────────────── */

  function renderGems() {
    const total = state.gems.length;
    const live = state.gems.filter((gem) => gem.configured).length;
    const banner = $("#gem-banner");
    if (banner) {
      const copy =
        live === total
          ? "Every gem has a provider key and can answer with its real model."
          : live === 0
            ? "No provider keys detected. All seven gems answer through the built-in drill engine, and every result is labelled as such."
            : "Gems with a provider key answer live; the rest stay in drill mode. The run is labelled hybrid.";
      banner.innerHTML = `<div class="gem-banner">
        <div class="gem-banner-copy"><strong>${live} of ${total} gems are live</strong><span>${esc(copy)}</span></div>
        <div class="gem-banner-meter"><span class="consensus"><span class="consensus-track"><span class="consensus-fill" style="width:${pct(live / Math.max(1, total))}%"></span></span></span><span class="badge badge-mode-${live === 0 ? "demo" : live === total ? "live" : "hybrid"}">${live}/${total}</span></div>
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
        return `<article class="gem-card" style="${gemStyle(gem)}">
          <div class="gem-card-head">
            <span class="gem-orb" aria-hidden="true"><span class="gem-facet"></span></span>
            <div class="gem-card-title">
              <h2 class="gem-name">${esc(gem.name)}</h2>
              <div class="gem-role">${esc(gem.role)}</div>
              <div class="gem-model">${esc(gem.provider_label)} · ${esc(gem.model)}</div>
            </div>
          </div>
          <p class="gem-specialty">${esc(gem.specialty)}</p>
          <p class="gem-tagline">“${esc(gem.tagline)}”</p>
          <div class="gem-caps" aria-label="Capability weights for ${esc(gem.name)}">${capRows}</div>
          <div class="gem-card-foot">${modeBadge(gem.configured ? "live" : "demo")}<span class="model-chip">${esc(gem.configured ? "Provider key detected" : `Set ${gem.api_key_env} to go live`)}</span></div>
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
    const liveCount = state.gems.filter((gem) => gem.configured).length;
    const total = state.gems.length || 7;
    const readonly = existing
      ? `<div class="readonly-banner"><span class="status-dot"></span><span><strong>Existing incident · ${esc(existing.id)}</strong> — the evidence is read-only here. Choose a mode and reconvene the council. Need to change the facts? Start a new analysis.</span></div>`
      : "";
    slot.innerHTML = `
      <div class="form-intro">
        <div>
          <span class="eyebrow">${existing ? "Reconvene" : "Session setup"}</span>
          <h2>${existing ? "Bring this signal back to the council" : "Describe the signal"}</h2>
          <p>${existing ? "The evidence below will be sent to all seven gems again, with fresh analysis." : "Give the council enough signal to reason about. The gems will not fetch external telemetry or run actions on their own."}</p>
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
            <p class="field-hint">Keep it factual. The gems will separate what is known from what is still a hypothesis.</p>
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
                <span><strong>Best available</strong><small>Use a live model when its provider key is configured; otherwise that gem uses the drill engine. ${liveCount} of ${total} keys detected.</small></span>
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

  function showCouncilOverlay(incidentTitle, mode) {
    const overlay = $("#council-overlay");
    const modeText =
      mode === "demo"
        ? "Drill-only session · no external providers"
        : "Best available · live where configured, drill elsewhere";
    overlay.innerHTML = `<div class="overlay-card">
      <div class="overlay-orbit" id="overlay-orbit" aria-hidden="true"></div>
      <h2 class="overlay-title">The council is <em>deliberating.</em></h2>
      <p class="overlay-status" id="overlay-status"></p>
      <div class="overlay-bar" aria-hidden="true"><span></span></div>
      <p class="overlay-hint">${esc(modeText)} · ${esc(incidentTitle)}</p>
    </div>`;
    overlay.hidden = false;
    document.body.style.overflow = "hidden";
    renderOrbit($("#overlay-orbit"), state.gems, "Weighing", "Verdict");
    const messages = [
      "Routing the signal across seven lenses…",
      "Every gem is testing the evidence through its own specialty…",
      "The fusion core is weighing agreement and preserving dissent…",
      "Writing the playbook and sealing the record…",
    ];
    let index = 0;
    const status = $("#overlay-status");
    if (status) status.textContent = messages[0];
    window.clearInterval(overlayTimer);
    overlayTimer = window.setInterval(() => {
      index = (index + 1) % messages.length;
      const current = $("#overlay-status");
      if (current) current.textContent = messages[index];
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
    const badge = expert.status === "error" ? `<span class="badge">Unavailable</span>` : modeBadge(mode);
    const head = `<div class="expert-head">
      <span class="expert-gem" style="${style}" aria-hidden="true"><span class="gem-facet"></span></span>
      <div><h3 class="expert-name">${esc(expert.name)}</h3><div class="expert-role">${esc(expert.role)}</div></div>
      ${badge}
    </div>`;
    if (expert.status === "error" || !expert.analysis) {
      return `<article class="expert-card" style="${style}">${head}<div class="expert-error">${esc(expert.error || "This gem did not return an analysis.")}</div></article>`;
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
          <span class="weight-gem" style="${gemStyle(weight)}" aria-hidden="true"><span class="gem-facet"></span></span>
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
              <strong>${esc(fusion.aligned_count ?? "—")} of ${esc(fusion.analyst_count ?? "—")} gems behind this verdict</strong>
              <p>Confidence is the weighted average of each gem's confidence, discounted when the council is split. Consensus is the routing weight that agrees on the verdict.${fusion.contested ? " This verdict is contested — read the dissent before acting." : ""}</p>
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
            <p class="panel-hint">All seven gems responded. These weights show influence on the fusion, not certainty. ${esc(routing.mixture || "")}</p>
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
        <div class="panel-head"><div><span class="eyebrow">Dissent, preserved</span><h2>Where the gems disagree</h2></div><span class="badge">${disagreements.length ? `${disagreements.length} dissenting` : "Unanimous"}</span></div>
        ${disagreementHtml}
      </section>

      <section class="expert-section" aria-labelledby="experts-heading">
        <div class="section-head">
          <div><span class="eyebrow">The seven reads</span><h2 id="experts-heading">Every gem, in its own words</h2></div>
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
      document.title = `${response.run.fusion?.verdict_label || "Verdict"} — Gems of Destiny`;
    } catch (error) {
      if (state.route.name !== "run" || state.route.id !== runId) return;
      state.runLoading = false;
      state.runError = error.message;
      $("#run-detail").innerHTML = `<div class="run-topline"><a class="back-link" href="#/incidents"><span aria-hidden="true">←</span> Incident queue</a></div>${emptyState("Council record unavailable", error.message || "The run could not be loaded.")}`;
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
