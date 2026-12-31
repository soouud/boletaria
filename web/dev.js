/* Boletaria internal /dev console — strictly for dev branch */
(() => {
  "use strict";

  const ZONES = [
    { id: "guadarrama_lozoya", name: "Valle del Lozoya (Rascafría)", center: [-3.875, 40.905] },
    { id: "alto_guadarrama", name: "Alto Guadarrama (Navacerrada)", center: [-4.025, 40.785] },
    { id: "sierra_rincon", name: "Sierra del Rincón (Buitrago)", center: [-3.515, 41.055] },
    { id: "sierra_oeste", name: "Sierra Oeste (Robledo)", center: [-4.225, 40.485] },
    { id: "soria_pinar_grande", name: "Pinar Grande – Montes de Soria", center: [-2.88, 41.825] },
    { id: "soria_urbion", name: "Pinares de Urbión (Vinuesa)", center: [-2.82, 41.98] },
    { id: "segovia_montes", name: "Montes de Segovia y Valsaín", center: [-4.08, 40.89] },
    { id: "avila_gredos", name: "Sierra de Gredos – El Tiemblo (Ávila)", center: [-4.68, 40.365] },
    { id: "cantalojas_galve", name: "Cantalojas – Galve de Sorbe (Liceras)", center: [-3.175, 41.205] },
    { id: "burgos_pinares", name: "Pinares de Burgos (Palacios)", center: [-3.065, 42.01] },
  ];

  const SPECIES = [
    { id: "edulis", name: "Boletus edulis" },
    { id: "pinophilus", name: "Boletus pinophilus" },
    { id: "aereus", name: "Boletus aereus" },
    { id: "reticulatus", name: "Boletus reticulatus" },
  ];

  const DM_MODELS = ["WeatherNext 3", "WeatherNext 2", "GenCast"];

  const ZONE_MAP = Object.fromEntries(ZONES.map((z) => [z.id, z]));
  const SP_MAP = Object.fromEntries(SPECIES.map((s) => [s.id, s.name]));

  const state = {
    activeTab: "checkpoints",
    loaded: {},
    overview: null,
    users: null,
    audit: null,
    auditFilter: "all",
    al: null,
    alMetric: "coupled_roc_auc",
    alMap: null,
    alMapReady: false,
    alZonesGeo: null,
    alPopup: null,
    rainfall: null,
    deepmind: null,
  };

  // ----------------------------------------------------------------- helpers
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function esc(v) {
    return String(v ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function todayIso() {
    const d = new Date();
    const off = d.getTimezoneOffset();
    return new Date(d.getTime() - off * 60000).toISOString().slice(0, 10);
  }

  function fmt(v, digits = 1, suffix = "") {
    if (v === null || v === undefined || v === "" || Number.isNaN(Number(v))) return "—";
    return `${Number(v).toFixed(digits)}${suffix}`;
  }

  function fmtInt(v) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    return Math.round(Number(v)).toLocaleString("es-ES");
  }

  function zoneName(zid) {
    return (ZONE_MAP[zid] && ZONE_MAP[zid].name) || zid || "—";
  }

  function speciesName(sp) {
    return SP_MAP[sp] || sp || "—";
  }

  function studioHref({ zone, species, lat, lon, date }) {
    const qs = new URLSearchParams();
    if (zone && ZONE_MAP[zone]) qs.set("zone", zone);
    if (species && SP_MAP[species]) qs.set("species", species);
    if (Number.isFinite(Number(lat)) && Number.isFinite(Number(lon))) {
      qs.set("lat", Number(lat).toFixed(5));
      qs.set("lon", Number(lon).toFixed(5));
    }
    if (date && /^\d{4}-\d{2}-\d{2}$/.test(date)) qs.set("date", date);
    return `/studio?${qs.toString()}`;
  }

  function toast(msg, isErr = false) {
    const host = $("#toast");
    if (!host) return;
    const el = document.createElement("div");
    el.className = `toast${isErr ? " err" : ""}`;
    el.textContent = msg;
    host.appendChild(el);
    setTimeout(() => el.remove(), 4200);
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    const text = await res.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : {};
    } catch (_) {
      data = { error: text || `HTTP ${res.status}` };
    }
    if (!res.ok) {
      throw new Error(data.error || `Error HTTP ${res.status}`);
    }
    return data;
  }

  function populateSelect(el, items, valueKey = "id", labelKey = "name") {
    if (!el) return;
    el.innerHTML = items
      .map((item) => {
        const val = typeof item === "string" ? item : item[valueKey];
        const lbl = typeof item === "string" ? item : item[labelKey];
        return `<option value="${esc(val)}">${esc(lbl)}</option>`;
      })
      .join("");
  }

  function initStaticControls() {
    const today = todayIso();
    populateSelect($("#pfZone"), ZONES);
    populateSelect($("#pfSpecies"), SPECIES);
    populateSelect($("#alSpecies"), SPECIES);
    $$(".zone-select").forEach((el) => populateSelect(el, ZONES));
    $$(".species-select").forEach((el) => populateSelect(el, SPECIES));
    $$(".model-select").forEach((el) => populateSelect(el, DM_MODELS));
    if ($("#pfDate")) $("#pfDate").value = today;
    if ($("#alDate")) $("#alDate").value = today;
    $$(".today-date").forEach((el) => {
      el.value = today;
    });
  }

  // --------------------------------------------------------------- tooltips
  const chartTip = $("#chartTip");
  function showTip(evt, text) {
    if (!chartTip) return;
    chartTip.textContent = text;
    chartTip.style.display = "block";
    const x = Math.min(window.innerWidth - chartTip.offsetWidth - 14, evt.clientX + 14);
    const y = Math.max(12, evt.clientY - chartTip.offsetHeight - 10);
    chartTip.style.left = `${Math.max(10, x)}px`;
    chartTip.style.top = `${y}px`;
  }
  function hideTip() {
    if (chartTip) chartTip.style.display = "none";
  }

  function bindSvgTips(root) {
    if (!root) return;
    $$("[data-tip]", root).forEach((node) => {
      node.addEventListener("mousemove", (e) => showTip(e, node.getAttribute("data-tip")));
      node.addEventListener("mouseenter", (e) => showTip(e, node.getAttribute("data-tip")));
      node.addEventListener("mouseleave", hideTip);
    });
  }

  // ------------------------------------------------------------------- tabs
  function switchTab(tab) {
    state.activeTab = tab;
    $$("#tabs button").forEach((btn) => btn.classList.toggle("active", btn.dataset.tab === tab));
    $$("section.tab-panel").forEach((sec) => sec.classList.toggle("active", sec.id === `panel-${tab}`));
    if (window.location.hash !== `#${tab}`) {
      history.replaceState(null, "", `#${tab}`);
    }
    ensureTabLoaded(tab);
    if (tab === "active-learning" && state.alMap) {
      setTimeout(() => state.alMap && state.alMap.resize(), 80);
    }
  }

  async function ensureTabLoaded(tab, force = false) {
    if (state.loaded[tab] && !force) return;
    if (tab === "checkpoints") await loadOverview();
    else if (tab === "users") await loadUsersPins();
    else if (tab === "audit") await loadPinAudit();
    else if (tab === "active-learning") await loadActiveLearning();
    else if (tab === "rainfall") await loadRainfall();
    else if (tab === "deepmind") await loadDeepMind();
  }

  // ======================================================== 1. CHECKPOINTS
  const METRIC_LABELS = {
    coupled_auc: "AUC acopl.",
    temp_year_auc: "AUC año",
    temp_aut_auc: "AUC otoño",
    fn_rate_pct: "FN %",
    spatial_150m_auc: "AUC esp. 150m",
    gps_n64_coupled_auc: "GPS n64 AUC",
    corruption_roc_auc: "Corr. AUC",
    corruption_brier: "Brier",
    quarantine_rate_corrupted_pct: "Cuarent. corr. %",
    false_quarantine_legitimate_pct: "Falsa cuar. %",
    accessibility_bias_roc_auc: "Sesgo acc. AUC",
    fed_n64_spatial_auc: "Fed n64 esp.",
    fed_n64_coupled_auc: "Fed n64 acopl.",
    fed_n64_fn_rate_pct: "Fed n64 FN %",
    unvisited_sigma_total_wn3: "σ virgen WN3",
    visited_sigma_total_wn3: "σ visit. WN3",
    aleatoric_sigma_reduction_wn3_pct: "Δσ aleat. WN3 %",
    al_n64_coupled_auc: "AL n64 AUC",
    al_n64_fn_rate_pct: "AL n64 FN %",
    verified_only_coupled_auc: "Solo verif. AUC",
    oracle_coupled_auc: "Oráculo AUC",
    num_params_millions: "Paráms (M)",
    num_classes: "Clases",
    weights_size_mb: "Pesos (MB)",
    cold_inference_ms: "Frío (ms)",
    warm_mean_ms: "Caliente (ms)",
    zero_shot_acc_pct: "Zero-shot %",
    l2_logreg_loocv_acc_pct: "L2 LOOCV %",
    mc_dropout_loocv_acc_pct: "MC Drop. %",
    toxic_rejection_pct: "Rech. tóx. %",
  };

  function statusPill(status, stage) {
    if (status === "active" || stage === "production") return `<span class="pill emerald">● activo · prod</span>`;
    if (status === "experimental" || stage === "research") return `<span class="pill amber">◆ experimental</span>`;
    return `<span class="pill slate">archivado · ${esc(stage || status || "—")}</span>`;
  }

  function formatMetricValue(key, val) {
    if (val === null || val === undefined) return "—";
    const n = Number(val);
    if (!Number.isFinite(n)) return String(val);
    if (key.endsWith("_pct")) return `${n.toFixed(1)}%`;
    if (key.includes("auc") || key.includes("sigma") || key.includes("brier")) return n.toFixed(3);
    if (key === "num_classes") return fmtInt(n);
    return n.toFixed(1);
  }

  async function loadOverview() {
    try {
      const data = await api("/api/dev/overview");
      state.overview = data;
      state.loaded.checkpoints = true;
      renderOverview(data);
    } catch (err) {
      $("#cpKpis").innerHTML = `<div class="err-box">${esc(err.message)}</div>`;
      toast(`Error cargando overview: ${err.message}`, true);
    }
  }

  function renderOverview(data) {
    const ms = data.metrics_summary || {};
    if ($("#hdrEngine")) {
      $("#hdrEngine").textContent = `${ms.active_engine || "Boletáculo® v0.4"} · inv. ${ms.research_engine || "v0.5"}`;
    }

    const kpis = [
      { label: "Motor en producción", val: ms.active_engine || "v0.4", foot: `Inv.: ${ms.research_engine || "v0.5"}`, cls: "emerald" },
      { label: "AUC acoplado prod.", val: fmt(ms.production_coupled_auc, 3), foot: `Año ${fmt(ms.production_temp_year_auc, 3)} · FN ${fmt(ms.production_fn_rate_pct, 1, "%")}`, cls: "emerald" },
      { label: "v0.5 AL Híbrido (n=64)", val: fmt(ms.v05_al_coupled_auc, 3), foot: `Oráculo GPS: ${fmt(ms.v05_oracle_coupled_auc, 3)}`, cls: "amber" },
      { label: "CV rechazo tóxicas", val: fmt(ms.cv_toxic_rejection_pct, 1, "%"), foot: `Zero-shot 2829 cl.: ${fmt(ms.cv_zero_shot_acc_pct, 1, "%")}`, cls: "sky" },
      { label: "Citas GBIF reales", val: fmtInt(ms.gbif_in_4_zones), foot: `Madrid dedup: ${fmtInt(ms.gbif_all_madrid)}`, cls: "" },
      { label: "Checkpoints", val: fmtInt(ms.n_checkpoints), foot: `${fmtInt(ms.n_validation_files)} JSON validación`, cls: "" },
      { label: "Datos en disco", val: `${fmt(ms.total_datasets_size_mb, 1)} <small>MB</small>`, foot: `${(data.datasets || []).length} bloques inventariados`, cls: "sky" },
    ];
    $("#cpKpis").innerHTML = kpis
      .map(
        (k) => `<div class="kpi ${k.cls}"><div class="k-label">${esc(k.label)}</div><div class="k-val">${k.val}</div><div class="k-foot">${esc(k.foot)}</div></div>`
      )
      .join("");

    const cps = data.checkpoints || [];
    $("#cpTable").innerHTML = cps.length
      ? cps
          .map((cp) => {
            const mChips = Object.entries(cp.metrics || {})
              .map(([k, v]) => `<span class="chip"><b>${esc(METRIC_LABELS[k] || k)}:</b> ${esc(formatMetricValue(k, v))}</span>`)
              .join("");
            const artBadge = cp.artifact_present
              ? `<span class="pill emerald">OK</span>`
              : `<span class="pill red">falta</span>`;
            return `<tr>
              <td><b>${esc(cp.name)}</b><div class="tiny">${esc(cp.notes || "")}</div></td>
              <td><span class="mono tiny">${esc(cp.family)}</span></td>
              <td>${statusPill(cp.status, cp.stage)}</td>
              <td><div class="chips">${mChips || '<span class="tiny">Sin métricas</span>'}</div></td>
              <td>${artBadge}<div class="tiny mono" style="margin-top:3px;">${esc(cp.artifact || "")}</div></td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="5" class="empty">Sin checkpoints.</td></tr>`;

    const dss = data.datasets || [];
    $("#dsTotal").textContent = `${fmt(ms.total_datasets_size_mb, 1)} MB · ${dss.reduce((a, d) => a + (d.files || 0), 0)} ficheros`;
    $("#dsTable").innerHTML = dss.length
      ? dss
          .map(
            (ds) => `<tr>
              <td><b>${esc(ds.name)}</b></td>
              <td><span class="pill slate">${esc(ds.category)}</span></td>
              <td class="mono tiny">${esc(ds.path)}</td>
              <td class="num">${fmtInt(ds.files)}</td>
              <td class="num">${fmt(ds.size_mb, 2)}</td>
              <td>${esc(ds.coverage)}</td>
              <td class="muted">${esc(ds.records_hint)}</td>
            </tr>`
          )
          .join("")
      : `<tr><td colspan="7" class="empty">Sin datasets.</td></tr>`;
  }

  // ======================================================== 2. USERS & PINS
  async function loadUsersPins() {
    try {
      const data = await api("/api/dev/users-pins");
      state.users = data;
      state.loaded.users = true;
      renderUsersPins(data);
    } catch (err) {
      $("#usKpis").innerHTML = `<div class="err-box">${esc(err.message)}</div>`;
      toast(`Error cargando usuarios y chinchetas: ${err.message}`, true);
    }
  }

  function renderUsersPins(data) {
    const k = data.kpis || {};
    const kpis = [
      { label: "Usuarios locales", val: fmtInt(k.registered_users), foot: k.signed_in ? "Sesión iniciada" : "Sin sesión activa", cls: k.signed_in ? "emerald" : "" },
      { label: "Chinchetas usuario", val: fmtInt(k.user_pins_total), foot: `+${fmtInt(k.user_pins_found)} hallazgos · −${fmtInt(k.user_pins_empty)} vacías`, cls: "sky" },
      { label: "Chinchetas internas", val: fmtInt(k.internal_pins_total), foot: "Equipo / validadores", cls: "amber" },
      { label: "Permisos coto", val: fmtInt(k.permits_count), foot: "Guardados en cuenta", cls: "" },
      { label: "Informes PDF", val: fmtInt(k.reports_count), foot: "Auditorías archivadas", cls: "" },
      { label: "Diario cosecha", val: `${fmt(k.harvests_total_kg, 2)} <small>kg</small>`, foot: `${fmtInt(k.harvests_count)} entradas`, cls: "emerald" },
      { label: "Lista Recolector+", val: k.waitlist_opted_in ? "Inscrito" : "No", foot: "Waitlist beta", cls: k.waitlist_opted_in ? "emerald" : "" },
    ];
    $("#usKpis").innerHTML = kpis
      .map((x) => `<div class="kpi ${x.cls}"><div class="k-label">${esc(x.label)}</div><div class="k-val">${x.val}</div><div class="k-foot">${esc(x.foot)}</div></div>`)
      .join("");

    const u = data.user || {};
    const pm = u.private_model || {};
    $("#usUser").innerHTML = `
      <div class="stat-list">
        <div class="stat"><div class="s-l">Nombre</div><div class="s-v" style="font-size:15px;font-family:var(--sans)">${esc(u.name || "Invitado")}</div><div class="s-f">${esc(u.email || "sin email")}</div></div>
        <div class="stat"><div class="s-l">Plan</div><div class="s-v" style="font-size:15px">${esc(u.plan || "—")}</div><div class="s-f">${u.signed_in ? "Conectado" : "Desconectado"}</div></div>
        <div class="stat"><div class="s-l">Zona favorita</div><div class="s-v" style="font-size:13.5px;font-family:var(--sans)">${esc(zoneName(u.favorite_zone))}</div><div class="s-f">${esc(speciesName(u.favorite_species))}</div></div>
        <div class="stat"><div class="s-l">Modelo privado</div><div class="s-v" style="font-size:15px">${esc(pm.status || (pm.enabled ? "activo" : "inactivo"))}</div><div class="s-f">${pm.n_pins != null ? `${pm.n_pins} pines` : "Capa DP-FedAvg"}</div></div>
      </div>
      <div style="margin-top:12px;" class="chips">
        <span class="chip"><b>Permisos:</b> ${(u.permits || []).length}</span>
        <span class="chip"><b>PDFs:</b> ${(u.reports || []).length}</span>
        <span class="chip"><b>Cosechas:</b> ${(u.harvests || []).length}</span>
        <span class="chip"><b>Waitlist:</b> ${u.recolector_waitlist ? "sí" : "no"}</span>
      </div>`;

    const ips = data.internal_pins || [];
    $("#ipCount").textContent = `${ips.length}`;
    $("#ipTable").innerHTML = ips.length
      ? ips
          .map((p) => {
            const href = studioHref({ zone: p.zone, species: p.species, lat: p.lat, lon: p.lon, date: p.date });
            const resPill = p.found
              ? `<span class="pill emerald">+ presencia</span>`
              : `<span class="pill amber">− ausencia</span>`;
            return `<tr>
              <td class="mono tiny">${esc(p.id)}</td>
              <td><b>${esc(zoneName(p.zone))}</b><div class="tiny"><i>${esc(speciesName(p.species))}</i></div></td>
              <td>${resPill}</td>
              <td class="mono tiny">${fmt(p.lat, 5)}, ${fmt(p.lon, 5)}</td>
              <td class="mono tiny">${esc(p.date || "—")}</td>
              <td>${esc(p.verified_by || "—")}<div class="tiny"><span class="pill terra">${esc(p.confidence_tag || "—")}</span></div></td>
              <td class="num">${p.soil_moisture_obs != null ? fmt(p.soil_moisture_obs, 1) : "—"}</td>
              <td class="num">${p.soil_temp_obs != null ? fmt(p.soil_temp_obs, 1, "°") : "—"}</td>
              <td class="num">${p.soil_ph_obs != null ? fmt(p.soil_ph_obs, 2) : "—"}</td>
              <td class="tiny" style="max-width:220px;">${esc(p.notes || "—")}</td>
              <td><div class="btn-row">
                <a class="btn sm" href="${esc(href)}" target="_blank" rel="noopener">Abrir en Studio ↗</a>
                <button class="btn sm bad" data-del-ipin="${esc(p.id)}">Borrar</button>
              </div></td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="11" class="empty">Todavía no hay chinchetas internas. Añade una arriba o promueve un objetivo desde Active Learning.</td></tr>`;

    const ups = data.user_pins || [];
    $("#upCount").textContent = `${ups.length}`;
    $("#upTable").innerHTML = ups.length
      ? ups
          .map((f) => {
            const href = studioHref({ species: f.species, lat: f.lat, lon: f.lon, date: f.date });
            const resPill = f.found
              ? `<span class="pill emerald">+ hallazgo</span>`
              : `<span class="pill slate">− vacío</span>`;
            return `<tr>
              <td class="mono">#${esc(f.id)}</td>
              <td><i>${esc(speciesName(f.species))}</i></td>
              <td>${resPill}</td>
              <td class="num">${f.kg != null ? fmt(f.kg, 2) : "—"}</td>
              <td class="mono tiny">${fmt(f.lat, 5)}, ${fmt(f.lon, 5)}</td>
              <td class="mono tiny">${esc(f.date || "—")}</td>
              <td class="tiny">${esc(f.notes || "—")}</td>
              <td><a class="btn sm" href="${esc(href)}" target="_blank" rel="noopener">Abrir en Studio ↗</a></td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="8" class="empty">Sin chinchetas de usuario registradas.</td></tr>`;
  }

  function bindUsersForm() {
    $("#pfCenter").addEventListener("click", () => {
      const z = ZONE_MAP[$("#pfZone").value];
      if (!z) return;
      const form = $("#pinForm");
      form.elements.lon.value = z.center[0].toFixed(5);
      form.elements.lat.value = z.center[1].toFixed(5);
    });

    $("#pinForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const optNum = (k) => {
        const v = String(fd.get(k) || "").trim();
        return v === "" ? null : Number(v);
      };
      const payload = {
        zone: fd.get("zone"),
        species: fd.get("species"),
        lat: Number(fd.get("lat")),
        lon: Number(fd.get("lon")),
        date: fd.get("date") || todayIso(),
        found: fd.get("found") === "true",
        verified_by: fd.get("verified_by"),
        confidence_tag: fd.get("confidence_tag"),
        soil_moisture_obs: optNum("soil_moisture_obs"),
        soil_temp_obs: optNum("soil_temp_obs"),
        soil_ph_obs: optNum("soil_ph_obs"),
        notes: fd.get("notes") || "",
      };
      const btn = e.target.querySelector('button[type="submit"]');
      btn.disabled = true;
      try {
        const res = await api("/api/dev/internal-pins", { method: "POST", body: JSON.stringify(payload) });
        toast(`Chincheta interna ${res.pin.id} guardada`);
        e.target.reset();
        $("#pfDate").value = todayIso();
        e.target.elements.verified_by.value = "Equipo Boletaria";
        await loadUsersPins();
      } catch (err) {
        toast(err.message, true);
      } finally {
        btn.disabled = false;
      }
    });

    $("#ipTable").addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-del-ipin]");
      if (!btn) return;
      const id = btn.dataset.delIpin;
      if (!window.confirm(`¿Eliminar la chincheta interna ${id}?`)) return;
      btn.disabled = true;
      try {
        await api(`/api/dev/internal-pins/${encodeURIComponent(id)}`, { method: "DELETE" });
        toast(`Chincheta ${id} eliminada`);
        await loadUsersPins();
      } catch (err) {
        toast(err.message, true);
        btn.disabled = false;
      }
    });
  }

  // ======================================================== 3. PIN AUDIT
  async function loadPinAudit() {
    try {
      const data = await api("/api/dev/pin-audit");
      state.audit = data;
      state.loaded.audit = true;
      renderPinAudit();
    } catch (err) {
      $("#auKpis").innerHTML = `<div class="err-box">${esc(err.message)}</div>`;
      toast(`Error cargando auditoría: ${err.message}`, true);
    }
  }

  function bandPill(band) {
    if (band === "confiable") return `<span class="pill emerald">confiable</span>`;
    if (band === "revision") return `<span class="pill amber">revisión</span>`;
    return `<span class="pill red">cuarentena</span>`;
  }

  function decisionPill(dec) {
    if (dec === "approved") return `<span class="pill emerald">Aprobada</span>`;
    if (dec === "quarantined") return `<span class="pill amber">Cuarentena</span>`;
    if (dec === "rejected") return `<span class="pill red">Rechazada</span>`;
    return `<span class="pill slate">Pendiente</span>`;
  }

  function renderPinAudit() {
    const data = state.audit;
    if (!data) return;
    const s = data.summary || {};
    const items = data.items || [];
    const pendingCount = items.filter((i) => i.decision === "pending").length;

    $("#auCntAll").textContent = ` (${items.length})`;
    $("#auCntOoc").textContent = ` (${s.out_of_confidence ?? items.filter((i) => i.out_of_confidence).length})`;
    $("#auCntPend").textContent = ` (${pendingCount})`;

    const kpis = [
      { label: "Total auditadas", val: fmtInt(s.total), foot: `${fmtInt(pendingCount)} pendientes`, cls: "" },
      { label: "Confiables (<15%)", val: fmtInt(s.reliable), foot: "Banda verde", cls: "emerald" },
      { label: "En revisión (15–45%)", val: fmtInt(s.review), foot: "Banda ámbar", cls: "amber" },
      { label: "Fuera de confianza", val: fmtInt(s.out_of_confidence), foot: "P≥50% o H<15% o fuera", cls: "red" },
      { label: "Aprobadas", val: fmtInt(s.approved), foot: "Decisión equipo", cls: "emerald" },
      { label: "En cuarentena", val: fmtInt(s.quarantined), foot: "Excluidas del ajuste", cls: "amber" },
    ];
    $("#auKpis").innerHTML = kpis
      .map((x) => `<div class="kpi ${x.cls}"><div class="k-label">${esc(x.label)}</div><div class="k-val">${x.val}</div><div class="k-foot">${esc(x.foot)}</div></div>`)
      .join("");

    let filtered = items;
    if (state.auditFilter === "ooc") filtered = items.filter((x) => x.out_of_confidence);
    else if (state.auditFilter === "pending") filtered = items.filter((x) => x.decision === "pending");

    $("#auTable").innerHTML = filtered.length
      ? filtered
          .map((it) => {
            const pColor = it.corruption_prob_pct < 15 ? "var(--emerald)" : it.corruption_prob_pct <= 45 ? "var(--amber)" : "var(--red)";
            const reasonsHtml = (it.reasons || []).map((r) => `<div class="tiny">• ${esc(r)}</div>`).join("");
            const href = studioHref({ zone: it.zone_id, species: it.species, lat: it.lat, lon: it.lon, date: it.date });
            return `<tr>
              <td class="mono">#${esc(it.finding_id)}${it.out_of_confidence ? ' <span class="pill red" style="margin-left:3px;">!</span>' : ""}</td>
              <td><i>${esc(speciesName(it.species))}</i> ${it.found ? '<span class="pill emerald">+</span>' : '<span class="pill slate">−</span>'}<div class="mono tiny">${esc(it.date)}</div></td>
              <td>${esc(zoneName(it.zone_id))}<div class="mono tiny">${fmt(it.lat, 5)}, ${fmt(it.lon, 5)}</div></td>
              <td class="num"><b style="color:${pColor}">${fmt(it.corruption_prob_pct, 1, "%")}</b><div class="bar"><span style="width:${Math.min(100, it.corruption_prob_pct)}%;background:${pColor}"></span></div></td>
              <td>${bandPill(it.band)}</td>
              <td class="num">${fmt(it.static_habitat_pct, 1, "%")}</td>
              <td class="num"><b>${fmt(it.final_suitability_pct, 1, "%")}</b><div class="tiny">din. ${fmt(it.dynamic_fruiting_pct, 1, "%")}</div></td>
              <td class="tiny">${esc(it.limiting_factor || "—")}${it.legal_label ? `<div class="muted">${esc(it.legal_label)}</div>` : ""}</td>
              <td class="tiny"><span class="mono">${fmt(it.walk_min, 0)} min</span><div>${esc(it.nearest_parking || "—")}</div></td>
              <td style="min-width:190px;">${reasonsHtml || "—"}</td>
              <td>${decisionPill(it.decision)}${it.reviewer ? `<div class="tiny">${esc(it.reviewer)}</div>` : ""}</td>
              <td><div class="btn-row">
                <button class="btn sm ok${it.decision === "approved" ? " on" : ""}" data-dec="approved" data-fid="${it.finding_id}">Aprobar</button>
                <button class="btn sm warn${it.decision === "quarantined" ? " on" : ""}" data-dec="quarantined" data-fid="${it.finding_id}">Cuarentena</button>
                <button class="btn sm bad${it.decision === "rejected" ? " on" : ""}" data-dec="rejected" data-fid="${it.finding_id}">Rechazar</button>
                <a class="btn sm" href="${esc(href)}" target="_blank" rel="noopener" title="Abrir en Studio">↗</a>
              </div></td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="12" class="empty">Ninguna chincheta coincide con este filtro.</td></tr>`;
  }

  function bindAuditActions() {
    $("#auFilter").addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-f]");
      if (!btn) return;
      state.auditFilter = btn.dataset.f;
      $$("#auFilter button").forEach((b) => b.classList.toggle("active", b === btn));
      renderPinAudit();
    });

    $("#auTable").addEventListener("click", async (e) => {
      const btn = e.target.closest("button[data-dec]");
      if (!btn) return;
      const fid = Number(btn.dataset.fid);
      const decision = btn.dataset.dec;
      const reviewer = ($("#auReviewer").value || "dev-team").trim();
      btn.disabled = true;
      try {
        const res = await api(`/api/dev/pin-audit/${fid}/decision`, {
          method: "POST",
          body: JSON.stringify({ decision, reviewer }),
        });
        if (state.audit) {
          state.audit.summary = res.summary || state.audit.summary;
          const item = (state.audit.items || []).find((x) => x.finding_id === fid);
          if (item && res.decision) {
            item.decision = res.decision.decision;
            item.reviewer = res.decision.reviewer;
            item.reviewed_at = res.decision.reviewed_at;
          }
        }
        renderPinAudit();
        toast(`Pin #${fid} → ${decision}`);
      } catch (err) {
        toast(err.message, true);
      } finally {
        btn.disabled = false;
      }
    });
  }

  // ==================================================== 4. ACTIVE LEARNING
  function applyAlBasemap(key) {
    if (!state.alMap || !state.alMapReady) return;
    const vis = {
      "base-pnoa": key === "pnoa" ? "visible" : "none",
      "base-opentopo": key === "opentopo" ? "visible" : "none",
      "base-ign": key === "ign_base" ? "visible" : "none",
    };
    Object.entries(vis).forEach(([id, v]) => {
      if (state.alMap.getLayer(id)) state.alMap.setLayoutProperty(id, "visibility", v);
    });
  }

  function initAlMap() {
    if (state.alMap || typeof maplibregl === "undefined") return;
    const initBm = ($("#alBasemap") && $("#alBasemap").value) || "pnoa";
    const map = new maplibregl.Map({
      container: "alMap",
      center: [-3.88, 40.82],
      zoom: 9.0,
      style: {
        version: 8,
        sources: {
          "pnoa-ortho": {
            type: "raster",
            tiles: [
              "https://www.ign.es/wmts/pnoa-ma?request=GetTile&service=WMTS&VERSION=1.0.0&Layer=OI.OrthoimageCoverage&Style=default&Format=image/jpeg&TileMatrixSet=GoogleMapsCompatible&TileMatrix={z}&Row={y}&Col={x}",
            ],
            tileSize: 256,
            attribution: "Ortofoto PNOA © IGN España",
          },
          opentopo: {
            type: "raster",
            tiles: ["https://tile.opentopomap.org/{z}/{x}/{y}.png"],
            tileSize: 256,
            attribution: "© OpenTopoMap (CC-BY-SA)",
          },
          "ign-base": {
            type: "raster",
            tiles: [
              "https://www.ign.es/wmts/ign-base?request=GetTile&service=WMTS&VERSION=1.0.0&Layer=IGNBaseTodo&Style=default&Format=image/png&TileMatrixSet=GoogleMapsCompatible&TileMatrix={z}&Row={y}&Col={x}",
            ],
            tileSize: 256,
            attribution: "Cartografía © IGN España",
          },
          zones: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
          targets: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
        },
        layers: [
          { id: "base-pnoa", type: "raster", source: "pnoa-ortho", layout: { visibility: initBm === "pnoa" ? "visible" : "none" } },
          { id: "base-opentopo", type: "raster", source: "opentopo", layout: { visibility: initBm === "opentopo" ? "visible" : "none" } },
          { id: "base-ign", type: "raster", source: "ign-base", layout: { visibility: initBm === "ign_base" ? "visible" : "none" } },
          {
            id: "zones-fill",
            type: "fill",
            source: "zones",
            paint: {
              "fill-color": ["case", ["==", ["get", "status"], "active"], "#10b981", "#64748b"],
              "fill-opacity": 0.09,
            },
          },
          {
            id: "zones-line",
            type: "line",
            source: "zones",
            paint: {
              "line-color": ["case", ["==", ["get", "status"], "active"], "#10b981", "#94a3b8"],
              "line-width": ["case", ["==", ["get", "status"], "active"], 2.2, 1.4],
              "line-dasharray": [3, 2],
            },
          },
          {
            id: "targets-halo",
            type: "circle",
            source: "targets",
            paint: {
              "circle-radius": ["interpolate", ["linear"], ["get", "acquisition_score"], 0, 10, 100, 20],
              "circle-color": [
                "interpolate",
                ["linear"],
                ["get", "acquisition_score"],
                0, "#38bdf8",
                35, "#10b981",
                60, "#fbbf24",
                80, "#C96442",
                100, "#ef4444",
              ],
              "circle-opacity": 0.25,
            },
          },
          {
            id: "targets-circle",
            type: "circle",
            source: "targets",
            paint: {
              "circle-radius": ["interpolate", ["linear"], ["get", "acquisition_score"], 0, 6, 100, 11],
              "circle-color": [
                "interpolate",
                ["linear"],
                ["get", "acquisition_score"],
                0, "#38bdf8",
                35, "#10b981",
                60, "#fbbf24",
                80, "#C96442",
                100, "#ef4444",
              ],
              "circle-stroke-width": 1.8,
              "circle-stroke-color": "#FAF9F5",
            },
          },
        ],
      },
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    map.addControl(new maplibregl.ScaleControl({ maxWidth: 110, unit: "metric" }), "bottom-left");

    map.on("load", () => {
      state.alMapReady = true;
      updateAlMapSources();
    });

    map.on("mouseenter", "targets-circle", () => {
      map.getCanvas().style.cursor = "pointer";
    });
    map.on("mouseleave", "targets-circle", () => {
      map.getCanvas().style.cursor = "";
    });
    map.on("click", "targets-circle", (e) => {
      const feat = e.features && e.features[0];
      if (!feat) return;
      showTargetPopup(feat.properties);
    });

    state.alMap = map;
  }

  function showTargetPopup(t) {
    if (!state.alMap) return;
    if (state.alPopup) state.alPopup.remove();
    const sp = (state.al && state.al.species) || $("#alSpecies").value;
    const dt = (state.al && state.al.date) || $("#alDate").value;
    const href = studioHref({ zone: t.zone_id, species: sp, lat: t.lat, lon: t.lon, date: dt });
    const html = `
      <div style="min-width:210px;">
        <div style="font-family:var(--serif);font-size:16px;color:#FAF9F5;"><b>#${esc(t.rank)}</b> · ${esc(t.zone_name)}</div>
        <div class="mono tiny" style="margin:4px 0 8px;">${fmt(t.lat, 5)}, ${fmt(t.lon, 5)} · ${fmtInt(t.elev_m)} m</div>
        <div class="chips" style="margin-bottom:8px;">
          <span class="chip"><b>Score:</b> ${fmt(t.acquisition_score, 1)}</span>
          <span class="chip"><b>Suit.:</b> ${fmt(t.suitability_pct, 1, "%")}</span>
          <span class="chip"><b>H:</b> ${fmt(t.static_habitat_pct, 1, "%")}</span>
          <span class="chip"><b>Pines:</b> ${fmtInt(t.nearby_pins)}</span>
        </div>
        <div class="tiny" style="margin-bottom:8px;">${fmt(t.walk_min, 0)} min desde ${esc(t.nearest_parking)}</div>
        <a class="btn sm primary" href="${esc(href)}" target="_blank" rel="noopener">Abrir en Studio ↗</a>
      </div>`;
    state.alPopup = new maplibregl.Popup({ offset: 14 })
      .setLngLat([Number(t.lon), Number(t.lat)])
      .setHTML(html)
      .addTo(state.alMap);
  }

  function updateAlMapSources() {
    if (!state.alMap || !state.alMapReady) return;
    if (state.alZonesGeo && state.alMap.getSource("zones")) {
      state.alMap.getSource("zones").setData(state.alZonesGeo);
    }
    if (state.al && state.al.geojson && state.alMap.getSource("targets")) {
      state.alMap.getSource("targets").setData(state.al.geojson);
      const feats = state.al.geojson.features || [];
      if (feats.length) {
        const bounds = new maplibregl.LngLatBounds();
        feats.forEach((f) => bounds.extend(f.geometry.coordinates));
        if (state.alZonesGeo && state.alZonesGeo.features) {
          state.alZonesGeo.features.forEach((zf) => {
            const ring = zf.geometry && zf.geometry.coordinates && zf.geometry.coordinates[0];
            if (Array.isArray(ring)) ring.forEach((pt) => bounds.extend(pt));
          });
        }
        state.alMap.fitBounds(bounds, { padding: 36, maxZoom: 11.5, duration: 500 });
      }
    }
  }

  async function loadActiveLearning() {
    initAlMap();
    const sp = $("#alSpecies").value || "edulis";
    const dt = $("#alDate").value || todayIso();
    const btn = $("#alRun");
    if (btn) btn.disabled = true;
    try {
      const reqs = [api(`/api/dev/active-learning?species=${encodeURIComponent(sp)}&date=${encodeURIComponent(dt)}`)];
      if (!state.alZonesGeo) reqs.push(api("/api/zones").catch(() => null));
      const [alData, zonesGeo] = await Promise.all(reqs);
      if (zonesGeo) state.alZonesGeo = zonesGeo;
      state.al = alData;
      state.loaded["active-learning"] = true;
      renderActiveLearning(alData);
      updateAlMapSources();
    } catch (err) {
      $("#alZones").innerHTML = `<div class="err-box">${esc(err.message)}</div>`;
      toast(`Error cargando Active Learning: ${err.message}`, true);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function scoreColor(sc) {
    if (sc >= 80) return "var(--red)";
    if (sc >= 65) return "var(--terra)";
    if (sc >= 50) return "var(--amber)";
    if (sc >= 35) return "var(--emerald)";
    return "var(--sky)";
  }

  function renderActiveLearning(data) {
    const targets = data.targets || [];
    $("#alMeta").textContent = `${speciesName(data.species)} · ${data.date} · ${targets.length} objetivos`;

    const zs = data.zone_summary || [];
    $("#alZones").innerHTML = zs.length
      ? zs
          .map(
            (z) => `<div class="stat" style="margin-bottom:8px;">
              <div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px;">
                <b>${esc(z.zone_name)}</b>
                <span class="mono" style="color:${scoreColor(z.top_acquisition_score)}">máx ${fmt(z.top_acquisition_score, 1)}</span>
              </div>
              <div class="tiny" style="margin-top:3px;">${fmtInt(z.candidate_blocks)} bloques 500m · ${fmtInt(z.blocks_with_nearby_pins)} con pines cercanos · media <span class="mono">${fmt(z.mean_acquisition_score, 1)}</span></div>
            </div>`
          )
          .join("")
      : `<div class="empty">Sin resumen de zonas.</div>`;

    // Variance decomposition (Study A1)
    const sa = data.study_a || {};
    const vd = sa.variance_decomposition || {};
    const vdRows = [
      ["unvisited_pixel_ecmwf_era5", "Virgen · ECMWF/ERA5"],
      ["unvisited_pixel_weathernext3", "Virgen · WeatherNext 3"],
      ["visited_pixel_Neff_ge_1_weathernext3", "Visitado (N_eff≥1) · WN3"],
    ].filter(([k]) => vd[k]);
    $("#alVar").innerHTML = vdRows.length
      ? vdRows
          .map(([k, lbl]) => {
            const r = vd[k];
            const spP = Number(r.share_spatial_bayes_pct || 0);
            const clP = Number(r.share_aleatoric_climate_pct || 0);
            const epP = Number(r.share_epist_param_pct || 0);
            return `<div style="margin-bottom:10px;">
              <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:4px;">
                <span>${esc(lbl)}</span>
                <span class="mono">σ = ${fmt(r.sigma_total_S, 4)}</span>
              </div>
              <div class="stack" title="Espacial ${spP}% · Clima ${clP}% · Epistémica ${epP}%">
                <span style="width:${spP}%;background:#10b981"></span>
                <span style="width:${clP}%;background:#38bdf8"></span>
                <span style="width:${epP}%;background:#C96442"></span>
              </div>
              <div class="tiny" style="margin-top:3px;">Espacial ${fmt(spP, 1, "%")} · Clima ${fmt(clP, 1, "%")} · Epist. ${fmt(epP, 1, "%")}</div>
            </div>`;
          })
          .join("") +
        `<div class="chips" style="margin-top:6px;">
          <span class="chip"><b>Reducción σ espacial:</b> −${fmt(sa.sigma_reduction_spatial_pct, 1, "%")}</span>
          <span class="chip"><b>Reducción σ aleat. WN3:</b> −${fmt(sa.aleatoric_reduction_wn3_pct, 1, "%")}</span>
        </div>`
      : `<div class="tiny">Sin datos de descomposición.</div>`;

    $("#alTable").innerHTML = targets.length
      ? targets
          .map((t, idx) => {
            const col = scoreColor(t.acquisition_score);
            const href = studioHref({ zone: t.zone_id, species: data.species, lat: t.lat, lon: t.lon, date: data.date });
            return `<tr data-al-idx="${idx}" style="cursor:pointer;">
              <td class="mono"><b>#${esc(t.rank)}</b></td>
              <td><b>${esc(t.zone_name)}</b><div class="mono tiny">${fmt(t.lat, 5)}, ${fmt(t.lon, 5)}</div></td>
              <td class="num"><b style="color:${col}">${fmt(t.acquisition_score, 1)}</b><div class="bar"><span style="width:${Math.min(100, t.acquisition_score)}%;background:${col}"></span></div></td>
              <td class="num">${fmt(t.suitability_pct, 1, "%")}</td>
              <td class="num">${fmt(t.static_habitat_pct, 1, "%")}</td>
              <td class="num">${fmt(t.boundary_uncertainty, 2)}</td>
              <td class="num">${fmtInt(t.nearby_pins)}</td>
              <td class="num">${fmtInt(t.elev_m)} m</td>
              <td class="tiny"><span class="mono">${fmt(t.walk_min, 0)} min</span><div>${esc(t.nearest_parking)}</div></td>
              <td><div class="btn-row">
                <button class="btn sm primary" data-promote="${idx}">+ Promover a chincheta interna</button>
                <a class="btn sm" href="${esc(href)}" target="_blank" rel="noopener">Abrir en Studio ↗</a>
              </div></td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="10" class="empty">Sin objetivos candidatos para esta especie.</td></tr>`;

    renderLearningCurve(sa);
  }

  function renderLearningCurve(studyA) {
    const curves = (studyA && studyA.learning_curves) || {};
    const proto = (studyA && studyA.protocol) || {};
    if ($("#alProtocol")) {
      $("#alProtocol").textContent = proto.n_total_real_sightings
        ? `N=${proto.n_total_real_sightings} citas reales · test=${proto.n_held_out_test} / pool=${proto.n_training_pool} · ${proto.n_seeds} semillas · comité M=${proto.committee_size_M}`
        : "Curvas de aprendizaje Estudio A2 (v0.5)";
    }

    const seriesMeta = [
      { key: "hybrid_uncertainty_diversity", label: "Híbrido (Incert. × Diversidad)", color: "#10b981", width: 2.8, dash: "" },
      { key: "uncertainty_qbc", label: "Uncertainty / QBC puro", color: "#fbbf24", width: 2.0, dash: "5 4" },
      { key: "random", label: "Muestreo aleatorio", color: "#94a3b8", width: 2.0, dash: "3 3" },
    ];
    const metric = state.alMetric;
    const isPct = metric === "fn_rate_pct";
    const allPts = [];
    seriesMeta.forEach((s) => {
      (curves[s.key] || []).forEach((pt) => {
        if (pt[metric] != null) allPts.push(pt);
      });
    });

    if (!allPts.length) {
      $("#alCurve").innerHTML = `<div class="empty">No hay curvas de aprendizaje disponibles en study_a.</div>`;
      return;
    }

    const xs = Array.from(new Set(allPts.map((p) => p.n_labels))).sort((a, b) => a - b);
    const ys = allPts.map((p) => Number(p[metric]));
    const minY0 = Math.min(...ys);
    const maxY0 = Math.max(...ys);
    const padY = Math.max((maxY0 - minY0) * 0.18, isPct ? 0.8 : 0.004);
    const minY = minY0 - padY;
    const maxY = maxY0 + padY;

    const W = 820;
    const H = 260;
    const m = { t: 18, r: 24, b: 36, l: 58 };
    const pw = W - m.l - m.r;
    const ph = H - m.t - m.b;
    const xScale = (n) => m.l + ((n - xs[0]) / Math.max(1, xs[xs.length - 1] - xs[0])) * pw;
    const yScale = (v) => m.t + (1 - (v - minY) / Math.max(1e-6, maxY - minY)) * ph;

    let svg = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">`;
    // Y grid
    for (let i = 0; i <= 4; i++) {
      const val = minY + ((maxY - minY) * i) / 4;
      const y = yScale(val);
      svg += `<line class="grid-line" x1="${m.l}" y1="${y.toFixed(1)}" x2="${W - m.r}" y2="${y.toFixed(1)}" />`;
      svg += `<text x="${m.l - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end">${isPct ? `${val.toFixed(1)}%` : val.toFixed(3)}</text>`;
    }
    // X ticks
    xs.forEach((n) => {
      const x = xScale(n);
      svg += `<line class="grid-line" x1="${x.toFixed(1)}" y1="${m.t}" x2="${x.toFixed(1)}" y2="${H - m.b}" />`;
      svg += `<text x="${x.toFixed(1)}" y="${H - m.b + 16}" text-anchor="middle">n=${n}</text>`;
    });
    svg += `<text x="${W / 2}" y="${H - 4}" text-anchor="middle">Etiquetas de entrenamiento (n_labels)</text>`;

    // Lines & points
    seriesMeta.forEach((s) => {
      const pts = (curves[s.key] || []).filter((p) => p[metric] != null);
      if (!pts.length) return;
      const d = pts.map((p, i) => `${i === 0 ? "M" : "L"}${xScale(p.n_labels).toFixed(1)},${yScale(p[metric]).toFixed(1)}`).join(" ");
      svg += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.width}"${s.dash ? ` stroke-dasharray="${s.dash}"` : ""} />`;
      pts.forEach((p) => {
        const cx = xScale(p.n_labels).toFixed(1);
        const cy = yScale(p[metric]).toFixed(1);
        const stdKey = `${metric}_std`;
        const stdTxt = p[stdKey] != null ? ` ± ${isPct ? Number(p[stdKey]).toFixed(1) + "%" : Number(p[stdKey]).toFixed(4)}` : "";
        const tip = `${s.label}\nn=${p.n_labels}: ${isPct ? Number(p[metric]).toFixed(1) + "%" : Number(p[metric]).toFixed(4)}${stdTxt}`;
        svg += `<circle cx="${cx}" cy="${cy}" r="4.2" fill="${s.color}" stroke="#0b1220" stroke-width="1.5" data-tip="${esc(tip)}" style="cursor:crosshair;" />`;
      });
    });

    svg += `</svg>`;
    $("#alCurve").innerHTML = svg;
    bindSvgTips($("#alCurve"));
    $("#alCurveLegend").innerHTML = seriesMeta
      .map((s) => `<span><i style="background:${s.color}"></i>${esc(s.label)}</span>`)
      .join("");
  }

  function bindActiveLearningActions() {
    $("#alRun").addEventListener("click", () => loadActiveLearning());
    $("#alSpecies").addEventListener("change", () => loadActiveLearning());
    $("#alBasemap")?.addEventListener("change", (e) => applyAlBasemap(e.target.value));
    $("#alMetric").addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-m]");
      if (!btn) return;
      state.alMetric = btn.dataset.m;
      $$("#alMetric button").forEach((b) => b.classList.toggle("active", b === btn));
      if (state.al) renderLearningCurve(state.al.study_a);
    });

    $("#alTable").addEventListener("click", async (e) => {
      const promoteBtn = e.target.closest("button[data-promote]");
      if (promoteBtn) {
        e.stopPropagation();
        const idx = Number(promoteBtn.dataset.promote);
        const t = state.al && state.al.targets && state.al.targets[idx];
        if (!t) return;
        promoteBtn.disabled = true;
        try {
          const res = await api("/api/dev/internal-pins", {
            method: "POST",
            body: JSON.stringify({
              zone: t.zone_id,
              species: state.al.species,
              lon: t.lon,
              lat: t.lat,
              date: state.al.date,
              found: true,
              verified_by: "Active Learning",
              confidence_tag: "objetivo_al_pendiente",
              notes: `Promovido desde AL #${t.rank} (score ${t.acquisition_score}, H=${t.static_habitat_pct}%, ${t.walk_min} min desde ${t.nearest_parking})`,
            }),
          });
          toast(`Objetivo #${t.rank} promovido → chincheta interna ${res.pin.id}`);
          state.loaded.users = false;
        } catch (err) {
          toast(err.message, true);
        } finally {
          promoteBtn.disabled = false;
        }
        return;
      }

      const row = e.target.closest("tr[data-al-idx]");
      if (!row || e.target.closest("a")) return;
      const t = state.al && state.al.targets && state.al.targets[Number(row.dataset.alIdx)];
      if (t && state.alMap) {
        state.alMap.flyTo({ center: [Number(t.lon), Number(t.lat)], zoom: 12.2, duration: 500 });
        showTargetPopup(t);
      }
    });
  }

  // ======================================================== 5. RAINFALL
  async function loadRainfall(zoneOverride = null, yearOverride = null) {
    const zone = zoneOverride !== null ? zoneOverride : ($("#rfZone").value || "all");
    const year = yearOverride !== null ? yearOverride : ($("#rfYear").value || "");
    const qs = new URLSearchParams({ zone });
    if (year) qs.set("year", year);
    try {
      const data = await api(`/api/dev/rainfall-history?${qs.toString()}`);
      state.rainfall = data;
      state.loaded.rainfall = true;
      renderRainfall(data);
    } catch (err) {
      $("#rfAnnual").innerHTML = `<div class="err-box">${esc(err.message)}</div>`;
      toast(`Error cargando histórico de lluvias: ${err.message}`, true);
    }
  }

  function renderRainfall(data) {
    const selZone = data.selected_zone || "all";
    const selYear = data.selected_year;

    // Sync year dropdown without wiping options unnecessarily
    const years = (data.years_available || []).slice().reverse();
    $("#rfYear").innerHTML = years
      .map((y) => `<option value="${y}"${y === selYear ? " selected" : ""}>${y}</option>`)
      .join("");
    $("#rfZone").value = selZone;
    const csvQs = new URLSearchParams({ zone: selZone });
    if (selYear) csvQs.set("year", String(selYear));
    $("#rfCsv").href = `/api/dev/rainfall-history.csv?${csvQs.toString()}`;

    const stations = data.stations || [];
    $("#rfStations").innerHTML = stations
      .map(
        (s) => `<span class="chip"><b>${esc(s.station_name)} (${esc(s.idema)}):</b> ${s.file_present ? `${fmtInt(s.obs_days)} d · ${esc(s.start_date || "")}→${esc(s.end_date || "")}` : "sin fichero"}</span>`
      )
      .join("");

    renderAnnualRainChart(data.annual_series || [], selYear);
    renderMonthlyClimatologyChart(data.monthly_climatology || []);
    renderRainfallStats(data);
    renderDailyRainfall(data);
  }

  function renderAnnualRainChart(annual, selYear) {
    if (!annual.length) {
      $("#rfAnnual").innerHTML = `<div class="empty">Sin serie anual disponible.</div>`;
      return;
    }
    const W = 940;
    const H = 250;
    const m = { t: 18, r: 20, b: 34, l: 52 };
    const pw = W - m.l - m.r;
    const ph = H - m.t - m.b;
    const maxMm = Math.max(100, ...annual.map((a) => Number(a.total_mm || 0))) * 1.1;
    const avgAut = annual.reduce((s, a) => s + Number(a.autumn_mm || 0), 0) / annual.length;
    const slot = pw / annual.length;
    const barW = Math.max(10, Math.min(34, slot * 0.66));
    const yScale = (v) => m.t + (1 - v / maxMm) * ph;

    let svg = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">`;
    for (let i = 0; i <= 4; i++) {
      const val = (maxMm * i) / 4;
      const y = yScale(val);
      svg += `<line class="grid-line" x1="${m.l}" y1="${y.toFixed(1)}" x2="${W - m.r}" y2="${y.toFixed(1)}" />`;
      svg += `<text x="${m.l - 7}" y="${(y + 4).toFixed(1)}" text-anchor="end">${Math.round(val)}</text>`;
    }

    annual.forEach((a, i) => {
      const cx = m.l + slot * (i + 0.5);
      const x = cx - barW / 2;
      const totH = Math.max(0, (Number(a.total_mm || 0) / maxMm) * ph);
      const autH = Math.max(0, (Number(a.autumn_mm || 0) / maxMm) * ph);
      const isSel = a.year === selYear;
      const tip = `${a.year}\nAnual: ${fmt(a.total_mm, 1)} mm\nOtoño (Sep-Nov): ${fmt(a.autumn_mm, 1)} mm\nDías ≥5 mm: ${a.wet_days_5mm}\nTª media: ${fmt(a.mean_temp_c, 1, " °C")}`;
      svg += `<g data-tip="${esc(tip)}" data-rf-year="${a.year}" style="cursor:pointer;">`;
      svg += `<rect x="${x.toFixed(1)}" y="${(m.t + ph - totH).toFixed(1)}" width="${barW.toFixed(1)}" height="${totH.toFixed(1)}" rx="3" fill="${isSel ? "#475569" : "#334155"}" stroke="${isSel ? "#FAF9F5" : "none"}" stroke-width="${isSel ? 1.4 : 0}" />`;
      svg += `<rect x="${(x + 2).toFixed(1)}" y="${(m.t + ph - autH).toFixed(1)}" width="${Math.max(4, barW - 4).toFixed(1)}" height="${autH.toFixed(1)}" rx="2" fill="${isSel ? "#e07a57" : "#C96442"}" />`;
      svg += `<text x="${cx.toFixed(1)}" y="${H - 12}" text-anchor="middle" fill="${isSel ? "#FAF9F5" : "#94a3b8"}" font-weight="${isSel ? "700" : "400"}">${String(a.year).slice(-2)}</text>`;
      svg += `</g>`;
    });

    const yAvg = yScale(avgAut);
    svg += `<line x1="${m.l}" y1="${yAvg.toFixed(1)}" x2="${W - m.r}" y2="${yAvg.toFixed(1)}" stroke="#fbbf24" stroke-width="1.5" stroke-dasharray="5 4" />`;
    svg += `<text x="${W - m.r - 4}" y="${(yAvg - 5).toFixed(1)}" text-anchor="end" fill="#fbbf24">Media otoño ${avgAut.toFixed(0)} mm</text>`;
    svg += `</svg>`;

    $("#rfAnnual").innerHTML = svg;
    bindSvgTips($("#rfAnnual"));
    $$("[data-rf-year]", $("#rfAnnual")).forEach((g) => {
      g.addEventListener("click", () => {
        const y = g.getAttribute("data-rf-year");
        if (y) loadRainfall($("#rfZone").value, y);
      });
    });
  }

  function renderMonthlyClimatologyChart(monthly) {
    if (!monthly.length) {
      $("#rfMonthly").innerHTML = `<div class="empty">Sin climatología mensual.</div>`;
      return;
    }
    const W = 520;
    const H = 230;
    const m = { t: 18, r: 44, b: 30, l: 44 };
    const pw = W - m.l - m.r;
    const ph = H - m.t - m.b;
    const maxMm = Math.max(40, ...monthly.map((x) => Number(x.mean_mm || 0))) * 1.15;
    const temps = monthly.map((x) => x.mean_temp_c).filter((v) => v != null);
    const minT = temps.length ? Math.floor(Math.min(...temps) - 2) : 0;
    const maxT = temps.length ? Math.ceil(Math.max(...temps) + 2) : 25;
    const slot = pw / monthly.length;
    const barW = Math.max(10, slot * 0.58);
    const yMm = (v) => m.t + (1 - v / maxMm) * ph;
    const yT = (v) => m.t + (1 - (v - minT) / Math.max(1, maxT - minT)) * ph;

    let svg = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">`;
    for (let i = 0; i <= 4; i++) {
      const mmVal = (maxMm * i) / 4;
      const tVal = minT + ((maxT - minT) * i) / 4;
      const y = yMm(mmVal);
      svg += `<line class="grid-line" x1="${m.l}" y1="${y.toFixed(1)}" x2="${W - m.r}" y2="${y.toFixed(1)}" />`;
      svg += `<text x="${m.l - 6}" y="${(y + 4).toFixed(1)}" text-anchor="end">${Math.round(mmVal)}</text>`;
      svg += `<text x="${W - m.r + 6}" y="${(y + 4).toFixed(1)}" text-anchor="start" fill="#fbbf24">${tVal.toFixed(0)}°</text>`;
    }

    const tempPts = [];
    monthly.forEach((x, i) => {
      const cx = m.l + slot * (i + 0.5);
      const bh = (Number(x.mean_mm || 0) / maxMm) * ph;
      const isAut = x.month >= 9 && x.month <= 11;
      const tip = `${x.month_name}\nPrecip. media: ${fmt(x.mean_mm, 1)} mm\nTª media: ${fmt(x.mean_temp_c, 1, " °C")}`;
      svg += `<rect x="${(cx - barW / 2).toFixed(1)}" y="${(m.t + ph - bh).toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="3" fill="${isAut ? "#C96442" : "#38bdf8"}" opacity="0.82" data-tip="${esc(tip)}" />`;
      svg += `<text x="${cx.toFixed(1)}" y="${H - 10}" text-anchor="middle">${esc(x.month_name)}</text>`;
      if (x.mean_temp_c != null) tempPts.push({ cx, cy: yT(x.mean_temp_c), x });
    });

    if (tempPts.length) {
      const d = tempPts.map((p, i) => `${i === 0 ? "M" : "L"}${p.cx.toFixed(1)},${p.cy.toFixed(1)}`).join(" ");
      svg += `<path d="${d}" fill="none" stroke="#fbbf24" stroke-width="2.2" />`;
      tempPts.forEach((p) => {
        const tip = `${p.x.month_name}: ${fmt(p.x.mean_temp_c, 1, " °C")} · ${fmt(p.x.mean_mm, 1)} mm`;
        svg += `<circle cx="${p.cx.toFixed(1)}" cy="${p.cy.toFixed(1)}" r="3.4" fill="#fbbf24" stroke="#0b1220" stroke-width="1.2" data-tip="${esc(tip)}" />`;
      });
    }
    svg += `</svg>`;
    $("#rfMonthly").innerHTML = svg;
    bindSvgTips($("#rfMonthly"));
  }

  function renderRainfallStats(data) {
    const annual = data.annual_series || [];
    const sel = annual.find((a) => a.year === data.selected_year) || annual[annual.length - 1];
    $("#rfSelLabel").textContent = sel ? `${sel.year} · ${data.selected_zone === "all" ? "4 estaciones" : zoneName(data.selected_zone)}` : "";
    if (!sel) {
      $("#rfStats").innerHTML = `<div class="empty">Sin datos.</div>`;
      return;
    }
    const avgTot = annual.reduce((s, a) => s + Number(a.total_mm || 0), 0) / Math.max(1, annual.length);
    const avgAut = annual.reduce((s, a) => s + Number(a.autumn_mm || 0), 0) / Math.max(1, annual.length);
    const anomAut = avgAut > 0 ? ((sel.autumn_mm - avgAut) / avgAut) * 100 : 0;
    const wettest = annual.reduce((best, a) => (a.autumn_mm > best.autumn_mm ? a : best), annual[0]);
    const driest = annual.reduce((best, a) => (a.autumn_mm < best.autumn_mm ? a : best), annual[0]);

    const cards = [
      { l: `Total ${sel.year}`, v: `${fmt(sel.total_mm, 0)} mm`, f: `Media 2010–26: ${fmt(avgTot, 0)} mm` },
      { l: `Otoño ${sel.year}`, v: `${fmt(sel.autumn_mm, 0)} mm`, f: `${anomAut >= 0 ? "+" : ""}${anomAut.toFixed(0)}% vs media (${fmt(avgAut, 0)} mm)` },
      { l: "Días ≥5 mm", v: fmtInt(sel.wet_days_5mm), f: `${fmtInt(sel.obs_days)} días observados` },
      { l: "Tª media", v: fmt(sel.mean_temp_c, 1, " °C"), f: "Temperatura 2 m" },
      { l: "Otoño más húmedo", v: `${wettest.year}`, f: `${fmt(wettest.autumn_mm, 0)} mm` },
      { l: "Otoño más seco", v: `${driest.year}`, f: `${fmt(driest.autumn_mm, 0)} mm` },
    ];
    $("#rfStats").innerHTML = cards
      .map((c) => `<div class="stat"><div class="s-l">${esc(c.l)}</div><div class="s-v">${esc(c.v)}</div><div class="s-f">${esc(c.f)}</div></div>`)
      .join("");
  }

  function renderDailyRainfall(data) {
    const allDaily = data.daily_series || [];
    $("#rfDailyLabel").textContent = data.selected_year ? `(${data.selected_year} · ${allDaily.length} días)` : "";

    // Mini daily bar chart
    if (allDaily.length) {
      const W = 940;
      const H = 120;
      const m = { t: 10, r: 14, b: 22, l: 42 };
      const pw = W - m.l - m.r;
      const ph = H - m.t - m.b;
      const maxP = Math.max(10, ...allDaily.map((d) => Number(d.precip_mm || 0)));
      const step = pw / Math.max(1, allDaily.length);
      let svg = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">`;
      svg += `<line class="grid-line" x1="${m.l}" y1="${m.t}" x2="${W - m.r}" y2="${m.t}" />`;
      svg += `<text x="${m.l - 6}" y="${m.t + 4}" text-anchor="end">${Math.round(maxP)}</text>`;
      svg += `<text x="${m.l - 6}" y="${H - m.b}" text-anchor="end">0</text>`;
      allDaily.forEach((d, i) => {
        const p = Number(d.precip_mm || 0);
        if (p <= 0) return;
        const bh = Math.max(1.5, (p / maxP) * ph);
        const x = m.l + i * step;
        const isAut = Number(d.date.slice(5, 7)) >= 9 && Number(d.date.slice(5, 7)) <= 11;
        const tip = `${d.date}\nPrecip.: ${fmt(p, 1)} mm\nTª: ${fmt(d.temp_2m_c, 1, " °C")}\nViento: ${fmt(d.wind_kmh, 1, " km/h")}`;
        svg += `<rect x="${x.toFixed(1)}" y="${(m.t + ph - bh).toFixed(1)}" width="${Math.max(1.8, step * 0.9).toFixed(1)}" height="${bh.toFixed(1)}" fill="${isAut ? "#C96442" : "#38bdf8"}" data-tip="${esc(tip)}" />`;
      });
      // Month labels
      ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"].forEach((mn, idx) => {
        const x = m.l + ((idx + 0.5) / 12) * pw;
        svg += `<text x="${x.toFixed(1)}" y="${H - 5}" text-anchor="middle">${mn}</text>`;
      });
      svg += `</svg>`;
      $("#rfDailyChart").innerHTML = svg;
      bindSvgTips($("#rfDailyChart"));
    } else {
      $("#rfDailyChart").innerHTML = `<div class="empty">Sin observaciones diarias para este año.</div>`;
    }

    const onlyWet = $("#rfOnlyWet").checked;
    const rows = onlyWet ? allDaily.filter((d) => Number(d.precip_mm || 0) >= 1.0) : allDaily;
    const maxP = Math.max(1, ...rows.map((r) => Number(r.precip_mm || 0)));
    $("#rfDaily").innerHTML = rows.length
      ? rows
          .slice()
          .reverse()
          .slice(0, 180)
          .map((d) => {
            const p = Number(d.precip_mm || 0);
            const pct = Math.min(100, (p / maxP) * 100);
            return `<tr>
              <td class="mono">${esc(d.date)}</td>
              <td class="num"><b>${fmt(p, 1)}</b></td>
              <td class="num">${fmt(d.temp_2m_c, 1)}</td>
              <td class="num">${fmt(d.wind_kmh, 1)}</td>
              <td style="width:35%;"><div class="bar"><span style="width:${pct.toFixed(1)}%;background:${p >= 10 ? "var(--terra)" : "var(--sky)"}"></span></div></td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="5" class="empty">Sin filas que mostrar.</td></tr>`;
  }

  function bindRainfallControls() {
    $("#rfZone").addEventListener("change", () => loadRainfall($("#rfZone").value, $("#rfYear").value));
    $("#rfYear").addEventListener("change", () => loadRainfall($("#rfZone").value, $("#rfYear").value));
    $("#rfOnlyWet").addEventListener("change", () => {
      if (state.rainfall) renderDailyRainfall(state.rainfall);
    });
  }

  // ======================================================== 6. DEEPMIND
  async function loadDeepMind() {
    try {
      const data = await api("/api/dev/deepmind-forecasts");
      state.deepmind = data;
      state.loaded.deepmind = true;
      renderDeepMind(data);
    } catch (err) {
      $("#dmList").innerHTML = `<div class="err-box">${esc(err.message)}</div>`;
      toast(`Error cargando archivo DeepMind: ${err.message}`, true);
    }
  }

  function parseManualDays(rawText) {
    const txt = String(rawText || "").trim();
    if (!txt) return [];
    if (txt.startsWith("[") || txt.startsWith("{")) {
      const parsed = JSON.parse(txt);
      const arr = Array.isArray(parsed) ? parsed : parsed.days;
      if (!Array.isArray(arr)) throw new Error("El JSON debe ser un array de días o un objeto con clave 'days'.");
      return arr;
    }
    const lines = txt
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter(Boolean);
    const out = [];
    const numOrNull = (s) => {
      if (s === undefined || s === null || s === "") return null;
      const n = Number(String(s).replace(",", "."));
      return Number.isFinite(n) ? n : null;
    };
    for (const line of lines) {
      if (/^date\b|^fecha\b/i.test(line)) continue;
      const parts = line.split(/[\t;,]+/).map((s) => s.trim());
      if (parts.length < 2) throw new Error(`Línea inválida: "${line}"`);
      out.push({
        date: parts[0],
        precip_mm: numOrNull(parts[1]) ?? 0,
        temp_2m_c: numOrNull(parts[2]),
        spread_mm: numOrNull(parts[3]),
        suitability_pct: numOrNull(parts[4]),
      });
    }
    return out;
  }

  function fmtDelta(v, unit = "") {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    const cls = Math.abs(n) < 0.05 ? "muted" : n > 0 ? "delta-pos" : "delta-neg";
    return `<span class="${cls}">${n >= 0 ? "+" : ""}${n.toFixed(1)}${unit}</span>`;
  }

  function renderDeepMind(data) {
    const snaps = data.snapshots || [];
    $("#dmCount").textContent = `${snaps.length}`;
    $("#dmList").innerHTML = snaps.length
      ? snaps
          .map((s, idx) => {
            const days = s.days || [];
            const bc = s.baseline_comparison;
            const totalRain = days.reduce((a, d) => a + Number(d.precip_mm || 0), 0);
            const hasObs = days.some((d) => d.obs_precip_mm != null || d.obs_temp_2m_c != null);
            const modePill = s.mode === "capture" ? `<span class="pill sky">captura</span>` : `<span class="pill amber">manual</span>`;
            const bcHtml = bc
              ? `<div class="chips" style="margin-bottom:10px;">
                  <span class="chip"><b>Media captura:</b> ${fmt(bc.capture_mean_suitability_pct, 1, "%")}</span>
                  <span class="chip"><b>Media climatología:</b> ${fmt(bc.baseline_mean_suitability_pct, 1, "%")}</span>
                  <span class="chip"><b>Δ idoneidad:</b> ${fmtDelta(bc.delta_suitability_pts, " pts")}</span>
                  <span class="chip"><b>Lluvia captura/clim.:</b> ${fmt(bc.capture_total_precip_mm, 1)} / ${fmt(bc.baseline_total_precip_mm, 1)} mm</span>
                </div>`
              : "";
            const rowsHtml = days
              .map(
                (d) => `<tr>
                  <td class="mono">${esc(d.date)}</td>
                  <td class="num">${fmt(d.precip_mm, 1)}</td>
                  <td class="num">${fmt(d.temp_2m_c, 1)}</td>
                  <td class="num">${fmt(d.spread_mm, 2)}</td>
                  <td class="num"><b>${fmt(d.suitability_pct, 1, "%")}</b></td>
                  <td class="num">${d.obs_precip_mm != null ? fmt(d.obs_precip_mm, 1) : "—"}</td>
                  <td class="num">${fmtDelta(d.precip_delta_mm, " mm")}</td>
                  <td class="num">${d.obs_temp_2m_c != null ? fmt(d.obs_temp_2m_c, 1) : "—"}</td>
                  <td class="num">${fmtDelta(d.temp_delta_c, "°")}</td>
                </tr>`
              )
              .join("");

            return `<details class="snap"${idx === 0 ? " open" : ""}>
              <summary>
                <span class="caret">▶</span>
                <span class="snap-title">${esc(s.model_name)}</span>
                ${modePill}
                <span class="pill slate">${esc(s.zone_name || zoneName(s.zone_id))}</span>
                <span class="pill terra"><i>${esc(speciesName(s.species))}</i></span>
                <span class="mono tiny">init ${esc(s.init_date)} · ${days.length} d · ${fmt(totalRain, 1)} mm</span>
                ${hasObs ? '<span class="pill emerald">con obs. AEMET</span>' : ""}
                <span class="snap-meta">
                  <button class="btn sm bad" data-del-snap="${esc(s.id)}">Eliminar</button>
                </span>
              </summary>
              <div class="snap-body">
                ${s.notes ? `<p class="tiny" style="margin:0 0 8px;"><b>Notas:</b> ${esc(s.notes)}</p>` : ""}
                ${s.trend_label || s.weather_source ? `<p class="tiny mono" style="margin:0 0 8px;">Fuente: ${esc(s.weather_source || "—")}${s.trend_label ? ` · ${esc(s.trend_label)}` : ""}</p>` : ""}
                ${bcHtml}
                <div class="table-wrap"><table>
                  <thead><tr><th>Fecha</th><th class="num">Precip. (mm)</th><th class="num">Tª 2m (°C)</th><th class="num">Spread (mm)</th><th class="num">Idoneidad</th><th class="num">AEMET mm</th><th class="num">Δ precip</th><th class="num">AEMET °C</th><th class="num">Δ Tª</th></tr></thead>
                  <tbody>${rowsHtml || '<tr><td colspan="9" class="empty">Sin días.</td></tr>'}</tbody>
                </table></div>
              </div>
            </details>`;
          })
          .join("")
      : `<div class="empty">Todavía no hay snapshots archivados. Captura uno arriba o introduce una serie manual.</div>`;

    // Climate comparison card
    const cc = data.climate_comparison || {};
    const aemet = cc.aemet_baseline || {};
    const era5 = cc.era5_no_aemet_fusion || {};
    const wn = cc.weathernext3_vs_ecmwf || {};
    const wn3 = wn.weathernext3_5km_station_heads || {};
    const ecm = wn.ecmwf_era5_9_18km_orographic || {};

    $("#dmClimate").innerHTML = `
      <div class="kpis" style="margin-bottom:14px;">
        <div class="kpi emerald"><div class="k-label">Reducción σ aleat. WN3</div><div class="k-val">−${fmt(cc.aleatoric_sigma_reduction_wn3_pct, 1, "%")}</div><div class="k-foot">WeatherNext 3 (5 km) vs ECMWF/ERA5</div></div>
        <div class="kpi emerald"><div class="k-label">Reducción varianza WN3</div><div class="k-val">−${fmt(cc.aleatoric_variance_reduction_wn3_pct, 1, "%")}</div><div class="k-foot">Ensemble M=30 miembros</div></div>
        <div class="kpi sky"><div class="k-label">AEMET baseline AUC</div><div class="k-val">${fmt(aemet.coupled_auc, 3)}</div><div class="k-foot">Otoño ${fmt(aemet.temp_aut_auc, 3)} · FN ${fmt(aemet.fn_rate_pct, 1, "%")}</div></div>
        <div class="kpi amber"><div class="k-label">ERA5 sin fusión AEMET</div><div class="k-val">${fmt(era5.coupled_auc, 3)}</div><div class="k-foot">Otoño ${fmt(era5.temp_aut_auc, 3)} · FN ${fmt(era5.fn_rate_pct, 1, "%")}</div></div>
      </div>
      <div class="table-wrap"><table>
        <thead><tr><th>Fuente / Régimen climático</th><th class="num">σ lluvia (log)</th><th class="num">σ Tª (°C)</th><th class="num">σ_aleat(F)</th><th class="num">σ_aleat(S)</th><th class="num">AUC acopl.</th><th class="num">AUC año</th><th class="num">AUC otoño</th><th class="num">FN %</th></tr></thead>
        <tbody>
          <tr>
            <td><b>AEMET observado (fusión estación)</b><div class="tiny">Estudio v0.4 · baseline producción</div></td>
            <td class="num">—</td><td class="num">—</td><td class="num">—</td><td class="num">—</td>
            <td class="num"><b>${fmt(aemet.coupled_auc, 3)}</b></td><td class="num">${fmt(aemet.temp_year_auc, 3)}</td><td class="num">${fmt(aemet.temp_aut_auc, 3)}</td><td class="num">${fmt(aemet.fn_rate_pct, 1, "%")}</td>
          </tr>
          <tr>
            <td><b>ERA5-Land sin fusión AEMET</b><div class="tiny">Estudio v0.4 · reanálisis puro</div></td>
            <td class="num">—</td><td class="num">—</td><td class="num">—</td><td class="num">—</td>
            <td class="num">${fmt(era5.coupled_auc, 3)}</td><td class="num">${fmt(era5.temp_year_auc, 3)}</td><td class="num">${fmt(era5.temp_aut_auc, 3)}</td><td class="num">${fmt(era5.fn_rate_pct, 1, "%")}</td>
          </tr>
          <tr>
            <td><b>${esc(wn3.label || "WeatherNext 3 (5 km cabezas estación)")}</b><div class="tiny">Estudio v0.5 A1-c · M=${fmtInt(wn3.n_ensemble_members)}</div></td>
            <td class="num">${fmt(wn3.rain_log_sigma, 2)}</td><td class="num">${fmt(wn3.temp_sigma_c, 2)}</td>
            <td class="num"><b style="color:var(--emerald)">${fmt(wn3.sigma_aleatoric_F_pos_mean, 4)}</b></td>
            <td class="num"><b style="color:var(--emerald)">${fmt(wn3.sigma_aleatoric_S_pos_mean, 4)}</b></td>
            <td class="num">${fmt(wn3.ensemble_mean_coupled_auc, 3)}</td><td class="num">${fmt(wn3.ensemble_mean_temp_year_auc, 3)}</td><td class="num">${fmt(wn3.ensemble_mean_temp_aut_auc, 3)}</td><td class="num">${fmt(wn3.ensemble_mean_fn_rate_pct, 1, "%")}</td>
          </tr>
          <tr>
            <td><b>${esc(ecm.label || "ECMWF IFS / ERA5 orográfico (9–18 km)")}</b><div class="tiny">Estudio v0.5 A1-c · M=${fmtInt(ecm.n_ensemble_members)}</div></td>
            <td class="num">${fmt(ecm.rain_log_sigma, 2)}</td><td class="num">${fmt(ecm.temp_sigma_c, 2)}</td>
            <td class="num"><b style="color:var(--amber)">${fmt(ecm.sigma_aleatoric_F_pos_mean, 4)}</b></td>
            <td class="num"><b style="color:var(--amber)">${fmt(ecm.sigma_aleatoric_S_pos_mean, 4)}</b></td>
            <td class="num">${fmt(ecm.ensemble_mean_coupled_auc, 3)}</td><td class="num">${fmt(ecm.ensemble_mean_temp_year_auc, 3)}</td><td class="num">${fmt(ecm.ensemble_mean_temp_aut_auc, 3)}</td><td class="num">${fmt(ecm.ensemble_mean_fn_rate_pct, 1, "%")}</td>
          </tr>
        </tbody>
      </table></div>`;
  }

  function bindDeepMindActions() {
    $("#capForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const btn = e.target.querySelector('button[type="submit"]');
      btn.disabled = true;
      try {
        const res = await api("/api/dev/deepmind-forecasts/snapshot", {
          method: "POST",
          body: JSON.stringify({
            mode: "capture",
            zone: fd.get("zone"),
            species: fd.get("species"),
            model_name: fd.get("model_name"),
            date: fd.get("date") || todayIso(),
            days: Number(fd.get("days") || 10),
            live: fd.get("live") === "on",
            notes: fd.get("notes") || "",
          }),
        });
        toast(`Snapshot ${res.snapshot.id} capturado (${res.snapshot.days.length} días)`);
        e.target.elements.notes.value = "";
        await loadDeepMind();
      } catch (err) {
        toast(err.message, true);
      } finally {
        btn.disabled = false;
      }
    });

    $("#manExample").addEventListener("click", () => {
      const base = new Date(`${todayIso()}T12:00:00Z`);
      const rows = ["date,precip_mm,temp_2m_c,spread_mm,suitability_pct"];
      const sample = [
        [4.2, 12.1, 0.9, 34],
        [11.6, 10.8, 1.8, 41],
        [18.4, 9.5, 2.6, 52],
        [6.0, 10.2, 1.3, 58],
        [1.5, 11.4, 0.6, 61],
      ];
      sample.forEach(([p, t, sp, s], i) => {
        const d = new Date(base.getTime() + i * 86400000).toISOString().slice(0, 10);
        rows.push(`${d},${p},${t},${sp},${s}`);
      });
      $("#manDays").value = rows.join("\n");
      $("#manPreview").textContent = `${sample.length} días listos`;
    });

    $("#manDays").addEventListener("input", () => {
      try {
        const parsed = parseManualDays($("#manDays").value);
        $("#manPreview").textContent = parsed.length ? `${parsed.length} días válidos` : "";
      } catch (err) {
        $("#manPreview").textContent = err.message;
      }
    });

    $("#manForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      let days;
      try {
        days = parseManualDays(fd.get("days"));
        if (!days.length) throw new Error("Introduce al menos un día en JSON o formato tabular.");
      } catch (err) {
        toast(err.message, true);
        return;
      }
      const btn = e.target.querySelector('button[type="submit"]');
      btn.disabled = true;
      try {
        const res = await api("/api/dev/deepmind-forecasts/snapshot", {
          method: "POST",
          body: JSON.stringify({
            mode: "manual",
            model_name: fd.get("model_name"),
            zone_id: fd.get("zone_id"),
            species: fd.get("species"),
            init_date: fd.get("init_date") || todayIso(),
            days,
            notes: fd.get("notes") || "",
          }),
        });
        toast(`Snapshot manual ${res.snapshot.id} archivado`);
        $("#manDays").value = "";
        $("#manPreview").textContent = "";
        e.target.elements.notes.value = "";
        await loadDeepMind();
      } catch (err) {
        toast(err.message, true);
      } finally {
        btn.disabled = false;
      }
    });

    $("#dmList").addEventListener("click", async (e) => {
      const btn = e.target.closest("button[data-del-snap]");
      if (!btn) return;
      e.preventDefault();
      e.stopPropagation();
      const id = btn.dataset.delSnap;
      if (!window.confirm(`¿Eliminar el snapshot ${id}?`)) return;
      btn.disabled = true;
      try {
        await api(`/api/dev/deepmind-forecasts/${encodeURIComponent(id)}`, { method: "DELETE" });
        toast(`Snapshot ${id} eliminado`);
        await loadDeepMind();
      } catch (err) {
        toast(err.message, true);
        btn.disabled = false;
      }
    });
  }

  // ------------------------------------------------------------------ boot
  function boot() {
    initStaticControls();
    bindUsersForm();
    bindAuditActions();
    bindActiveLearningActions();
    bindRainfallControls();
    bindDeepMindActions();

    $("#tabs").addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-tab]");
      if (btn) switchTab(btn.dataset.tab);
    });

    $$("[data-reload]").forEach((btn) => {
      btn.addEventListener("click", () => ensureTabLoaded(btn.dataset.reload, true));
    });

    const hashTab = window.location.hash.replace(/^#/, "");
    const validTabs = ["checkpoints", "users", "audit", "active-learning", "rainfall", "deepmind"];
    const startTab = validTabs.includes(hashTab) ? hashTab : "checkpoints";
    // Always load overview header info once even if landing on another hash tab
    if (startTab !== "checkpoints") loadOverview();
    switchTab(startTab);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
