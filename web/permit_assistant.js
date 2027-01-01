/* Boletaria — Web 2-Step Permit Assistant (open official portal, attach PDF/photo to wallet, .ics reminder & funnel metrics) */
(function () {
  "use strict";

  let modalEl = null;
  let state = {
    plan: null,
    step: "open", // "open" | "save" | "done"
    flowId: "",
    saving: false,
    wentToPortal: false,
    saved: null, // lo que se ha guardado de verdad: las fechas del formulario pueden cambiar
  };

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function isoToEs(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ""));
    return m ? `${m[3]}/${m[2]}/${m[1]}` : String(iso || "");
  }

  function hostOf(url) {
    try {
      return new URL(url).hostname.toLowerCase();
    } catch (_) {
      return "";
    }
  }

  function makeFlowId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID().replace(/-/g, "").slice(0, 24);
    }
    return "w" + Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
  }

  function reportFunnel(step, extra) {
    if (!state.plan) return;
    const body = Object.assign(
      {
        step,
        surface: "web",
        coto: state.plan.coto || "",
        portal_host: hostOf(state.plan.url || ""),
        flow_id: state.flowId || "",
      },
      extra || {}
    );
    try {
      fetch("/api/metrics/permit-funnel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        keepalive: true,
      }).catch(() => {});
    } catch (_) {}
  }

  function injectStyles() {
    if (document.getElementById("boletariaPermitAssistantStyles")) return;
    const style = document.createElement("style");
    style.id = "boletariaPermitAssistantStyles";
    style.textContent = `
      .bpa-backdrop {
        position: fixed; inset: 0; z-index: 12000;
        background: rgba(7, 14, 12, 0.72);
        backdrop-filter: blur(6px);
        display: flex; align-items: center; justify-content: center;
        padding: 16px;
        font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      }
      .bpa-backdrop[hidden] { display: none; }
      .bpa-dialog {
        width: 100%; max-width: 500px; max-height: 90vh;
        background: #101916; color: #eef3ef;
        border: 1px solid rgba(255,255,255,0.12);
        border-radius: 16px;
        box-shadow: 0 24px 60px rgba(0,0,0,0.52);
        display: flex; flex-direction: column; overflow: hidden;
      }
      body.studio-theme-light .bpa-dialog {
        background: #ffffff; color: #16211c;
        border-color: rgba(20, 42, 32, 0.14);
        box-shadow: 0 22px 54px rgba(15, 32, 24, 0.18);
      }
      .bpa-head {
        display: flex; align-items: flex-start; justify-content: space-between; gap: 12px;
        padding: 16px 18px 12px;
        border-bottom: 1px solid rgba(255,255,255,0.09);
      }
      body.studio-theme-light .bpa-head { border-bottom-color: rgba(20,42,32,0.10); }
      .bpa-step {
        font-size: 14px; font-weight: 600;
        color: #34d399;
      }
      body.studio-theme-light .bpa-step { color: #167956; }
      .bpa-title {
        margin: 3px 0 0; font-size: 20px; font-weight: 700; line-height: 1.25;
      }
      .bpa-close {
        background: transparent; border: 1px solid rgba(255,255,255,0.14); color: inherit;
        width: 44px; height: 44px; border-radius: 8px; cursor: pointer; font-size: 18px; line-height: 1;
        flex-shrink: 0;
      }
      body.studio-theme-light .bpa-close { border-color: rgba(20,42,32,0.16); }
      .bpa-dialog strong { color: inherit; }
      .bpa-small { font-size: 14px; opacity: 0.8; margin-top: 6px; }
      .bpa-body {
        padding: 16px 18px 18px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;
        font-size: 16px; line-height: 1.5;
      }
      .bpa-card {
        background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.10);
        border-radius: 12px; padding: 12px 13px;
      }
      body.studio-theme-light .bpa-card {
        background: #f5f8f6; border-color: rgba(20,42,32,0.11);
      }
      .bpa-meta-grid {
        display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px;
      }
      .bpa-meta-k { font-size: 14px; opacity: 0.72; display: block; }
      .bpa-meta-v { font-weight: 600; font-size: 16px; }
      .bpa-note {
        font-size: 15px;
        background: rgba(52, 211, 153, 0.09); border: 1px solid rgba(52, 211, 153, 0.25);
        border-radius: 10px; padding: 9px 11px;
      }
      body.studio-theme-light .bpa-note {
        background: rgba(22, 121, 86, 0.07); border-color: rgba(22, 121, 86, 0.22);
      }
      .bpa-err {
        font-size: 15px; background: rgba(239, 68, 68, 0.13); border: 1px solid rgba(239, 68, 68, 0.35);
        color: #fca5a5; border-radius: 10px; padding: 9px 11px;
      }
      body.studio-theme-light .bpa-err { color: #991b1b; background: #fef2f2; border-color: #fecaca; }
      .bpa-field-grid {
        display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px;
      }
      @media (max-width: 520px) { .bpa-field-grid, .bpa-meta-grid { grid-template-columns: 1fr; } }
      .bpa-label {
        display: flex; flex-direction: column; gap: 4px; margin: 0; font-size: 15px; font-weight: 600;
        color: inherit; font-family: inherit; text-transform: none; letter-spacing: 0;
      }
      .bpa-dialog .bpa-input {
        width: 100%; min-height: 46px; margin: 0; box-sizing: border-box; padding: 8px 10px; border-radius: 8px;
        border: 1px solid rgba(255,255,255,0.16); background: rgba(0,0,0,0.28); color: inherit;
        font-size: 16px; font-family: inherit;
      }
      body.studio-theme-light .bpa-input {
        border-color: rgba(20,42,32,0.22); background: #ffffff;
      }
      .bpa-upload-box {
        border: 1.5px dashed rgba(52, 211, 153, 0.45);
        background: rgba(52, 211, 153, 0.05);
        border-radius: 12px; padding: 12px;
        display: flex; flex-direction: column; gap: 6px;
      }
      body.studio-theme-light .bpa-upload-box {
        border-color: rgba(22, 121, 86, 0.38);
        background: rgba(22, 121, 86, 0.04);
      }
      .bpa-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 2px; }
      /* El botón principal, siempre a la vista aunque haya que bajar para leer */
      .bpa-body > .bpa-actions { position: sticky; bottom: -18px; padding: 10px 0 18px; margin-bottom: -18px; background: #101916; }
      body.studio-theme-light .bpa-body > .bpa-actions { background: #ffffff; }
      .bpa-btn {
        flex: 1 1 auto; min-height: 48px; padding: 9px 14px; border-radius: 10px;
        font-size: 16px; font-weight: 700; cursor: pointer; border: none;
        display: inline-flex; align-items: center; justify-content: center; gap: 6px;
        text-decoration: none;
      }
      .bpa-btn-primary { background: #1b8a5a; color: #ffffff; }
      .bpa-btn-primary:hover { background: #16764c; }
      .bpa-btn-primary:disabled { opacity: 0.55; cursor: not-allowed; }
      .bpa-btn-soft {
        background: rgba(255,255,255,0.07); color: inherit;
        border: 1px solid rgba(255,255,255,0.14); font-weight: 600;
      }
      body.studio-theme-light .bpa-btn-soft {
        background: #f0f5f2; border-color: rgba(20,42,32,0.16);
      }
      .bpa-link-row {
        display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
        font-size: 15px;
      }
      .bpa-link {
        background: none; border: none; padding: 0; color: #34d399; cursor: pointer;
        text-decoration: underline; font-size: 15px; text-align: left; font-family: inherit;
      }
      body.studio-theme-light .bpa-link { color: #167956; }
    `;
    document.head.appendChild(style);
  }

  function ensureModal() {
    if (modalEl) return modalEl;
    injectStyles();
    modalEl = document.createElement("div");
    modalEl.id = "boletariaPermitAssistantModal";
    modalEl.className = "bpa-backdrop";
    modalEl.hidden = true;
    modalEl.setAttribute("role", "dialog");
    modalEl.setAttribute("aria-modal", "true");
    modalEl.setAttribute("aria-labelledby", "bpaTitle");
    modalEl.addEventListener("click", (ev) => {
      if (ev.target === modalEl) close();
    });
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && modalEl && !modalEl.hidden) close();
    });
    document.body.appendChild(modalEl);
    return modalEl;
  }

  function close() {
    if (modalEl) modalEl.hidden = true;
    state.plan = null;
  }

  function downloadIcsReminder(permit) {
    const day = String(permit.from || "").replace(/-/g, "");
    if (!/^\d{8}$/.test(day)) return;
    const nextDayDate = new Date(permit.from + "T12:00:00Z");
    nextDayDate.setUTCDate(nextDayDate.getUTCDate() + 1);
    const nextDay = nextDayDate.toISOString().slice(0, 10).replace(/-/g, "");
    const stamp = new Date().toISOString().replace(/[-:]/g, "").slice(0, 15) + "Z";
    const safeCoto = String(permit.coto || "Coto micológico").replace(/[\r\n;,]/g, " ");
    const ics = [
      "BEGIN:VCALENDAR",
      "VERSION:2.0",
      "PRODID:-//Boletaria//Asistente de Permisos//ES",
      "BEGIN:VEVENT",
      `UID:boletaria-permit-${day}-${makeFlowId()}@boletaria.es`,
      `DTSTAMP:${stamp}`,
      `DTSTART;VALUE=DATE:${day}`,
      `DTEND;VALUE=DATE:${nextDay}`,
      `SUMMARY:Permiso de setas — ${safeCoto}`,
      `DESCRIPTION:Lleva el permiso original y el DNI.${permit.quota ? ` Máximo ${permit.quota} kg al día.` : ""}`,
      "BEGIN:VALARM",
      "TRIGGER:-PT16H",
      "ACTION:DISPLAY",
      `DESCRIPTION:Mañana tienes permiso en ${safeCoto}. Lleva el original y el DNI.`,
      "END:VALARM",
      "BEGIN:VALARM",
      "TRIGGER:PT7H",
      "ACTION:DISPLAY",
      `DESCRIPTION:Hoy empieza tu permiso en ${safeCoto}. Lleva el original y el DNI.`,
      "END:VALARM",
      "END:VEVENT",
      "END:VCALENDAR",
    ].join("\r\n");

    const blob = new Blob([ics], { type: "text/calendar;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `permiso-${permit.from}.ics`;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => {
      URL.revokeObjectURL(a.href);
      a.remove();
    }, 500);
  }

  function openOfficialPortal() {
    if (!state.plan || !/^https:\/\//i.test(state.plan.url || "")) return;
    reportFunnel("portal_opened");
    state.wentToPortal = true;
    window.open(state.plan.url, "_blank", "noopener,noreferrer");
  }

  function render() {
    if (!modalEl || !state.plan) return;
    const plan = state.plan;
    const titles = {
      open: "1 de 2 · Ir a la web oficial",
      save: "2 de 2 · Adjunta tu PDF",
      done: "Permiso guardado",
    };

    let bodyHtml = "";

    if (state.step === "open") {
      const dateTxt = plan.day_text || (plan.date ? isoToEs(plan.date) : "Elígelo en la web");
      const validTxt = plan.valid_to && plan.valid_to !== plan.date ? `${dateTxt}, hasta el ${isoToEs(plan.valid_to)}` : dateTxt;
      const quotaTxt = plan.quota_kg ? `${plan.quota_kg} kg al día` : "Míralo en su web";

      bodyHtml += `
        <div class="bpa-card">
          <div class="bpa-meta-grid">
            <div><span class="bpa-meta-k">Para el</span><span class="bpa-meta-v">${esc(validTxt)}</span></div>
            <div><span class="bpa-meta-k">Máximo</span><span class="bpa-meta-v">${esc(quotaTxt)}</span></div>
            <div><span class="bpa-meta-k">Web oficial</span><span class="bpa-meta-v">${esc(hostOf(plan.url))}</span></div>
          </div>
        </div>
        ${plan.note ? `<div class="bpa-card"><strong>Antes de pagar</strong><div>${esc(plan.note)}</div><div class="bpa-small">El precio y las normas pueden cambiar: manda lo que diga la web oficial.</div></div>` : ""}
        <div class="bpa-note">
          <strong>Lo tramitas y lo pagas directamente en su web oficial.</strong>
          Luego vuelve aquí con el PDF o una foto y lo guardas en tu cartera.
        </div>
        <div class="bpa-link-row">
          <button type="button" class="bpa-link" id="bpaSkipToSaveBtn">Ya tengo el permiso: adjuntar PDF ahora &rarr;</button>
        </div>
        <div class="bpa-actions">
          <button type="button" class="bpa-btn bpa-btn-primary" id="bpaGoPortalBtn">${esc(plan.button || "Abrir web oficial")} &#8599;</button>
        </div>
      `;
    } else if (state.step === "save") {
      bodyHtml += `
        <div class="bpa-note">
          ${state.wentToPortal ? `Hemos abierto <strong>${esc(hostOf(plan.url))}</strong> en otra pestaña. Al terminar, sube` : "Sube"} aquí el PDF o una foto del permiso y lo tendrás en tu cuenta.
        </div>
        <form id="bpaSaveForm" style="display:flex;flex-direction:column;gap:10px">
          <div class="bpa-upload-box">
            <label class="bpa-label">
              <span>PDF o foto del permiso</span>
              <input class="bpa-input" name="document" id="bpaDocInput" type="file" accept="application/pdf,image/*" />
            </label>
            <div class="bpa-small">Se guarda en tu cuenta de Boletaria, para verlo en la web y en el móvil.</div>
          </div>
          <label class="bpa-label">
            <span>Coto o municipio</span>
            <input class="bpa-input" name="coto_name" required value="${esc(plan.coto || "")}" />
          </label>
          <div class="bpa-field-grid">
            <label class="bpa-label">
              <span>Válido desde</span>
              <input class="bpa-input" name="valid_from" type="date" required value="${esc(plan.date || "")}" />
            </label>
            <label class="bpa-label">
              <span>Válido hasta</span>
              <input class="bpa-input" name="valid_to" type="date" required value="${esc(plan.valid_to || plan.date || "")}" />
            </label>
          </div>
          <div class="bpa-field-grid">
            <label class="bpa-label">
              <span>Código del permiso (opcional si subes PDF)</span>
              <input class="bpa-input" name="code" placeholder="Ej. MS-2027-0412" />
            </label>
            <label class="bpa-label">
              <span>Cupo diario (kg)</span>
              <input class="bpa-input" name="daily_quota_kg" type="number" step="0.5" min="1" max="50" value="${esc(plan.quota_kg || "")}" placeholder="Si lo pone" />
            </label>
          </div>
          <div id="bpaSaveErr"></div>
          <div class="bpa-actions">
            <button type="button" class="bpa-btn bpa-btn-soft" id="bpaReopenPortalBtn">Abrir web otra vez &#8599;</button>
            <button type="submit" class="bpa-btn bpa-btn-primary" id="bpaSubmitSaveBtn">${state.saving ? "Guardando…" : "Guardar en Mis permisos"}</button>
          </div>
        </form>
      `;
    } else if (state.step === "done") {
      bodyHtml += `
        <div class="bpa-note">
          <strong>¡Guardado en tu cartera!</strong> Ya tienes el permiso de <strong>${esc(state.saved.coto)}</strong> en <a class="bpa-link" href="/cuenta#permisos">Mi cuenta &rarr; Permisos</a>. Recuerda llevar también el DNI en el monte.
        </div>
        <div class="bpa-actions">
          ${state.saved.from ? `<button type="button" class="bpa-btn bpa-btn-soft" id="bpaIcsBtn">Ponerlo en mi calendario</button>` : ""}
          <button type="button" class="bpa-btn bpa-btn-primary" id="bpaDoneCloseBtn">Listo</button>
        </div>
      `;
    }

    modalEl.innerHTML = `
      <div class="bpa-dialog">
        <div class="bpa-head">
          <div>
            <div class="bpa-step">${esc(titles[state.step] || "")}</div>
            <h2 class="bpa-title" id="bpaTitle">Permiso de ${esc(plan.coto || "coto micológico")}</h2>
          </div>
          <button type="button" class="bpa-close" id="bpaCloseBtn" aria-label="Cerrar">&times;</button>
        </div>
        <div class="bpa-body">${bodyHtml}</div>
      </div>
    `;

    modalEl.querySelector("#bpaCloseBtn")?.addEventListener("click", close);

    if (state.step === "open") {
      modalEl.querySelector("#bpaGoPortalBtn")?.addEventListener("click", () => {
        openOfficialPortal();
        state.step = "save";
        render();
      });
      modalEl.querySelector("#bpaSkipToSaveBtn")?.addEventListener("click", () => {
        state.step = "save";
        render();
      });
    } else if (state.step === "save") {
      modalEl.querySelector("#bpaReopenPortalBtn")?.addEventListener("click", openOfficialPortal);
      modalEl.querySelector("#bpaSaveForm")?.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        if (state.saving) return;
        const form = ev.currentTarget;
        const fd = new FormData(form);
        const fileInp = form.querySelector("#bpaDocInput");
        const hasDoc = Boolean(fileInp && fileInp.files && fileInp.files.length > 0);
        const codeVal = String(fd.get("code") || "").trim();
        const errEl = modalEl.querySelector("#bpaSaveErr");
        if (!codeVal && !hasDoc) {
          if (errEl) errEl.innerHTML = `<div class="bpa-err">Adjunta el PDF o una foto del permiso, o escribe el código.</div>`;
          return;
        }
        const fromVal = String(fd.get("valid_from") || "");
        const toVal = String(fd.get("valid_to") || "");
        if (fromVal && toVal && toVal < fromVal) {
          if (errEl) errEl.innerHTML = `<div class="bpa-err">La fecha «hasta» no puede ser anterior a «desde».</div>`;
          return;
        }
        fd.set("municipality", String(fd.get("coto_name") || plan.coto || ""));
        state.saving = true;
        const submitBtn = modalEl.querySelector("#bpaSubmitSaveBtn");
        if (submitBtn) {
          submitBtn.disabled = true;
          submitBtn.textContent = "Guardando…";
        }
        try {
          const resp = await fetch("/api/account/permits", { method: "POST", body: fd });
          const data = await resp.json().catch(() => ({}));
          if (!resp.ok) {
            if (errEl) errEl.innerHTML = `<div class="bpa-err">${esc(data.error || (resp.status === 401 ? "Inicia sesión para guardar permisos en tu cuenta." : "No se pudo guardar el permiso."))}</div>`;
            state.saving = false;
            if (submitBtn) {
              submitBtn.disabled = false;
              submitBtn.textContent = "Guardar en Mis permisos";
            }
            return;
          }
          state.saved = { coto: String(fd.get("coto_name") || plan.coto), from: fromVal, quota: String(fd.get("daily_quota_kg") || "") };
          reportFunnel("saved", { has_document: hasDoc });
          state.saving = false;
          if (typeof window.refreshAccountState === "function") {
            try { window.refreshAccountState(); } catch (_) {}
          }
          state.step = "done";
          render();
        } catch (_) {
          if (errEl) errEl.innerHTML = `<div class="bpa-err">Error de conexión al guardar el permiso. Inténtalo de nuevo.</div>`;
          state.saving = false;
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = "Guardar en Mis permisos";
          }
        }
      });
    } else if (state.step === "done") {
      modalEl.querySelector("#bpaIcsBtn")?.addEventListener("click", () => downloadIcsReminder(state.saved));
      modalEl.querySelector("#bpaDoneCloseBtn")?.addEventListener("click", close);
    }
  }

  function open(plan) {
    if (!plan || typeof plan.url !== "string" || !/^https:\/\//i.test(plan.url)) {
      return false;
    }
    ensureModal();
    state = {
      plan: {
        coto: String(plan.coto || "Coto micológico"),
        url: plan.url,
        button: String(plan.button || "Abrir web oficial"),
        note: String(plan.note || ""),
        date: String(plan.date || ""),
        day_text: String(plan.day_text || ""),
        valid_to: String(plan.valid_to || plan.date || ""),
        quota_kg: Number(plan.quota_kg) || null, // sin dato no se inventa: pasarse de kilos es una multa
      },
      step: "open",
      flowId: makeFlowId(),
      saving: false,
      wentToPortal: false,
      saved: null,
    };
    modalEl.hidden = false;
    render();
    reportFunnel("opened");
    return true;
  }

  // Cualquier enlace con `data-permit-plan` abre la ventana. Sin JavaScript, o si algo falla, sigue siendo un enlace normal
  document.addEventListener("click", (ev) => {
    if (ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
    const link = ev.target && ev.target.closest ? ev.target.closest("a[data-permit-plan]") : null;
    if (!link) return;
    try {
      if (open(JSON.parse(link.dataset.permitPlan))) ev.preventDefault();
    } catch (_) {}
  });

  window.BoletariaPermitAssistant = { open, close };
})();
