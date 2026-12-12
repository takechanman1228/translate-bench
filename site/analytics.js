(() => {
  "use strict";

  const measurementId = "G-ZG67HLS3XN";
  const siteOrigin = "https://translatebench.com";
  const sitePath = "/";
  const preferenceKey = "tb-analytics-preference";
  const disableFlag = `ga-disable-${measurementId}`;
  const cookiePrefix = "tb";
  const toggle = document.getElementById("analytics-toggle");
  let tagAdded = false;

  function startAnalytics() {
    if (location.origin !== siteOrigin || !location.pathname.startsWith(sitePath)) return;
    window[disableFlag] = false;
    if (tagAdded) return;
    tagAdded = true;

    window.dataLayer = window.dataLayer || [];
    function gtag() { window.dataLayer.push(arguments); }
    gtag("js", new Date());
    gtag("config", measurementId, {
      allow_google_signals: false,
      allow_ad_personalization_signals: false,
      cookie_domain: "none",
      cookie_path: sitePath,
      cookie_prefix: cookiePrefix,
    });

    const tag = document.createElement("script");
    tag.async = true;
    tag.src = `https://www.googletagmanager.com/gtag/js?id=${measurementId}`;
    document.head.append(tag);
  }

  function applyPreference(preference) {
    const enabled = preference !== "decline";
    if (toggle) {
      toggle.checked = enabled;
      document.getElementById("analytics-state").textContent = enabled ? "On" : "Off";
    }
    if (enabled) {
      // The privacy page only manages the preference. Never measure visits to it.
      if (document.getElementById("app")) startAnalytics();
    } else {
      window[disableFlag] = true;
      if (location.origin === siteOrigin) {
        for (const name of [`${cookiePrefix}_ga`, `${cookiePrefix}_ga_${measurementId.slice(2)}`]) {
          document.cookie = `${name}=; Max-Age=0; Path=${sitePath}; Secure`;
        }
      }
    }
  }

  function syncPreference() {
    let preference = null;
    try { preference = localStorage.getItem(preferenceKey); } catch { /* Storage may be disabled. */ }
    applyPreference(preference);
  }

  if (toggle) {
    toggle.closest("label").hidden = false;
    toggle.addEventListener("change", () => {
      const error = document.getElementById("analytics-error");
      try {
        localStorage.setItem(preferenceKey, toggle.checked ? "allow" : "decline");
        error.hidden = true;
      } catch {
        error.hidden = false;
      }
      syncPreference();
    });
  }
  window.addEventListener("storage", (event) => {
    if (event.storageArea === localStorage && (event.key === preferenceKey || event.key === null)) {
      syncPreference();
    }
  });
  // The back button can restore a leaderboard that predates the latest choice.
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) syncPreference();
  });
  syncPreference();
})();
