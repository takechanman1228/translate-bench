(() => {
  "use strict";

  const measurementId = "G-ZG67HLS3XN";
  const siteOrigin = "https://takechanman1228.github.io";
  const sitePath = "/translate-bench/";
  const preferenceKey = "tb-analytics-preference";
  const disableFlag = `ga-disable-${measurementId}`;
  const cookiePrefix = "tb";
  const notice = document.getElementById("analytics-notice");
  const status = document.getElementById("analytics-status");
  const toggle = document.getElementById("analytics-toggle");
  const settings = document.getElementById("analytics-settings");
  // An earlier, cached page may still reference this script without the new controls.
  if (!toggle) return;

  let tagAdded = false;
  let enabled;

  function showNotice(show) {
    notice.hidden = !show;
    settings.setAttribute("aria-expanded", String(show));
  }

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
    enabled = preference !== "decline";
    if (enabled) {
      startAnalytics();
    } else {
      window[disableFlag] = true;
      if (location.origin === siteOrigin) {
        for (const name of [`${cookiePrefix}_ga`, `${cookiePrefix}_ga_${measurementId.slice(2)}`]) {
          document.cookie = `${name}=; Max-Age=0; Path=${sitePath}; Secure`;
        }
      }
    }
    status.textContent = enabled ? "Analytics is on for this browser." : "Analytics is off for this browser.";
    toggle.textContent = enabled ? "Turn off analytics" : "Turn on analytics";
  }

  toggle.addEventListener("click", () => {
    const preference = enabled ? "decline" : "allow";
    try { localStorage.setItem(preferenceKey, preference); } catch { /* Storage may be disabled. */ }
    applyPreference(preference);
  });
  settings.addEventListener("click", () => {
    const opening = notice.hidden;
    showNotice(opening);
    if (opening) toggle.focus();
  });
  window.addEventListener("storage", (event) => {
    if (event.storageArea === localStorage && (event.key === preferenceKey || event.key === null)) {
      applyPreference(event.newValue);
    }
  });

  let preference = null;
  try { preference = localStorage.getItem(preferenceKey); } catch { /* Storage may be disabled. */ }
  document.getElementById("analytics-settings-link").hidden = false;
  applyPreference(preference);
})();
