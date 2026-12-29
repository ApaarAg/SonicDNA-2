/* SonicDNA-2 single runtime API configuration.
 * - Never invents a fake backend URL.
 * - Never silently routes API traffic to a static *.vercel.app origin.
 * - Resolution order:
 *   1. Explicit window.SONIC_API_URL (http/https only)
 *   2. <meta name="sonicdna-api-base" content="https://..."> (http/https only)
 *   3. Local dev backend (same origin on :8000/:8010, or http://127.0.0.1:8000 on localhost/file:)
 *   4. Same origin ONLY when not running on a static *.vercel.app host
 *   5. Otherwise unconfigured: shows a clear diagnostic banner and short-circuits
 *      relative API fetch() calls with a local 503 JSON response instead of sending
 *      a 404 storm to Vercel static hosting.
 */
(function () {
  function cleanUrl(value) {
    if (!value || typeof value !== "string") return "";
    var trimmed = value.trim().replace(/\/+$/, "");
    if (!/^https?:\/\//i.test(trimmed)) return "";
    return trimmed;
  }

  function isStaticVercelHost(hostname) {
    var h = String(hostname || "").toLowerCase();
    return h === "vercel.app" || h.endsWith(".vercel.app");
  }

  function isLocalHost(hostname, protocol) {
    var h = String(hostname || "").toLowerCase();
    return (
      !h ||
      h === "localhost" ||
      h === "127.0.0.1" ||
      h.startsWith("192.168.") ||
      h.startsWith("10.") ||
      protocol === "file:"
    );
  }

  function isRelativeApiPath(urlStr) {
    if (!urlStr || typeof urlStr !== "string") return false;
    if (!urlStr.startsWith("/") || urlStr.startsWith("//")) return false;
    // Allow static assets, pages, and images to load normally from Vercel static hosting
    if (
      urlStr.startsWith("/assets/") ||
      urlStr.startsWith("/frontend/") ||
      urlStr.startsWith("/images/") ||
      urlStr === "/runtime-config.js" ||
      urlStr === "/favicon.ico" ||
      urlStr === "/" ||
      urlStr === "/index.html" ||
      urlStr === "/login" ||
      urlStr === "/login.html" ||
      urlStr === "/reset-password"
    ) {
      return false;
    }
    return true;
  }

  function showDiagnosticBanner(message) {
    if (!document || typeof document.createElement !== "function") return;
    function mount() {
      if (!document.body || document.getElementById("sonic-config-banner")) return;
      var bar = document.createElement("div");
      bar.id = "sonic-config-banner";
      bar.setAttribute("role", "alert");
      bar.setAttribute("data-testid", "sonic-config-banner");
      bar.style.cssText =
        "position:fixed;top:0;left:0;right:0;z-index:99999;" +
        "background:rgba(24,18,12,0.96);color:#fde68a;" +
        "border-bottom:1px solid rgba(251,191,36,0.35);" +
        "padding:8px 16px;font:12px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;" +
        "display:flex;align-items:center;justify-content:center;gap:12px;text-align:center;";
      var span = document.createElement("span");
      span.textContent = message;
      bar.appendChild(span);
      document.body.appendChild(bar);
    }
    if (document.body) mount();
    else if (typeof document.addEventListener === "function") {
      document.addEventListener("DOMContentLoaded", mount, { once: true });
    }
  }

  var host = window.location.hostname || "";
  var proto = window.location.protocol || "";
  var port = window.location.port || "";
  var meta = document.querySelector('meta[name="sonicdna-api-base"]');
  var metaUrl = cleanUrl(meta ? meta.getAttribute("content") : "");
  var explicitUrl = cleanUrl(window.SONIC_API_URL);

  var apiBase = "";
  var environment = "production";
  var configured = true;
  var diagnostic = "";

  if (explicitUrl) {
    apiBase = explicitUrl;
    environment = isLocalHost(host, proto) ? "development" : "configured";
  } else if (metaUrl) {
    apiBase = metaUrl;
    environment = isLocalHost(host, proto) ? "development" : "configured";
  } else if (port === "8000" || port === "8010") {
    apiBase = window.location.origin;
    environment = "development";
  } else if (isLocalHost(host, proto)) {
    apiBase = "http://127.0.0.1:8000";
    environment = "development";
  } else if (!isStaticVercelHost(host) && (proto === "http:" || proto === "https:")) {
    // Self-hosted FastAPI serving the frontend directly (Render / Docker / custom API host)
    apiBase = window.location.origin;
    environment = "same-origin";
  } else {
    // Static Vercel host without an explicit FastAPI backend URL
    apiBase = "";
    configured = false;
    environment = "vercel-unconfigured";
    diagnostic =
      "Backend API URL is not configured for this Vercel deployment. " +
      "Set window.SONIC_API_URL or <meta name=\"sonicdna-api-base\" content=\"https://<your-fastapi-host>\">.";
    console.warn("[SonicDNA Config] " + diagnostic);
    showDiagnosticBanner("SonicDNA API backend is not configured for this host.");

    // Short-circuit relative API fetch() calls so we do not send a 404 storm to Vercel
    if (typeof window.fetch === "function" && !window.__sonicFetchGuarded) {
      var origFetch = window.fetch.bind(window);
      window.__sonicFetchGuarded = true;
      window.fetch = function (input, init) {
        var reqUrl = typeof input === "string" ? input : (input && input.url) || "";
        if (isRelativeApiPath(reqUrl)) {
          if (typeof Response === "function") {
            return Promise.resolve(
              new Response(
                JSON.stringify({
                  detail: diagnostic,
                  code: "BACKEND_UNCONFIGURED",
                }),
                {
                  status: 503,
                  statusText: "Service Unavailable",
                  headers: { "Content-Type": "application/json" },
                }
              )
            );
          }
          return Promise.reject(new Error(diagnostic));
        }
        return origFetch(input, init);
      };
    }
  }

  window.SONIC_CONFIG = Object.freeze({
    apiBase: apiBase,
    environment: environment,
    configured: configured,
    diagnostic: diagnostic,
  });

  window.SONIC_API_BASE = apiBase;
})();
