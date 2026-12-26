/* Infinity — light/dark theme bootstrap and toggle.
 *
 * Loaded synchronously in <head> so the saved (or system) theme is on <html>
 * before the first paint. The toggle buttons are wired once the DOM exists.
 * No framework and no network: the preference stays in this browser.
 */
(() => {
  "use strict";

  const STORAGE_KEY = "infinity-theme";
  const root = document.documentElement;
  const media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: light)") : null;
  const THEME_COLORS = { light: "#f5f6fa", dark: "#070c12" };

  function savedTheme() {
    try {
      const value = window.localStorage.getItem(STORAGE_KEY);
      return value === "light" || value === "dark" ? value : "";
    } catch (_error) {
      return "";
    }
  }

  function systemTheme() {
    return media && !media.matches ? "dark" : "light";
  }

  let current = savedTheme() || systemTheme();

  function syncControls() {
    const nextLabel = current === "dark" ? "Switch to light mode" : "Switch to dark mode";
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      button.setAttribute("aria-label", nextLabel);
      button.setAttribute("title", nextLabel);
      button.setAttribute("aria-pressed", current === "dark" ? "true" : "false");
    });
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", THEME_COLORS[current] || THEME_COLORS.light);
  }

  function apply(theme, { persist = false } = {}) {
    current = theme === "dark" ? "dark" : "light";
    root.dataset.theme = current;
    root.style.colorScheme = current;
    if (persist) {
      try {
        window.localStorage.setItem(STORAGE_KEY, current);
      } catch (_error) {
        /* Private browsing or disabled storage: the in-page choice still works. */
      }
    }
    syncControls();
    window.dispatchEvent(new CustomEvent("infinity:themechange", { detail: { theme: current } }));
  }

  function initControls() {
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      if (button.dataset.themeBound === "true") return;
      button.dataset.themeBound = "true";
      button.addEventListener("click", () => {
        apply(current === "dark" ? "light" : "dark", { persist: true });
      });
    });
    syncControls();
  }

  apply(current);

  if (media && typeof media.addEventListener === "function") {
    media.addEventListener("change", () => {
      if (!savedTheme()) apply(systemTheme());
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initControls);
  } else {
    initControls();
  }

  window.InfinityTheme = {
    get: () => current,
    set: (theme) => apply(theme, { persist: true }),
    toggle: () => apply(current === "dark" ? "light" : "dark", { persist: true }),
  };
})();
