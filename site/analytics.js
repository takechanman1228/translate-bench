(() => {
  "use strict";

  const measurementId = "G-ZG67HLS3XN";
  const siteOrigin = "https://takechanman1228.github.io";
  const sitePath = "/translate-bench/";
  const preferenceKey = "tb-analytics-consent";
  const disableFlag = `ga-disable-${measurementId}`;
  const cookiePrefix = "tb";
  const notice = document.getElementById("analytics-notice");
  const allow = document.getElementById("analytics-allow");
  const decline = document.getElementById("analytics-decline");
  const settings = document.getElementById("analytics-settings");
  let tagAdded = false;
  let openedFromSettings = false;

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
    if (preference === "allow") {
      startAnalytics();
    } else {
      window[disableFlag] = true;
      if (location.origin === siteOrigin) {
        for (const name of [`${cookiePrefix}_ga`, `${cookiePrefix}_ga_${measurementId.slice(2)}`]) {
          document.cookie = `${name}=; Max-Age=0; Path=${sitePath}; Secure`;
        }
      }
    }
    showNotice(preference !== "allow" && preference !== "decline");
  }

  function savePreference(preference) {
    try { localStorage.setItem(preferenceKey, preference); } catch { /* Storage may be disabled. */ }
    applyPreference(preference);
    const focusTarget = openedFromSettings ? settings : document.getElementById("main");
    openedFromSettings = false;
    focusTarget.focus();
  }

  allow.addEventListener("click", () => savePreference("allow"));
  decline.addEventListener("click", () => savePreference("decline"));
  settings.addEventListener("click", () => {
    openedFromSettings = true;
    showNotice(true);
    allow.focus();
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
