/* Boletaria — shared JWT auth bridge, header account pill, plan tier normalizer & confidential tab gating. */
(function () {
  "use strict";

  var DEFAULT_AVATAR = "avatar_01_explorador";
  var TOKEN_STORAGE_KEY = "boletaria_access_token";

  function getToken() {
    try {
      var tok = window.localStorage ? window.localStorage.getItem(TOKEN_STORAGE_KEY) : "";
      return tok ? String(tok).trim() : "";
    } catch (_err) {
      return "";
    }
  }

  function setToken(token) {
    try {
      if (!window.localStorage) return;
      var clean = token == null ? "" : String(token).trim();
      if (clean) {
        window.localStorage.setItem(TOKEN_STORAGE_KEY, clean);
      } else {
        window.localStorage.removeItem(TOKEN_STORAGE_KEY);
      }
    } catch (_err) {
      /* ignore storage errors in private contexts */
    }
  }

  function clearToken() {
    try {
      if (window.localStorage) {
        window.localStorage.removeItem(TOKEN_STORAGE_KEY);
      }
    } catch (_err) {
      /* ignore storage errors */
    }
  }

  function isSameOriginApiRequest(input) {
    try {
      var rawUrl = "";
      if (typeof input === "string") {
        rawUrl = input;
      } else if (typeof URL !== "undefined" && input instanceof URL) {
        rawUrl = input.href;
      } else if (typeof Request !== "undefined" && input instanceof Request) {
        rawUrl = input.url;
      } else if (input && typeof input.url === "string") {
        rawUrl = input.url;
      }
      if (!rawUrl) return false;
      var parsed = new URL(rawUrl, window.location.origin);
      if (parsed.origin !== window.location.origin) return false;
      return parsed.pathname === "/api" || parsed.pathname.indexOf("/api/") === 0;
    } catch (_err) {
      return false;
    }
  }

  function patchFetchOnce() {
    if (window.__boletariaFetchPatched || typeof window.fetch !== "function") {
      return;
    }
    var nativeFetch = window.fetch.bind(window);
    window.fetch = function boletariaFetch(input, init) {
      var token = getToken();
      if (!token || !isSameOriginApiRequest(input)) {
        return nativeFetch(input, init);
      }
      try {
        var headers = new Headers();
        if (typeof Request !== "undefined" && input instanceof Request && input.headers) {
          input.headers.forEach(function (val, key) {
            headers.set(key, val);
          });
        }
        if (init && init.headers) {
          new Headers(init.headers).forEach(function (val, key) {
            headers.set(key, val);
          });
        }
        if (!headers.has("authorization")) {
          headers.set("Authorization", "Bearer " + token);
        }
        var nextInit = Object.assign({}, init || {}, { headers: headers });
        return nativeFetch(input, nextInit);
      } catch (_err) {
        return nativeFetch(input, init);
      }
    };
    window.__boletariaFetchPatched = true;
  }

  patchFetchOnce();

  function getPlanTier(planName) {
    var raw = String(planName == null ? "" : planName).trim().toLowerCase();
    if (
      !raw ||
      raw.indexOf("explorer") !== -1 ||
      raw === "free" ||
      raw.indexOf("gratis") !== -1 ||
      raw.indexOf("básico") !== -1 ||
      raw.indexOf("basico") !== -1
    ) {
      return {
        tier: "free",
        shortLabel: "Gratis",
        canUseRecolector: false,
        canDownloadOffline: false
      };
    }
    if (
      raw.indexOf("profesional") !== -1 ||
      raw.indexOf("guía") !== -1 ||
      raw.indexOf("guia") !== -1
    ) {
      return {
        tier: "professional",
        shortLabel: "Profesional",
        canUseRecolector: true,
        canDownloadOffline: true
      };
    }
    if (
      raw.indexOf("pro+") !== -1 ||
      raw.indexOf("pro_plus") !== -1 ||
      raw.indexOf("avanzado") !== -1
    ) {
      return {
        tier: "pro_plus",
        shortLabel: "Pro+",
        canUseRecolector: true,
        canDownloadOffline: true
      };
    }
    return {
      tier: "pro",
      shortLabel: "Pro",
      canUseRecolector: true,
      canDownloadOffline: true
    };
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function resolveAvatar(data, user) {
    var id = (user && user.avatar_id) || DEFAULT_AVATAR;
    var list = (data && data.avatars) || [];
    for (var i = 0; i < list.length; i++) {
      if (list[i].id === id) {
        return {
          url: list[i].url || "/static/images/avatars/" + id + ".png",
          label: list[i].label || "Avatar Boletaria"
        };
      }
    }
    return {
      url: "/static/images/avatars/" + id + ".png",
      label: "Avatar Boletaria"
    };
  }

  function buildLoginHref(nextTarget) {
    var path = (window.location && window.location.pathname) || "/";
    var search = (window.location && window.location.search) || "";
    var target = nextTarget || (path + search);
    if (path === "/login" || path === "/acceso") {
      return nextTarget ? "/login?next=" + encodeURIComponent(nextTarget) : "/login";
    }
    return "/login?next=" + encodeURIComponent(target);
  }

  function syncStudioLinks(signedIn) {
    if (!document.querySelectorAll) return;
    var links = document.querySelectorAll('a[data-studio-href], a[href^="/studio"], a[href^="/mapa"]');
    for (var i = 0; i < links.length; i++) {
      var el = links[i];
      var original = el.getAttribute("data-studio-href");
      if (!original) {
        var currentHref = el.getAttribute("href") || "";
        if (currentHref.indexOf("/studio") === 0 || currentHref.indexOf("/mapa") === 0) {
          original = currentHref;
          el.setAttribute("data-studio-href", original);
        }
      }
      if (!original) continue;
      if (signedIn) {
        el.setAttribute("href", original);
      } else {
        el.setAttribute("href", buildLoginHref(original));
      }
    }
  }

  function paint(data) {
    var access = (data && data.access) || {};
    var user = (data && data.user) || {};
    var signedIn = Boolean(user.signed_in);
    if (document.body) {
      document.body.classList.toggle("is-signed-in", signedIn);
      document.body.classList.toggle("can-view-investors", Boolean(access.can_view_investors));
      document.body.classList.toggle("can-view-technology", Boolean(access.can_view_technology));
    }

    syncStudioLinks(signedIn);

    var btn = document.getElementById("headerAccountBtn");
    if (!btn) return;
    if (signedIn) {
      var av = resolveAvatar(data, user);
      var name = user.name || "Explorador";
      var planInfo = getPlanTier(user.plan);
      btn.className = "header-user-chip";
      btn.setAttribute("href", "/cuenta");
      btn.setAttribute("title", "Mi Espacio Personal (" + planInfo.shortLabel + ")");
      btn.innerHTML =
        '<img class="header-user-avatar" src="' + esc(av.url) + '" alt="' + esc(av.label) + '">' +
        '<span class="header-user-name">' + esc(name) + "</span>" +
        '<span class="header-user-plan">' + esc(planInfo.shortLabel) + "</span>";
    } else {
      btn.className = "header-auth-btn";
      btn.setAttribute("href", buildLoginHref());
      btn.setAttribute("title", "Iniciar sesión o crear cuenta");
      btn.textContent = "Iniciar sesión";
    }
  }

  async function logout(options) {
    try {
      await window.fetch("/api/account/logout", {
        method: "POST",
        headers: { Accept: "application/json" }
      });
    } catch (_err) {
      /* ignore network errors on logout */
    }
    clearToken();
    paint({
      user: { signed_in: false },
      access: { can_view_investors: false, can_view_technology: false }
    });
    if (!options || options.redirect !== false) {
      window.location.href = "/login";
    }
  }

  window.boletariaAuth = {
    getToken: getToken,
    setToken: setToken,
    clearToken: clearToken,
    logout: logout
  };

  window.boletariaGetPlanTier = getPlanTier;

  window.refreshBoletariaHeaderAuth = async function (optionalData) {
    if (optionalData) {
      paint(optionalData);
      return optionalData;
    }
    try {
      var resp = await window.fetch("/api/account", { headers: { Accept: "application/json" } });
      if (!resp.ok) {
        paint({
          user: { signed_in: false },
          access: { can_view_investors: false, can_view_technology: false }
        });
        return null;
      }
      var data = await resp.json();
      paint(data);
      return data;
    } catch (_err) {
      paint({
        user: { signed_in: false },
        access: { can_view_investors: false, can_view_technology: false }
      });
      return null;
    }
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      syncStudioLinks(false);
      window.refreshBoletariaHeaderAuth();
    });
  } else {
    syncStudioLinks(false);
    window.refreshBoletariaHeaderAuth();
  }
})();
