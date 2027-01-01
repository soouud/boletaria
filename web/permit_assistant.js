/* Boletaria — Web 3-Step Permit Assistant (local-only profile, 1-click copy, PDF wallet save, .ics reminder & funnel metrics) */
(function () {
  "use strict";

  const HOLDER_STORAGE_KEY = "boletaria_permit_holder_v1";
  const DNI_LETTERS = "TRWAGMYFPDXBNJZSQVHLCKE";

  const FIELDS = [
    { key: "nombre", label: "Nombre", placeholder: "Ej. Ana", type: "text", autocomplete: "given-name" },
    { key: "apellidos", label: "Apellidos", placeholder: "Ej. García López", type: "text", autocomplete: "family-name" },
    { key: "dni", label: "DNI, NIE o pasaporte", placeholder: "Ej. 12345678Z", type: "text", autocomplete: "off" },
    { key: "correo", label: "Correo (donde llega el permiso)", placeholder: "tu@correo.es", type: "email", autocomplete: "email" },
    { key: "movil", label: "Móvil", placeholder: "600 000 000", type: "tel", autocomplete: "tel" },
    { key: "cp", label: "Código postal de empadronamiento", placeholder: "28001", type: "text", autocomplete: "postal-code" },
  ];

  let modalEl = null;
  let state = {
    plan: null,
    step: "prepare",
    editingHolder: false,
    flowId: "",
    savedPermit: null,
    saving: false,
    selectedFile: null,
  };

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function cleanDni(raw) {
    return String(raw || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
  }

  function dniLooksWrong(raw) {
    const s = cleanDni(raw);
    if (!s) return false;
    const m = /^([XYZ]?)(\d{7,8})([A-Z])$/.exec(s);
    if (!m) return false;
    const prefix = m[1] === "X" ? "0" : m[1] === "Y" ? "1" : m[1] === "Z" ? "2" : "";
    const num = parseInt(prefix + m[2], 10);
    if (!Number.isFinite(num)) return false;
    return DNI_LETTERS[num % 23] !== m[3];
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

  function loadHolder() {
    try {
      const raw = window.localStorage.getItem(HOLDER_STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== "object") return null;
      const hasAny = FIELDS.some((f) => String(parsed[f.key] || "").trim());
      return hasAny ? parsed : null;
    } catch (_) {
      return null;
    }
  }

  function saveHolder(obj) {
    try {
      window.localStorage.setItem(HOLDER_STORAGE_KEY, JSON.stringify(obj));
      return true;
    } catch (_) {
      return false;
    }
  }

  function forgetHolder() {
    try {
      window.localStorage.removeItem(HOLDER_STORAGE_KEY);
    } catch (_) {}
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
        width: 100%; max-width: 540px; max-height: 90vh;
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
        font-size: 11px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;
        color: #34d399;
      }
      body.studio-theme-light .bpa-step { color: #167956; }
      .bpa-title {
        margin: 3px 0 0; font-size: 17px; font-weight: 700; line-height: 1.25;
      }
      .bpa-close {
        background: transparent; border: 1px solid rgba(255,255,255,0.14); color: inherit;
        width: 32px; height: 32px; border-radius: 8px; cursor: pointer; font-size: 18px; line-height: 1;
        flex-shrink: 0;
      }
      body.studio-theme-light .bpa-close { border-color: rgba(20,42,32,0.16); }
      .bpa-body {
        padding: 16px 18px 18px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;
        font-size: 13.5px; line-height: 1.48;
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
      .bpa-meta-k { font-size: 11px; opacity: 0.72; display: block; }
      .bpa-meta-v { font-weight: 600; font-size: 13.5px; }
      .bpa-note {
        font-size: 12.5px; opacity: 0.86;
        background: rgba(52, 211, 153, 0.09); border: 1px solid rgba(52, 211, 153, 0.25);
        border-radius: 10px; padding: 9px 11px;
      }
      body.studio-theme-light .bpa-note {
        background: rgba(22, 121, 86, 0.07); border-color: rgba(22, 121, 86, 0.22);
      }
      .bpa-warn {
        font-size: 12.5px;
        background: rgba(245, 158, 11, 0.12); border: 1px solid rgba(245, 158, 11, 0.35);
        border-radius: 10px; padding: 9px 11px; color: #fcd34d;
      }
      body.studio-theme-light .bpa-warn { color: #92400e; background: #fffbeb; border-color: #fcd34d; }
      .bpa-err {
        font-size: 12.5px; background: rgba(239, 68, 68, 0.13); border: 1px solid rgba(239, 68, 68, 0.35);
        color: #fca5a5; border-radius: 10px; padding: 9px 11px;
      }
      body.studio-theme-light .bpa-err { color: #991b1b; background: #fef2f2; border-color: #fecaca; }
      .bpa-field-grid {
        display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px;
      }
      @media (max-width: 520px) { .bpa-field-grid, .bpa-meta-grid { grid-template-columns: 1fr; } }
      .bpa-label {
        display: flex; flex-direction: column; gap: 4px; font-size: 12px; font-weight: 600;
      }
      .bpa-input {
        width: 100%; box-sizing: border-box; padding: 8px 10px; border-radius: 8px;
        border: 1px solid rgba(255,255,255,0.16); background: rgba(0,0,0,0.28); color: inherit;
        font-size: 13.5px; font-family: inherit;
      }
      body.studio-theme-light .bpa-input {
        border-color: rgba(20,42,32,0.22); background: #ffffff;
      }
      .bpa-copy-list { display: flex; flex-direction: column; gap: 7px; }
      .bpa-copy-row {
        display: flex; align-items: center; justify-content: space-between; gap: 10px;
        padding: 8px 10px; border-radius: 9px;
        background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.09);
      }
      body.studio-theme-light .bpa-copy-row {
        background: #ffffff; border-color: rgba(20,42,32,0.12);
      }
      .bpa-copy-label { font-size: 11px; opacity: 0.72; display: block; }
      .bpa-copy-val { font-weight: 600; font-size: 13.5px; word-break: break-word; }
      .bpa-copy-btn {
        flex-shrink: 0; padding: 6px 11px; border-radius: 8px; cursor: pointer;
        font-size: 12px; font-weight: 600;
        background: rgba(52, 211, 153, 0.14); color: #6ee7b7;
        border: 1px solid rgba(52, 211, 153, 0.35);
      }
      body.studio-theme-light .bpa-copy-btn {
        background: rgba(22, 121, 86, 0.10); color: #145c42; border-color: rgba(22, 121, 86, 0.30);
      }
      .bpa-copy-btn.copied { background: #16a34a; color: #ffffff; border-color: #16a34a; }
      .bpa-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 2px; }
      .bpa-btn {
        flex: 1 1 auto; min-height: 40px; padding: 9px 14px; border-radius: 10px;
        font-size: 13.5px; font-weight: 700; cursor: pointer; border: none;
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
        font-size: 12.5px; opacity: 0.85;
      }
      .bpa-link {
        background: none; border: none; padding: 0; color: #34d399; cursor: pointer;
        text-decoration: underline; font-size: 12.5px; font-family: inherit;
      }
      body.studio-theme-light .bpa-link { color: #167956; }
      .bpa-link-danger { color: #f87171; }
      body.studio-theme-light .bpa-link-danger { color: #b91c1c; }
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
    state.selectedFile = null;
    state.savedPermit = null;
  }

  function copyValue(text, btn) {
    if (!text) return;
    const flash = () => {
      if (!btn) return;
      const prev = btn.textContent;
      btn.textContent = "Copiado ✓";
      btn.classList.add("copied");
      setTimeout(() => {
        btn.textContent = prev;
        btn.classList.remove("copied");
      }, 1500);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(flash).catch(() => fallbackCopy(text, flash));
    } else {
      fallbackCopy(text, flash);
    }
  }

  function fallbackCopy(text, onOk) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      if (onOk) onOk();
    } catch (_) {}
    ta.remove();
  }

  function downloadIcsReminder(plan) {
    const day = String(plan.date || "").replace(/-/g, "");
    if (!/^\d{8}$/.test(day)) return;
    const nextDayDate = new Date(plan.date + "T12:00:00Z");
    nextDayDate.setUTCDate(nextDayDate.getUTCDate() + 1);
    const nextDay = nextDayDate.toISOString().slice(0, 10).replace(/-/g, "");
    const stamp = new Date().toISOString().replace(/[-:]/g, "").slice(0, 15) + "Z";
    const safeCoto = String(plan.coto || "Coto micológico").replace(/[\r\n;,]/g, " ");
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
      `DESCRIPTION:Lleva el permiso guardado en Boletaria junto con tu DNI. Límite orientativo: ${plan.quota_kg || 5} kg/día.`,
      "BEGIN:VALARM",
      "TRIGGER:-PT16H",
      "ACTION:DISPLAY",
      `DESCRIPTION:Mañana tienes permiso en ${safeCoto}. Revisa el PDF y tu DNI.`,
      "END:VALARM",
      "BEGIN:VALARM",
      "TRIGGER:PT7H",
      "ACTION:DISPLAY",
      `DESCRIPTION:Hoy empieza tu permiso en ${safeCoto}. Llévalo junto con tu DNI.`,
      "END:VALARM",
      "END:VEVENT",
      "END:VCALENDAR",
    ].join("\r\n");

    const blob = new Blob([ics], { type: "text/calendar;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `permiso-${plan.date || "boletaria"}.ics`;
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
    window.open(state.plan.url, "_blank", "noopener,noreferrer");
  }

  function render() {
    if (!modalEl || !state.plan) return;
    const plan = state.plan;
    const holder = loadHolder();
    const titles = {
      prepare: "1 de 3 · Prepara",
      web: "2 de 3 · En su web oficial",
      save: "3 de 3 · Guárdalo en tu cartera",
      done: "Permiso guardado",
    };

    let bodyHtml = "";

    if (state.step === "prepare") {
      const dateTxt = plan.date ? isoToEs(plan.date) : "Elige en la web";
      const validTxt = plan.valid_to && plan.valid_to !== plan.date ? `${dateTxt} – ${isoToEs(plan.valid_to)}` : dateTxt;
      const quotaTxt = plan.quota_kg ? `${plan.quota_kg} kg/día` : "Consulta en el coto";

      bodyHtml += `
        <div class="bpa-card">
          <div class="bpa-meta-grid">
            <div><span class="bpa-meta-k">Fecha prevista</span><span class="bpa-meta-v">${esc(validTxt)}</span></div>
            <div><span class="bpa-meta-k">Cupo orientativo</span><span class="bpa-meta-v">${esc(quotaTxt)}</span></div>
            <div><span class="bpa-meta-k">Web oficial</span><span class="bpa-meta-v">${esc(hostOf(plan.url))}</span></div>
            ${plan.price_hint ? `<div><span class="bpa-meta-k">Tarifa</span><span class="bpa-meta-v">${esc(plan.price_hint)}</span></div>` : ""}
          </div>
        </div>
        <div class="bpa-note">
          <strong>Tú revisas y pagas siempre en su web oficial.</strong> Boletaria no toca tu tarjeta ni marca condiciones por ti.
          Si guardas tus datos aquí abajo, se quedan <strong>solo en este navegador</strong> para copiarlos en un clic.
        </div>
      `;

      if (state.editingHolder || !holder) {
        const cur = holder || {};
        bodyHtml += `
          <div class="bpa-card">
            <div style="font-weight:700;margin-bottom:8px">Tus datos para copiar rápido (opcional · solo en este navegador)</div>
            <div class="bpa-field-grid">
              ${FIELDS.map((f) => `
                <label class="bpa-label">
                  <span>${esc(f.label)}</span>
                  <input class="bpa-input" data-bpa-field="${esc(f.key)}" type="${esc(f.type)}" autocomplete="${esc(f.autocomplete)}" placeholder="${esc(f.placeholder)}" value="${esc(cur[f.key] || "")}" />
                </label>
              `).join("")}
            </div>
            <div id="bpaHolderMsg" style="margin-top:8px"></div>
            <div class="bpa-actions" style="margin-top:10px">
              <button type="button" class="bpa-btn bpa-btn-soft" id="bpaSaveHolderBtn">Guardar solo en este navegador</button>
              ${holder ? `<button type="button" class="bpa-btn bpa-btn-soft" id="bpaCancelHolderBtn">Cancelar</button>` : ""}
            </div>
          </div>
        `;
      } else {
        bodyHtml += `
          <div class="bpa-card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px">
              <strong>Datos listos en este navegador</strong>
              <span style="font-size:11.5px;opacity:0.75">No se envían a Boletaria</span>
            </div>
            <div style="font-size:13px;opacity:0.9">
              ${esc([holder.nombre, holder.apellidos].filter(Boolean).join(" "))}
              ${holder.dni ? ` · <strong>${esc(cleanDni(holder.dni))}</strong>` : ""}
              ${holder.correo ? `<br/>${esc(holder.correo)}` : ""}
            </div>
            <div class="bpa-link-row" style="margin-top:8px">
              <button type="button" class="bpa-link" id="bpaEditHolderBtn">Editar datos</button>
              <button type="button" class="bpa-link bpa-link-danger" id="bpaForgetHolderBtn">Borrar de este navegador</button>
            </div>
          </div>
        `;
      }

      bodyHtml += `
        <div class="bpa-actions">
          <button type="button" class="bpa-btn bpa-btn-primary" id="bpaGoPortalBtn">${esc(plan.button || "Abrir web oficial")} &#8599;</button>
        </div>
        <div class="bpa-link-row">
          <button type="button" class="bpa-link" id="bpaSkipToSaveBtn">Ya tengo el permiso: ir a guardarlo &rarr;</button>
          <a class="bpa-link" href="${esc(plan.url)}" target="_blank" rel="noopener noreferrer" id="bpaDirectLink">Abrir web directa &#8599;</a>
        </div>
      `;
    } else if (state.step === "web") {
      const copyItems = [];
      if (plan.date) copyItems.push({ label: "Fecha de salida", val: isoToEs(plan.date) });
      if (holder) {
        FIELDS.forEach((f) => {
          const val = f.key === "dni" ? cleanDni(holder[f.key]) : String(holder[f.key] || "").trim();
          if (val) copyItems.push({ label: f.label, val });
        });
      }
      bodyHtml += `
        <div class="bpa-note">
          Hemos abierto <strong>${esc(hostOf(plan.url))}</strong> en otra pestaña. Por seguridad del navegador no tocamos formularios externos:
          copia tus datos en un clic aquí abajo y pégalos en el portal oficial.
        </div>
        ${copyItems.length ? `
          <div class="bpa-copy-list">
            ${copyItems.map((it, idx) => `
              <div class="bpa-copy-row">
                <div>
                  <span class="bpa-copy-label">${esc(it.label)}</span>
                  <span class="bpa-copy-val">${esc(it.val)}</span>
                </div>
                <button type="button" class="bpa-copy-btn" data-copy-idx="${idx}">Copiar</button>
              </div>
            `).join("")}
          </div>
        ` : `
          <div class="bpa-card" style="font-size:13px;opacity:0.85">
            No has guardado datos locales en este navegador. Puedes rellenar el formulario directamente en la pestaña abierta o <button type="button" class="bpa-link" id="bpaBackPrepareBtn">añadirlos ahora</button>.
          </div>
        `}
        <div class="bpa-actions">
          <button type="button" class="bpa-btn bpa-btn-soft" id="bpaReopenPortalBtn">Abrir web oficial otra vez &#8599;</button>
          <button type="button" class="bpa-btn bpa-btn-primary" id="bpaToSaveBtn">Ya lo tengo · Guardarlo &rarr;</button>
        </div>
        <div class="bpa-link-row">
          <button type="button" class="bpa-link" id="bpaBackStep1Btn">&larr; Volver al paso 1</button>
        </div>
      `;
    } else if (state.step === "save") {
      bodyHtml += `
        <div class="bpa-note">
          Adjunta el PDF o una foto del resguardo (o escribe el código del permiso). Se guardará cifrado en tu cuenta privada de Boletaria para llevarlo en el móvil.
        </div>
        <form id="bpaSaveForm" style="display:flex;flex-direction:column;gap:10px">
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
              <span>Código / nº de permiso (opcional si adjuntas PDF)</span>
              <input class="bpa-input" name="code" placeholder="Ej. MS-2027-0412" />
            </label>
            <label class="bpa-label">
              <span>Cupo diario (kg)</span>
              <input class="bpa-input" name="daily_quota_kg" type="number" step="0.5" min="1" max="50" value="${esc(plan.quota_kg || 5)}" />
            </label>
          </div>
          <label class="bpa-label">
            <span>PDF o foto del permiso</span>
            <input class="bpa-input" name="document" id="bpaDocInput" type="file" accept="application/pdf,image/*" />
          </label>
          <div id="bpaSaveErr"></div>
          <div class="bpa-actions">
            <button type="button" class="bpa-btn bpa-btn-soft" id="bpaBackStep2Btn">&larr; Volver</button>
            <button type="submit" class="bpa-btn bpa-btn-primary" id="bpaSubmitSaveBtn">${state.saving ? "Guardando…" : "Guardar en Mis permisos"}</button>
          </div>
        </form>
      `;
    } else if (state.step === "done") {
      bodyHtml += `
        <div class="bpa-note">
          <strong>¡Guardado en tu cartera!</strong> Ya tienes el permiso de <strong>${esc(plan.coto)}</strong> en <a class="bpa-link" href="/cuenta#permisos">Mi cuenta &rarr; Permisos</a>. Recuerda llevar también el DNI en el monte.
        </div>
        <div class="bpa-actions">
          ${plan.date ? `<button type="button" class="bpa-btn bpa-btn-soft" id="bpaIcsBtn">Añadir recordatorio al calendario (.ics)</button>` : ""}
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

    if (state.step === "prepare") {
      modalEl.querySelector("#bpaSaveHolderBtn")?.addEventListener("click", () => {
        const draft = {};
        modalEl.querySelectorAll("[data-bpa-field]").forEach((inp) => {
          draft[inp.dataset.bpaField] = inp.value.trim();
        });
        const msgEl = modalEl.querySelector("#bpaHolderMsg");
        if (!draft.nombre && !draft.dni && !draft.correo) {
          if (msgEl) msgEl.innerHTML = `<div class="bpa-warn">Escribe al menos un dato para guardarlo en este navegador.</div>`;
          return;
        }
        if (dniLooksWrong(draft.dni)) {
          if (msgEl) msgEl.innerHTML = `<div class="bpa-warn">Revisa el DNI/NIE: la letra no parece cuadrar con el número. Si es correcto, pulsa «Guardar» de nuevo o continúa.</div>`;
        }
        saveHolder(draft);
        state.editingHolder = false;
        render();
      });
      modalEl.querySelector("#bpaCancelHolderBtn")?.addEventListener("click", () => {
        state.editingHolder = false;
        render();
      });
      modalEl.querySelector("#bpaEditHolderBtn")?.addEventListener("click", () => {
        state.editingHolder = true;
        render();
      });
      modalEl.querySelector("#bpaForgetHolderBtn")?.addEventListener("click", () => {
        forgetHolder();
        state.editingHolder = false;
        render();
      });
      modalEl.querySelector("#bpaGoPortalBtn")?.addEventListener("click", () => {
        // Save any typed fields automatically in localStorage before jumping to Step 2
        const inputs = modalEl.querySelectorAll("[data-bpa-field]");
        if (inputs.length) {
          const draft = {};
          let any = false;
          inputs.forEach((inp) => {
            const v = inp.value.trim();
            draft[inp.dataset.bpaField] = v;
            if (v) any = true;
          });
          if (any) saveHolder(draft);
        }
        openOfficialPortal();
        state.step = "web";
        render();
      });
      modalEl.querySelector("#bpaDirectLink")?.addEventListener("click", () => {
        reportFunnel("portal_opened");
      });
      modalEl.querySelector("#bpaSkipToSaveBtn")?.addEventListener("click", () => {
        state.step = "save";
        render();
      });
    } else if (state.step === "web") {
      const copyItems = [];
      if (plan.date) copyItems.push(isoToEs(plan.date));
      if (holder) {
        FIELDS.forEach((f) => {
          const val = f.key === "dni" ? cleanDni(holder[f.key]) : String(holder[f.key] || "").trim();
          if (val) copyItems.push(val);
        });
      }
      modalEl.querySelectorAll(".bpa-copy-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const idx = parseInt(btn.dataset.copyIdx, 10);
          if (copyItems[idx]) copyValue(copyItems[idx], btn);
        });
      });
      modalEl.querySelector("#bpaReopenPortalBtn")?.addEventListener("click", openOfficialPortal);
      modalEl.querySelector("#bpaToSaveBtn")?.addEventListener("click", () => {
        state.step = "save";
        render();
      });
      modalEl.querySelector("#bpaBackStep1Btn")?.addEventListener("click", () => {
        state.step = "prepare";
        render();
      });
      modalEl.querySelector("#bpaBackPrepareBtn")?.addEventListener("click", () => {
        state.editingHolder = true;
        state.step = "prepare";
        render();
      });
    } else if (state.step === "save") {
      modalEl.querySelector("#bpaBackStep2Btn")?.addEventListener("click", () => {
        state.step = "web";
        render();
      });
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
          if (errEl) errEl.innerHTML = `<div class="bpa-err">Adjunta el PDF o una foto, o escribe el código del permiso.</div>`;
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
          reportFunnel("saved", { has_document: hasDoc });
          state.saving = false;
          state.savedPermit = data.permit || true;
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
      modalEl.querySelector("#bpaIcsBtn")?.addEventListener("click", () => downloadIcsReminder(plan));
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
        date: String(plan.date || ""),
        valid_to: String(plan.valid_to || plan.date || ""),
        quota_kg: Number(plan.quota_kg) || 5,
        price_hint: String(plan.price_hint || ""),
      },
      step: "prepare",
      editingHolder: false,
      flowId: makeFlowId(),
      savedPermit: null,
      saving: false,
      selectedFile: null,
    };
    modalEl.hidden = false;
    render();
    reportFunnel("opened");
    return true;
  }

  window.BoletariaPermitAssistant = { open, close };
})();
