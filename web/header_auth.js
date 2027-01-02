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
        var ours = headers.get("authorization") === "Bearer " + token;
        var method = String((init && init.method) || (input && input.method) || "GET").toUpperCase();
        return nativeFetch(input, nextInit).then(function (resp) {
          if (!ours || getToken() !== token) return resp;
          var fresh = resp.headers.get("X-Boletaria-Token");
          if (fresh) setToken(fresh);
          if (resp.status !== 401) return resp;
          return resp.clone().json().catch(function () { return {}; }).then(function (why) {
            if (why.code !== "SESSION_EXPIRED" && why.code !== "ACCOUNT_GONE") return resp;
            // Sin quitar el token caducado fallaría hasta el mapa, que no necesita cuenta
            clearToken();
            return method === "GET" ? nativeFetch(input, init) : resp;
          });
        });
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
        badge: "Gratis",
        canUseRecolector: false,
        canDownloadOffline: false
      };
    }
    if (
      raw.indexOf("profesional") !== -1 ||
      raw.indexOf("guía") !== -1 ||
      raw.indexOf("guia") !== -1 ||
      raw.indexOf("b2b") !== -1
    ) {
      return {
        tier: "professional",
        shortLabel: "Profesional",
        badge: "Profesional",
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
        badge: "Pro+",
        canUseRecolector: true,
        canDownloadOffline: true
      };
    }
    return {
      tier: "pro",
      shortLabel: "Pro",
      badge: "Pro",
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

  function ensureProfileMenuStyles() {
    if (document.getElementById("boletariaProfileMenuStyles")) return;
    var style = document.createElement("style");
    style.id = "boletariaProfileMenuStyles";
    style.textContent =
      ".header-profile-wrap{position:relative;display:inline-flex;align-items:center;}" +
      ".header-user-chip{cursor:pointer;}" +
      ".header-user-caret{font-size:10px;opacity:0.65;margin-left:1px;transition:transform 0.16s ease;}" +
      ".header-profile-wrap.is-open .header-user-caret{transform:rotate(180deg);opacity:1;}" +
      ".header-profile-menu{position:absolute;top:calc(100% + 8px);right:0;min-width:242px;background:#F3F0E8;border:1px solid #191918;border-radius:0;box-shadow:4px 4px 0 rgba(25,25,24,0.16);z-index:1200;padding:6px 0;color:#191918;font-family:'Inter',-apple-system,BlinkMacSystemFont,sans-serif;}" +
      ".header-profile-menu[hidden]{display:none !important;}" +
      ".hpm-head{padding:9px 14px 10px;border-bottom:1px solid #C8C1B2;display:flex;flex-direction:column;gap:2px;}" +
      ".hpm-name{font-family:'Newsreader',Georgia,serif;font-size:17px;font-weight:500;color:#191918;line-height:1.15;}" +
      ".hpm-meta{font-family:'JetBrains Mono',ui-monospace,monospace;font-size:10px;letter-spacing:0.08em;text-transform:uppercase;color:#6B665D;}" +
      ".hpm-list{display:flex;flex-direction:column;padding:4px 0;}" +
      ".hpm-item{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 14px;text-decoration:none;color:#191918;font-size:13px;font-weight:500;background:transparent;border:none;width:100%;text-align:left;cursor:pointer;transition:background 0.12s ease,color 0.12s ease;}" +
      ".hpm-item:hover{background:#EAE5D8;color:#191918;}" +
      ".hpm-item-arrow{font-size:11px;color:#6B665D;}" +
      ".hpm-sep{height:1px;background:#C8C1B2;margin:4px 0;}" +
      ".hpm-logout{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 14px;color:#991B1B;font-size:13px;font-weight:600;background:transparent;border:none;width:100%;text-align:left;cursor:pointer;transition:background 0.12s ease,color 0.12s ease;}" +
      ".hpm-logout:hover{background:rgba(185,28,28,0.09);color:#7F1D1D;}";
    document.head.appendChild(style);
  }

  function closeHeaderProfileMenu() {
    var wrap = document.getElementById("headerProfileWrap");
    var menu = document.getElementById("headerProfileMenu");
    var btn = document.getElementById("headerAccountBtn");
    if (wrap) wrap.classList.remove("is-open");
    if (menu) menu.hidden = true;
    if (btn) btn.setAttribute("aria-expanded", "false");
  }

  function ensureHeaderProfileMenu(btn, name, email, planLabel) {
    ensureProfileMenuStyles();
    var wrap = document.getElementById("headerProfileWrap");
    if (!wrap) {
      wrap = document.createElement("div");
      wrap.className = "header-profile-wrap";
      wrap.id = "headerProfileWrap";
      if (btn.parentNode) {
        btn.parentNode.insertBefore(wrap, btn);
        wrap.appendChild(btn);
      }
    }
    var menu = document.getElementById("headerProfileMenu");
    if (!menu) {
      menu = document.createElement("div");
      menu.className = "header-profile-menu";
      menu.id = "headerProfileMenu";
      menu.setAttribute("role", "menu");
      menu.hidden = true;
      wrap.appendChild(menu);

      if (!window.__boletariaHeaderMenuBound) {
        window.__boletariaHeaderMenuBound = true;
        document.addEventListener("click", function (ev) {
          var w = document.getElementById("headerProfileWrap");
          if (w && !w.contains(ev.target)) {
            closeHeaderProfileMenu();
          }
        });
        document.addEventListener("keydown", function (ev) {
          if (ev.key === "Escape") closeHeaderProfileMenu();
        });
      }
    }

    var metaTxt = "Plan " + planLabel + (email ? " · " + email : "");
    menu.innerHTML =
      '<div class="hpm-head">' +
        '<span class="hpm-name">' + esc(name) + "</span>" +
        '<span class="hpm-meta">' + esc(metaTxt) + "</span>" +
      "</div>" +
      '<div class="hpm-list">' +
        '<a class="hpm-item" role="menuitem" href="/cuenta#calendario"><span>Calendario</span><span class="hpm-item-arrow">&rarr;</span></a>' +
        '<a class="hpm-item" role="menuitem" href="/cuenta#permisos"><span>Permisos</span><span class="hpm-item-arrow">&rarr;</span></a>' +
        '<a class="hpm-item" role="menuitem" href="/cuenta#informes"><span>Mis informes y colectas</span><span class="hpm-item-arrow">&rarr;</span></a>' +
        '<a class="hpm-item" role="menuitem" href="/cuenta#imagenes"><span>Imágenes</span><span class="hpm-item-arrow">&rarr;</span></a>' +
        '<a class="hpm-item" role="menuitem" href="/cuenta#perfil"><span>Mi perfil y Mi Boletáculo</span><span class="hpm-item-arrow">&rarr;</span></a>' +
      "</div>" +
      '<div class="hpm-sep" role="separator"></div>' +
      '<button type="button" class="hpm-logout" id="hpmLogoutBtn" role="menuitem"><span>Cerrar sesión</span><span aria-hidden="true">&#8599;</span></button>';

    menu.querySelectorAll("a.hpm-item").forEach(function (a) {
      a.addEventListener("click", function () {
        closeHeaderProfileMenu();
      });
    });
    var logoutBtn = document.getElementById("hpmLogoutBtn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", function () {
        closeHeaderProfileMenu();
        logout();
      });
    }

    if (!btn.__boletariaMenuClickBound) {
      btn.__boletariaMenuClickBound = true;
      btn.addEventListener("click", function (ev) {
        if (!document.body || !document.body.classList.contains("is-signed-in")) return;
        ev.preventDefault();
        ev.stopPropagation();
        var m = document.getElementById("headerProfileMenu");
        var w = document.getElementById("headerProfileWrap");
        if (!m || !w) return;
        var opening = m.hidden;
        m.hidden = !opening;
        w.classList.toggle("is-open", opening);
        btn.setAttribute("aria-expanded", opening ? "true" : "false");
      });
    }
    btn.setAttribute("aria-haspopup", "menu");
    btn.setAttribute("aria-expanded", menu.hidden ? "false" : "true");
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
      btn.setAttribute("title", "Menú de perfil (" + planInfo.shortLabel + ")");
      btn.innerHTML =
        '<img class="header-user-avatar" src="' + esc(av.url) + '" alt="' + esc(av.label) + '">' +
        '<span class="header-user-name">' + esc(name) + "</span>" +
        '<span class="header-user-plan">' + esc(planInfo.shortLabel) + "</span>" +
        '<span class="header-user-caret" aria-hidden="true">&#9662;</span>';
      ensureHeaderProfileMenu(btn, name, user.email || "", planInfo.shortLabel);
    } else {
      closeHeaderProfileMenu();
      btn.className = "header-auth-btn";
      btn.setAttribute("href", buildLoginHref("/cuenta"));
      btn.setAttribute("title", "Iniciar sesión o crear cuenta");
      btn.removeAttribute("aria-haspopup");
      btn.removeAttribute("aria-expanded");
      btn.textContent = "Iniciar sesión";
    }
  }

  async function clearBrowserCaches() {
    try {
      if (typeof window !== "undefined" && "caches" in window && window.caches && typeof window.caches.keys === "function") {
        var keys = await window.caches.keys();
        await Promise.all(keys.map(function (k) { return window.caches.delete(k); }));
      }
    } catch (_err) {
      /* ignore cache storage errors */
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
    await clearBrowserCaches();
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
    clearBrowserCaches: clearBrowserCaches,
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
