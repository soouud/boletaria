(() => {
  const root = document.getElementById("studioShowcase");
  if (!root) return;

  const SCENES = ["forecast", "layers", "inspector"];
  const SCENE_MS = 7000;
  const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const SCENE_META = {
    forecast: {
      title: "Anticipa el pico a +10 días",
      desc: "Mueve el deslizador para ver cómo responde cada ladera tras la lluvia y cómo evoluciona el margen de confianza de Motor Boletaria.",
      chip: "Lozoya–Morcuera · Proyección +10d · Boletus edulis",
    },
    layers: {
      title: "Capas térmicas y microclima 3D",
      desc: "Alterna entre idoneidad biológica, temperatura del suelo (°C), humedad topográfica (TWI) y zonificación legal sobre curvas de nivel cada 100 m.",
      chip: "Lozoya–Morcuera · Capas 3D · Cotas cada 100 m",
    },
    inspector: {
      title: "Inspecciona cada ladera al instante",
      desc: "Pulsa cualquiera de los 3 puntos del mapa para consultar idoneidad, 5 niveles cualitativos, microclima redondeado y normativa del coto.",
      chip: "Lozoya–Morcuera · Inspector Microclimático",
    },
  };

  // Curated autumn trajectory for Pinar de Rascafría (1.550 m) — +0d matches live Studio & Calendar convention
  const FORECAST_DAYS = [
    { off: 0, short: "Hoy", lbl: "Hoy (+0d)", pct: 54, zone: 46, rain: 2, conf: "alta", confLbl: "Alta", spread: 0, lo: 54, hi: 54, glow: 0.30 },
    { off: 1, short: "Día +1", lbl: "+1d · 13 oct", pct: 56, zone: 48, rain: 6, conf: "alta", confLbl: "Alta", spread: 4, lo: 52, hi: 60, glow: 0.36 },
    { off: 2, short: "Día +2", lbl: "+2d · 14 oct", pct: 62, zone: 53, rain: 18, conf: "alta", confLbl: "Alta", spread: 5, lo: 57, hi: 67, glow: 0.46 },
    { off: 3, short: "Día +3", lbl: "+3d · 15 oct", pct: 70, zone: 59, rain: 11, conf: "alta", confLbl: "Alta", spread: 5, lo: 65, hi: 75, glow: 0.58 },
    { off: 4, short: "Día +4", lbl: "+4d · 16 oct", pct: 77, zone: 64, rain: 3, conf: "alta", confLbl: "Alta", spread: 6, lo: 71, hi: 83, glow: 0.72 },
    { off: 5, short: "Día +5", lbl: "+5d · 17 oct", pct: 82, zone: 68, rain: 0, conf: "alta", confLbl: "Alta", spread: 7, lo: 75, hi: 89, glow: 0.82 },
    { off: 6, short: "Día +6", lbl: "+6d · 18 oct (Pico)", pct: 84, zone: 70, rain: 0, conf: "alta", confLbl: "Alta", spread: 7, lo: 77, hi: 91, glow: 0.90 },
    { off: 7, short: "Día +7", lbl: "+7d · 19 oct", pct: 81, zone: 67, rain: 1, conf: "media", confLbl: "Media", spread: 10, lo: 71, hi: 91, glow: 0.80 },
    { off: 8, short: "Día +8", lbl: "+8d · 20 oct", pct: 77, zone: 64, rain: 4, conf: "media", confLbl: "Media", spread: 11, lo: 66, hi: 88, glow: 0.70 },
    { off: 9, short: "Día +9", lbl: "+9d · 21 oct", pct: 74, zone: 61, rain: 2, conf: "baja", confLbl: "Baja", spread: 14, lo: 60, hi: 88, glow: 0.62 },
    { off: 10, short: "Día +10", lbl: "+10d · 22 oct", pct: 71, zone: 58, rain: 0, conf: "baja", confLbl: "Baja", spread: 15, lo: 56, hi: 86, glow: 0.54 },
  ];

  // 4-Layer thermal & microclimate explainer cards (mapped 1:1 to fresh 2026 Studio captures)
  const LAYERS = {
    suitability: {
      eyebrow: "Potencial de brotación",
      title: "Idoneidad Boletáculo® 3D",
      ticks: ["0% Nula", "35% Media", "70% Óptima", "100%"],
      signal: "Señal: hábitat del bosque + activación climática real",
      desc: "Prioriza qué laderas reúnen hoy árbol huésped, humedad de mantillo y temperatura óptima para fructificar.",
    },
    soil_temp: {
      eyebrow: "Capa térmica de suelo",
      title: "Temperatura del suelo (°C)",
      ticks: ["<5 °C Helada", "7–15 °C Activo", ">24 °C Freno"],
      signal: "Señal: ventana térmica del micelio y riesgo de helada",
      desc: "Distingue las cotas templadas donde el micelio fructifica (7–15 °C) frente a cumbres heladas (<5 °C) o solanas secas.",
    },
    twi: {
      eyebrow: "Hidrología del relieve",
      title: "Humedad Topográfica (TWI)",
      ticks: ["Cresta seca", "Media ladera", "Vaguada húmeda"],
      signal: "Señal: convergencia de escorrentía en vaguadas",
      desc: "Localiza barrancos y fondos cóncavos que conservan agua días después de la lluvia frente a lomas que drenan rápido.",
    },
    legal: {
      eyebrow: "Normativa sobre relieve",
      title: "Zonificación Legal y Cotos",
      ticks: ["Prohibido (PN)", "Coto regulado", "Régimen libre"],
      signal: "Señal: límites oficiales + filtro Ocultar Parque Nacional",
      desc: "Separa áreas de prohibición estricta (rojo), cotos municipales con permiso diario (ámbar) y zonas libres.",
    },
  };

  // IP-safe Inspector presets: integer suitability, 5-tier qualitative factors, rounded metrics
  const SPOTS = {
    rascafria: {
      x: 500,
      y: 265,
      name: "Pinar de Rascafría",
      coords: "Boletus edulis · 40.884°N, -3.821°W · 1.550 m",
      pct: 84,
      pctClass: "",
      hf: "Hábitat H: 86%\nImpulso F: 82%",
      legal: "Regulado · Coto Municipal Rascafría",
      legalMeta: "Permiso diario online con QR · Cupo hasta 10 kg/día · Cesta aireada obligatoria.",
      legalClass: "",
      limitTitle: "Condiciones alineadas",
      limitDesc: "Bosque óptimo, humedad edáfica activa y choque térmico reciente sin helada.",
      limitClass: "",
      ledger: [
        ["~11 °C", "T suelo estimada"],
        ["0,31 m³/m³", "Humedad edáfica"],
        ["~45 mm", "Lluvia acumulada"],
        ["8,6", "Humedad topog. (TWI)"],
      ],
      factors: [
        { name: "Huésped vegetal (P. sylvestris)", tier: "Óptimo", level: 5 },
        { name: "Humedad edáfica", tier: "Óptimo", level: 5 },
        { name: "Choque térmico reciente", tier: "Alto", level: 4 },
        { name: "Temperatura del suelo", tier: "Óptimo", level: 5 },
      ],
    },
    sur: {
      x: 340,
      y: 365,
      name: "Solana Sur · Morcuera",
      coords: "Boletus edulis · 40.832°N, -3.849°W · 1.420 m",
      pct: 28,
      pctClass: "is-dry",
      hf: "Hábitat H: 86%\nImpulso F: 18%",
      legal: "Regulado · Coto Miraflores de la Sierra",
      legalMeta: "Permiso diario telemático o presencial · Cupo hasta 10 kg/día.",
      legalClass: "",
      limitTitle: "Factor limitante: Humedad edáfica",
      limitDesc: "Ladera expuesta al viento seco del sur; conviene esperar al próximo frente.",
      limitClass: "is-warn",
      ledger: [
        ["~15 °C", "T suelo estimada"],
        ["0,14 m³/m³", "Humedad edáfica"],
        ["~10 mm", "Lluvia acumulada"],
        ["4,2", "Humedad topog. (TWI)"],
      ],
      factors: [
        { name: "Huésped vegetal (P. sylvestris)", tier: "Óptimo", level: 5 },
        { name: "Humedad edáfica", tier: "Desfavorable", level: 1 },
        { name: "Choque térmico reciente", tier: "Límite", level: 2 },
        { name: "Temperatura del suelo", tier: "Medio", level: 3 },
      ],
    },
    pn: {
      x: 645,
      y: 165,
      name: "Cuerda Larga · Parque Nacional",
      coords: "Boletus edulis · 40.896°N, -3.792°W · 1.840 m",
      pct: null,
      pctClass: "is-pn",
      hf: "Zona protegida\nSin índice activo",
      legal: "Prohibido · Parque Nacional Guadarrama",
      legalMeta: "Zona de Uso Restringido. Activa «Ocultar Parque Nacional» en Studio para filtrarla.",
      legalClass: "is-pn",
      limitTitle: "Protección integral",
      limitDesc: "Recolección estrictamente prohibida por normativa medioambiental vigente.",
      limitClass: "is-pn",
      ledger: [
        ["1.840 m", "Altitud oficial"],
        ["Reserva", "Régimen legal"],
        ["0 kg", "Cupo permitido"],
        ["Filtrable", "Capa legal 3D"],
      ],
      factors: [
        { name: "Protección legal vigente", tier: "Desfavorable", level: 1 },
        { name: "Transparencia cartográfica", tier: "Óptimo", level: 5 },
      ],
    },
  };

  const tabs = Array.from(root.querySelectorAll(".ss-tab"));
  const mapImgs = Array.from(root.querySelectorAll(".ss-map-img"));
  const hotspots = Array.from(root.querySelectorAll(".ss-hotspot"));
  const layerBtns = Array.from(root.querySelectorAll(".ss-layer-btn"));
  const playBtn = document.getElementById("ssPlayToggle");
  const playLbl = document.getElementById("ssPlayLabel");
  const railTitle = document.getElementById("ssRailTitle");
  const railDesc = document.getElementById("ssRailDesc");
  const stageChipText = document.getElementById("ssStageChipText");

  // Scene 1 elements
  const fcRange = document.getElementById("ssFcRange");
  const fcDayLbl = document.getElementById("ssFcDayLabel");
  const fcScoreEl = document.getElementById("ssFcScore");
  const fcConfDot = document.getElementById("ssFcConfDot");
  const fcConfLbl = document.getElementById("ssFcConfLabel");
  const fcConfDelta = document.getElementById("ssFcConfDelta");
  const fcChartEl = document.getElementById("ssFcChart");
  const kpiPillDay = document.getElementById("ssKpiPillDay");
  const kpiPillVal = document.getElementById("ssKpiPillVal");
  const kpiPillDot = document.getElementById("ssKpiPillDot");
  const kpiPillSub = document.getElementById("ssKpiPillSub");
  const heatBloomMain = document.getElementById("ssHeatBloomMain");
  const heatBloomSub = document.getElementById("ssHeatBloomSub");

  // Scene 2 elements (Layers)
  const legEyebrow = document.getElementById("ssLegendEyebrow");
  const legTitle = document.getElementById("ssLegendTitle");
  const legTicks = document.getElementById("ssLegendTicks");
  const legSignal = document.getElementById("ssLegendSignal");
  const legDesc = document.getElementById("ssLegendDesc");

  // Scene 3 elements (Inspector)
  const pinGroup = document.getElementById("ssPinAnchor");
  const pinHead = document.getElementById("ssPinHead");
  const pinLeader = document.getElementById("ssPinLeader");
  const inspTitle = document.getElementById("ssInspTitle");
  const inspCoords = document.getElementById("ssInspCoords");
  const inspPct = document.getElementById("ssInspPct");
  const inspHf = document.getElementById("ssInspHf");
  const inspLegal = document.getElementById("ssInspLegal");
  const inspLegalMeta = document.getElementById("ssInspLegalMeta");
  const inspLimit = document.getElementById("ssInspLimit");
  const inspLedger = document.getElementById("ssInspLedger");
  const inspFactors = document.getElementById("ssInspFactors");

  let currentScene = "forecast";
  let currentDay = 6;
  let currentSpot = "rascafria";
  let currentLayer = "suitability";
  let isPaused = reducedMotion;
  let isHoverPaused = false;
  let isInView = true;
  let sceneTimer = null;
  let subTimers = [];
  let pctAnimId = null;

  function clearSubTimers() {
    subTimers.forEach((id) => clearTimeout(id));
    subTimers = [];
  }

  function clearSceneTimer() {
    if (sceneTimer) {
      clearTimeout(sceneTimer);
      sceneTimer = null;
    }
  }

  function syncPauseUI() {
    root.classList.toggle("is-paused", isPaused);
    root.classList.toggle("is-hover-paused", !isPaused && isHoverPaused);
    if (playBtn) playBtn.setAttribute("aria-pressed", String(isPaused));
    if (playLbl) playLbl.textContent = isPaused ? "Reanudar" : "Pausar";
  }

  function setMapVisible(layerKey) {
    mapImgs.forEach((img) => {
      img.classList.toggle("is-visible", img.dataset.map === layerKey);
    });
  }

  function renderForecastChart(activeOff) {
    if (!fcChartEl) return;
    const W = 310;
    const H = 100;
    const padL = 26;
    const padR = 10;
    const padT = 10;
    const padB = 18;
    const innerW = W - padL - padR;
    const innerH = H - padT - padB;
    const maxRain = 20;

    const xOf = (i) => padL + (i / (FORECAST_DAYS.length - 1)) * innerW;
    const yOf = (v) => padT + innerH * (1 - v / 100);

    const bandPal = {
      alta: "rgba(16, 185, 129, 0.22)",
      media: "rgba(245, 158, 11, 0.25)",
      baja: "rgba(201, 100, 66, 0.28)",
    };
    const dotPal = { alta: "#10B981", media: "#F59E0B", baja: "#C96442" };

    let bandPolys = "";
    for (let i = 0; i < FORECAST_DAYS.length - 1; i++) {
      const a = FORECAST_DAYS[i];
      const b = FORECAST_DAYS[i + 1];
      const fill = bandPal[b.conf] || bandPal.media;
      const pts = [
        `${xOf(i).toFixed(1)},${yOf(a.hi).toFixed(1)}`,
        `${xOf(i + 1).toFixed(1)},${yOf(b.hi).toFixed(1)}`,
        `${xOf(i + 1).toFixed(1)},${yOf(b.lo).toFixed(1)}`,
        `${xOf(i).toFixed(1)},${yOf(a.lo).toFixed(1)}`,
      ].join(" ");
      bandPolys += `<polygon points="${pts}" fill="${fill}" />`;
    }

    const hiLine = FORECAST_DAYS.map((d, i) => `${xOf(i).toFixed(1)},${yOf(d.hi).toFixed(1)}`).join(" ");
    const loLine = FORECAST_DAYS.map((d, i) => `${xOf(i).toFixed(1)},${yOf(d.lo).toFixed(1)}`).join(" ");
    const spotLine = FORECAST_DAYS.map((d, i) => `${xOf(i).toFixed(1)},${yOf(d.pct).toFixed(1)}`).join(" ");
    const zoneLine = FORECAST_DAYS.map((d, i) => `${xOf(i).toFixed(1)},${yOf(d.zone).toFixed(1)}`).join(" ");

    const grid = [0, 50, 100]
      .map((val) => {
        const y = yOf(val).toFixed(1);
        return `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="rgba(244,241,232,0.12)" stroke-width="1"/>
                <text x="${padL - 4}" y="${(Number(y) + 3).toFixed(1)}" text-anchor="end" fill="#989388" font-size="8" font-family="JetBrains Mono, monospace">${val}%</text>`;
      })
      .join("");

    const bars = FORECAST_DAYS.map((d, i) => {
      if (!d.rain) return "";
      const bh = (d.rain / maxRain) * (innerH * 0.56);
      const x = xOf(i) - 4;
      const y = padT + innerH - bh;
      return `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="8" height="${bh.toFixed(1)}" rx="1" fill="rgba(88,166,216,0.52)"/>`;
    }).join("");

    const ax = xOf(activeOff).toFixed(1);
    const ay = yOf(FORECAST_DAYS[activeOff].pct).toFixed(1);

    const dots = FORECAST_DAYS.map((d, i) => {
      const cx = xOf(i).toFixed(1);
      const cy = yOf(d.pct).toFixed(1);
      const isAct = i === activeOff;
      const fill = dotPal[d.conf] || "#10B981";
      return `<circle class="ss-fc-dot" data-day="${i}" cx="${cx}" cy="${cy}" r="${isAct ? 4.5 : 2.7}" fill="${fill}" stroke="${isAct ? "#F4F1E8" : "#111412"}" stroke-width="${isAct ? 1.5 : 1}"/>`;
    }).join("");

    const xTicks = [0, 3, 6, 10]
      .map((i) => `<text x="${xOf(i).toFixed(1)}" y="${H - 4}" text-anchor="middle" fill="#989388" font-size="8" font-family="JetBrains Mono, monospace">${i === 0 ? "Hoy" : "+" + i + "d"}</text>`)
      .join("");

    fcChartEl.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Curva de proyección a 10 días con banda de confianza">
        ${grid}
        ${bars}
        <g>${bandPolys}</g>
        <polyline fill="none" stroke="rgba(244,241,232,0.28)" stroke-width="0.8" stroke-dasharray="2,2" points="${hiLine}"/>
        <polyline fill="none" stroke="rgba(244,241,232,0.28)" stroke-width="0.8" stroke-dasharray="2,2" points="${loLine}"/>
        <polyline fill="none" stroke="rgba(203,199,188,0.45)" stroke-width="1.2" stroke-dasharray="3,3" points="${zoneLine}"/>
        <polyline fill="none" stroke="#6EE7B7" stroke-width="2" points="${spotLine}"/>
        <line x1="${ax}" y1="${padT}" x2="${ax}" y2="${padT + innerH}" stroke="rgba(244,241,232,0.52)" stroke-width="1" stroke-dasharray="2,2"/>
        ${dots}
        <circle cx="${ax}" cy="${ay}" r="7.5" fill="none" stroke="rgba(110,231,183,0.45)" stroke-width="1.2"/>
        ${xTicks}
      </svg>
    `;

    fcChartEl.querySelectorAll(".ss-fc-dot").forEach((dot) => {
      dot.addEventListener("click", () => {
        pauseManually();
        updateForecastDay(Number(dot.dataset.day));
      });
    });
  }

  function updateForecastDay(offset) {
    const idx = Math.max(0, Math.min(FORECAST_DAYS.length - 1, Number(offset) || 0));
    currentDay = idx;
    const d = FORECAST_DAYS[idx];
    const confTxt = d.off === 0 ? `Confianza Hoy: ${d.confLbl}` : `Confianza +${d.off}d: ${d.confLbl}`;
    const marginTxt = d.spread === 0 ? "Observación actual" : `Margen ±${d.spread}%`;

    if (fcRange) fcRange.value = String(idx);
    if (fcDayLbl) fcDayLbl.textContent = d.lbl;
    if (fcScoreEl) fcScoreEl.textContent = `${d.pct}%`;
    if (fcConfDot) fcConfDot.className = `ss-conf-dot ${d.conf}`;
    if (fcConfLbl) fcConfLbl.textContent = confTxt;
    if (fcConfDelta) fcConfDelta.textContent = marginTxt;

    if (kpiPillDay) kpiPillDay.textContent = d.short;
    if (kpiPillVal) kpiPillVal.textContent = `${d.pct} %`;
    if (kpiPillDot) kpiPillDot.className = `ss-conf-dot ${d.conf}`;
    if (kpiPillSub) kpiPillSub.textContent = d.spread === 0 ? "Alta · Observación actual" : `${d.confLbl} · Margen ±${d.spread}%`;

    if (heatBloomMain) {
      heatBloomMain.style.opacity = String(d.glow);
      heatBloomMain.style.transform = `scale(${(0.84 + d.glow * 0.28).toFixed(3)})`;
    }
    if (heatBloomSub) {
      heatBloomSub.style.opacity = String((d.glow * 0.72).toFixed(2));
      heatBloomSub.style.transform = `scale(${(0.82 + d.glow * 0.25).toFixed(3)})`;
    }
    renderForecastChart(idx);
  }

  function animatePctRollup(targetPct) {
    if (!inspPct) return;
    if (pctAnimId) cancelAnimationFrame(pctAnimId);
    if (reducedMotion || targetPct === null) {
      inspPct.textContent = targetPct === null ? "Prohibido" : `${targetPct}%`;
      return;
    }
    const start = performance.now();
    const dur = 400;
    const tick = (now) => {
      const t = Math.min(1, (now - start) / dur);
      const eased = 1 - Math.pow(1 - t, 3);
      inspPct.textContent = `${Math.round(targetPct * eased)}%`;
      if (t < 1) pctAnimId = requestAnimationFrame(tick);
    };
    pctAnimId = requestAnimationFrame(tick);
  }

  function updateSpot(spotKey) {
    const sp = SPOTS[spotKey] || SPOTS.rascafria;
    currentSpot = spotKey;

    hotspots.forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.spot === spotKey);
    });

    if (pinGroup) pinGroup.setAttribute("transform", `translate(${sp.x}, ${sp.y})`);
    if (pinLeader) {
      pinLeader.setAttribute("x1", String(sp.x + 8));
      pinLeader.setAttribute("y1", String(sp.y - 16));
      pinLeader.setAttribute("x2", "658");
      pinLeader.setAttribute("y2", "130");
    }
    if (pinHead && !reducedMotion) {
      pinHead.classList.remove("is-dropping");
      void pinHead.getBoundingClientRect();
      pinHead.classList.add("is-dropping");
    }

    if (inspTitle) inspTitle.textContent = sp.name;
    if (inspCoords) inspCoords.textContent = sp.coords;
    if (inspPct) {
      inspPct.className = `ss-insp-pct ${sp.pctClass}`.trim();
      animatePctRollup(sp.pct);
    }
    if (inspHf) inspHf.innerHTML = sp.hf.replace("\n", "<br/>");
    if (inspLegal) {
      inspLegal.textContent = sp.legal;
      inspLegal.className = `ss-insp-legal ${sp.legalClass}`.trim();
    }
    if (inspLegalMeta) inspLegalMeta.textContent = sp.legalMeta;
    if (inspLimit) {
      inspLimit.className = `ss-insp-limit ss-stagger ${sp.limitClass}`.trim();
      inspLimit.innerHTML = `<strong>${sp.limitTitle}</strong>${sp.limitDesc}`;
    }
    if (inspLedger) {
      inspLedger.innerHTML = sp.ledger
        .map(([v, l]) => `<div class="ss-ledger-cell"><div class="ss-ledger-val">${v}</div><div class="ss-ledger-lbl">${l}</div></div>`)
        .join("");
    }
    if (inspFactors) {
      inspFactors.innerHTML = sp.factors
        .map((f) => {
          let segs = "";
          for (let s = 1; s <= 5; s++) {
            segs += `<span class="ss-factor-seg ${s <= f.level ? "on t-" + f.level : ""}"></span>`;
          }
          return `
            <div class="ss-factor-item">
              <div class="ss-factor-head">
                <span class="ss-factor-name">${f.name}</span>
                <span class="ss-factor-tier t-${f.level}">${f.tier}</span>
              </div>
              <div class="ss-factor-track" aria-hidden="true">${segs}</div>
            </div>
          `;
        })
        .join("");
    }
  }

  function updateLayer(layerKey) {
    const info = LAYERS[layerKey] || LAYERS.suitability;
    currentLayer = layerKey;
    root.dataset.layer = layerKey;
    setMapVisible(layerKey);

    layerBtns.forEach((btn) => {
      const active = btn.dataset.layer === layerKey;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });

    if (legEyebrow) legEyebrow.textContent = info.eyebrow;
    if (legTitle) legTitle.textContent = info.title;
    if (legTicks) legTicks.innerHTML = info.ticks.map((t) => `<span>${t}</span>`).join("");
    if (legSignal) legSignal.textContent = info.signal;
    if (legDesc) legDesc.textContent = info.desc;
  }

  function restartTabProgress() {
    tabs.forEach((tab) => {
      const bar = tab.querySelector(".ss-progress");
      if (!bar) return;
      bar.style.animation = "none";
      void bar.offsetWidth;
      bar.style.animation = "";
    });
  }

  function scheduleSubChoreography(scene) {
    clearSubTimers();
    if (isPaused || isHoverPaused || !isInView || reducedMotion) return;

    if (scene === "forecast") {
      const steps = [
        [0, 0],
        [1350, 2],
        [2700, 4],
        [4100, 6],
        [5600, 8],
      ];
      steps.forEach(([ms, day]) => {
        subTimers.push(setTimeout(() => {
          if (currentScene === "forecast" && !isPaused && !isHoverPaused) updateForecastDay(day);
        }, ms));
      });
    } else if (scene === "layers") {
      updateLayer("suitability");
      subTimers.push(setTimeout(() => {
        if (currentScene === "layers" && !isPaused && !isHoverPaused) updateLayer("soil_temp");
      }, 1750));
      subTimers.push(setTimeout(() => {
        if (currentScene === "layers" && !isPaused && !isHoverPaused) updateLayer("twi");
      }, 3500));
      subTimers.push(setTimeout(() => {
        if (currentScene === "layers" && !isPaused && !isHoverPaused) updateLayer("legal");
      }, 5250));
    } else if (scene === "inspector") {
      updateSpot("rascafria");
      subTimers.push(setTimeout(() => {
        if (currentScene === "inspector" && !isPaused && !isHoverPaused) updateSpot("sur");
      }, 3500));
    }
  }

  function scheduleNextScene() {
    clearSceneTimer();
    if (isPaused || isHoverPaused || !isInView) return;
    sceneTimer = setTimeout(() => {
      const nextIdx = (SCENES.indexOf(currentScene) + 1) % SCENES.length;
      activateScene(SCENES[nextIdx], false);
    }, SCENE_MS);
  }

  function activateScene(scene, fromUser) {
    if (!SCENES.includes(scene)) return;
    currentScene = scene;
    root.dataset.scene = scene;

    tabs.forEach((tab) => {
      const active = tab.dataset.go === scene;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });

    const meta = SCENE_META[scene];
    if (meta) {
      if (railTitle) railTitle.textContent = meta.title;
      if (railDesc) railDesc.textContent = meta.desc;
      if (stageChipText) stageChipText.textContent = meta.chip;
    }

    if (scene === "forecast") {
      setMapVisible("suitability");
      updateForecastDay(fromUser ? currentDay : 0);
    } else if (scene === "layers") {
      updateLayer(fromUser ? currentLayer : "suitability");
    } else if (scene === "inspector") {
      setMapVisible("suitability");
      updateSpot(fromUser ? currentSpot : "rascafria");
    }

    restartTabProgress();
    scheduleSubChoreography(scene);
    scheduleNextScene();
  }

  function pauseManually() {
    isPaused = true;
    clearSceneTimer();
    clearSubTimers();
    syncPauseUI();
  }

  function resumeAuto() {
    isPaused = false;
    isHoverPaused = false;
    syncPauseUI();
    restartTabProgress();
    scheduleSubChoreography(currentScene);
    scheduleNextScene();
  }

  tabs.forEach((tab, idx) => {
    tab.addEventListener("click", () => {
      activateScene(tab.dataset.go, true);
    });
    tab.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft" && e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
      e.preventDefault();
      const dir = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1;
      const next = (idx + dir + tabs.length) % tabs.length;
      tabs[next].focus();
      activateScene(tabs[next].dataset.go, true);
    });
  });

  if (playBtn) {
    playBtn.addEventListener("click", () => {
      if (isPaused) resumeAuto();
      else pauseManually();
    });
  }

  if (fcRange) {
    fcRange.addEventListener("input", () => {
      pauseManually();
      updateForecastDay(Number(fcRange.value));
    });
  }

  hotspots.forEach((btn) => {
    btn.addEventListener("click", () => {
      pauseManually();
      updateSpot(btn.dataset.spot);
    });
  });

  layerBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      pauseManually();
      updateLayer(btn.dataset.layer);
    });
  });

  const stageEl = root.querySelector(".ss-stage");
  if (stageEl) {
    stageEl.addEventListener("pointerenter", () => {
      if (isPaused) return;
      isHoverPaused = true;
      clearSceneTimer();
      clearSubTimers();
      syncPauseUI();
    });
    stageEl.addEventListener("pointerleave", () => {
      if (isPaused || !isHoverPaused) return;
      isHoverPaused = false;
      syncPauseUI();
      restartTabProgress();
      scheduleSubChoreography(currentScene);
      scheduleNextScene();
    });
  }

  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries.some((entry) => entry.isIntersecting);
        isInView = visible;
        if (!visible) {
          clearSceneTimer();
          clearSubTimers();
        } else if (!isPaused && !isHoverPaused) {
          restartTabProgress();
          scheduleSubChoreography(currentScene);
          scheduleNextScene();
        }
      },
      { threshold: 0.2 }
    );
    observer.observe(root);
  }

  syncPauseUI();
  if (reducedMotion) {
    currentDay = 6;
    activateScene("forecast", true);
  } else {
    activateScene("forecast", false);
  }
})();
