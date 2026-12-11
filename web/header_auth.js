/* Boletaria — dynamic header account pill shared by all editorial pages. */
(function () {
  "use strict";

  var DEFAULT_AVATAR = "avatar_01_explorador";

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
        return { url: list[i].url || "/static/images/avatars/" + id + ".png", label: list[i].label || "Avatar Boletaria" };
      }
    }
    return { url: "/static/images/avatars/" + id + ".png", label: "Avatar Boletaria" };
  }

  function paint(data) {
    var btn = document.getElementById("headerAccountBtn");
    if (!btn) return;
    var user = (data && data.user) || {};
    if (user.signed_in) {
      var av = resolveAvatar(data, user);
      var name = user.name || "Explorador Beta";
      btn.className = "header-user-chip";
      btn.setAttribute("href", "/cuenta");
      btn.setAttribute("title", "Mi Espacio Personal");
      btn.innerHTML =
        '<img class="header-user-avatar" src="' + esc(av.url) + '" alt="' + esc(av.label) + '">' +
        '<span class="header-user-name">' + esc(name) + "</span>";
    } else {
      btn.className = "header-auth-btn";
      btn.setAttribute("href", "/cuenta");
      btn.setAttribute("title", "Iniciar sesión o crear cuenta Beta");
      btn.textContent = "Iniciar sesión";
    }
  }

  window.refreshBoletariaHeaderAuth = async function (optionalData) {
    if (optionalData) {
      paint(optionalData);
      return optionalData;
    }
    try {
      var resp = await fetch("/api/account", { headers: { Accept: "application/json" } });
      if (!resp.ok) return null;
      var data = await resp.json();
      paint(data);
      return data;
    } catch (err) {
      return null;
    }
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      window.refreshBoletariaHeaderAuth();
    });
  } else {
    window.refreshBoletariaHeaderAuth();
  }
})();
