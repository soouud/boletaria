(() => {
  const kgEl = document.getElementById("simKg");
  const pressureEl = document.getElementById("simPressure");
  const buttonsEl = document.getElementById("simButtons");
  const practiceEl = document.getElementById("simPractice");
  const svgEl = document.getElementById("simChartSvg");

  if (!kgEl || !pressureEl || !buttonsEl || !practiceEl || !svgEl) return;

  const kgValEl = document.getElementById("simKgVal");
  const pressureValEl = document.getElementById("simPressureVal");
  const buttonsValEl = document.getElementById("simButtonsVal");

  const kpiYieldEl = document.getElementById("simKpiYield");
  const kpiSporesEl = document.getElementById("simKpiSpores");
  const kpiVerdictEl = document.getElementById("simKpiVerdict");
  const narrativeEl = document.getElementById("simNarrative");
  const presetBtns = Array.from(document.querySelectorAll(".sim-preset-btn"));

  const PRESETS = {
    boletaria: { kg: 2.5, pressure: 4, buttons: 0, practice: "cesta" },
    masificado: { kg: 6.0, pressure: 16, buttons: 35, practice: "bolsa_pisoteo" },
    sobreexplotacion: { kg: 10.0, pressure: 24, buttons: 70, practice: "rastrillado" },
  };

  function simulateScenario({ kg, pressure, buttonsPct, practice }) {
    // Biological baseline calibrated from Martínez-Peña et al. (2012):
    // 26–40.5 kg/ha/year mean fresh yield in Pinus sylvestris stands -> 33 kg/ha/year midpoint.
    const bioYieldKgHa = 33.0;
    const buttonsFrac = Math.max(0, Math.min(1, buttonsPct / 100.0));
    const bagPenalty = practice === "bolsa_pisoteo" ? 0.16 : practice === "rastrillado" ? 0.24 : 0.0;
    const tramplingFactor = practice === "cesta" ? 1.0 : practice === "bolsa_pisoteo" ? 1.25 : 1.35;

    // Trampling direct impact (Egli et al., 2006: up to ~30% reduction on fruit body emergence)
    const pressureNorm = Math.max(0, Math.min(1, (pressure - 2) / 23.0));
    const tramplingLoss = Math.min(0.42, 0.30 * Math.pow(pressureNorm, 0.85) * tramplingFactor);

    // Annual demand per hectare across a ~4-week main autumn flush relative to annual production
    const demandKgHa = kg * pressure * 1.35;
    const overExtraction = Math.max(0, (demandKgHa - bioYieldKgHa) / bioYieldKgHa);

    let vitality = 1.0;
    let sporeBank = 1.0;
    let soilIntegrity = 1.0;

    const series = [];
    for (let yr = 0; yr <= 10; yr++) {
      if (yr === 0) {
        series.push({
          year: 0,
          yieldPct: 100.0,
          vitalityPct: 100.0,
        });
        continue;
      }

      // Direct seasonal emergence hit from trampling and progressive soil horizon degradation
      if (practice === "rastrillado") {
        // Luoma et al. / Pilz & Norvell: deep duff raking drives 75-90% long-term fruiting collapse
        soilIntegrity = Math.max(0.14, soilIntegrity * 0.78);
      } else if (practice === "bolsa_pisoteo") {
        soilIntegrity = Math.max(0.58, soilIntegrity * (1.0 - 0.038 * pressureNorm) + 0.015 * (1.0 - pressureNorm));
      } else {
        soilIntegrity = Math.min(1.0, soilIntegrity * (1.0 - 0.012 * pressureNorm) + 0.03 * (1.0 - tramplingLoss));
      }

      // Spore rain balance: picking immature <4cm buttons + closed bags starves recruitment; leaving mature caps restores it
      const sporeInput = Math.max(0.05, (1.0 - buttonsFrac * 0.85) * (1.0 - bagPenalty) * soilIntegrity);
      const extractionStress = 0.065 * Math.min(2.2, overExtraction) + 0.08 * buttonsFrac * (0.4 + 0.6 * pressureNorm);
      const naturalRecovery = practice === "rastrillado" ? 0.01 : 0.065 * (1.0 - pressureNorm * 0.6);

      sporeBank = Math.max(0.10, Math.min(1.0, sporeBank + naturalRecovery * sporeInput - extractionStress));
      vitality = Math.max(0.08, Math.min(1.0, 0.58 * soilIntegrity + 0.42 * sporeBank));

      const rawYield =
        100.0 *
        vitality *
        (1.0 - tramplingLoss) *
        (practice === "rastrillado" ? Math.max(0.18, 1.0 - 0.55 * (1.0 - Math.exp(-yr * 0.45))) : 1.0);

      series.push({
        year: yr,
        yieldPct: Math.max(4.0, Math.min(100.0, rawYield)),
        vitalityPct: Math.max(6.0, Math.min(100.0, vitality * 100.0)),
      });
    }

    return { series, demandKgHa, bioYieldKgHa, tramplingLoss, overExtraction, buttonsFrac };
  }

  function renderChart(sim) {
    const W = 680;
    const H = 290;
    const padL = 48;
    const padR = 24;
    const padT = 24;
    const padB = 40;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const xOf = (yr) => padL + (yr / 10.0) * plotW;
    const yOf = (pct) => padT + (1.0 - Math.max(0, Math.min(110, pct)) / 110.0) * plotH;

    const pt10 = sim.series[sim.series.length - 1];
    const yieldColor = pt10.yieldPct < 40 ? "#B44332" : "#C96442";

    const buildPath = (key) =>
      sim.series
        .map((d, idx) => `${idx === 0 ? "M" : "L"}${xOf(d.year).toFixed(1)},${yOf(d[key]).toFixed(1)}`)
        .join(" ");

    const areaPath =
      buildPath("yieldPct") +
      ` L${xOf(10).toFixed(1)},${yOf(0).toFixed(1)} L${xOf(0).toFixed(1)},${yOf(0).toFixed(1)} Z`;

    const gridLines = [0, 25, 50, 75, 100]
      .map((val) => {
        const y = yOf(val).toFixed(1);
        const dash = val === 100 ? 'stroke-dasharray="5,4" stroke="#3B5B46" stroke-width="1.3"' : 'stroke="#E5E1D6" stroke-width="1"';
        return `
          <line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" ${dash} />
          <text x="${padL - 8}" y="${(Number(y) + 3.5).toFixed(1)}" text-anchor="end" font-size="10.5" fill="#7A766E" font-family="Inter, sans-serif">${val}%</text>
        `;
      })
      .join("");

    const xTicks = [0, 2, 4, 6, 8, 10]
      .map((yr) => {
        const x = xOf(yr).toFixed(1);
        const lbl = yr === 0 ? "Hoy" : `Año ${yr}`;
        return `
          <line x1="${x}" y1="${yOf(0).toFixed(1)}" x2="${x}" y2="${(yOf(0) + 4).toFixed(1)}" stroke="#CFC7B6" stroke-width="1" />
          <text x="${x}" y="${(yOf(0) + 17).toFixed(1)}" text-anchor="middle" font-size="10.5" fill="#7A766E" font-family="Inter, sans-serif">${lbl}</text>
        `;
      })
      .join("");

    const calloutYears = [1, 5, 10];
    const dots = calloutYears
      .map((yr) => {
        const d = sim.series[yr];
        const x = xOf(d.year).toFixed(1);
        const yY = yOf(d.yieldPct).toFixed(1);
        const yV = yOf(d.vitalityPct).toFixed(1);
        const lblY = d.yieldPct > 88 ? Number(yY) + 15 : Number(yY) - 9;
        return `
          <circle cx="${x}" cy="${yV}" r="3.4" fill="#3C6E8F" stroke="#FAF9F5" stroke-width="1.2" />
          <circle cx="${x}" cy="${yY}" r="4.3" fill="${yieldColor}" stroke="#FAF9F5" stroke-width="1.5" />
          <text x="${x}" y="${lblY.toFixed(1)}" text-anchor="middle" font-size="10.5" font-weight="600" fill="${yieldColor}" font-family="Inter, sans-serif">${Math.round(d.yieldPct)}%</text>
        `;
      })
      .join("");

    const dangerY = yOf(25).toFixed(1);
    const dangerH = (yOf(0) - yOf(25)).toFixed(1);

    svgEl.innerHTML = `
      <rect x="${padL}" y="${dangerY}" width="${plotW}" height="${dangerH}" fill="#B44332" opacity="0.08" />
      <text x="${padL + 8}" y="${(yOf(12) + 3).toFixed(1)}" font-size="10" fill="#B44332" font-weight="600" opacity="0.85" font-family="Inter, sans-serif">Umbral de agotamiento / desaparición local (&lt;25 %)</text>
      ${gridLines}
      ${xTicks}
      <text x="${padL + plotW}" y="${(yOf(100) - 6).toFixed(1)}" text-anchor="end" font-size="10" font-weight="600" fill="#3B5B46" font-family="Inter, sans-serif">Referencia sostenible (100 %)</text>
      <path d="${areaPath}" fill="${yieldColor}" opacity="0.10" />
      <path d="${buildPath("vitalityPct")}" fill="none" stroke="#3C6E8F" stroke-width="2" stroke-dasharray="2,0" />
      <path d="${buildPath("yieldPct")}" fill="none" stroke="${yieldColor}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
      ${dots}
    `;
  }

  function update() {
    const kg = parseFloat(kgEl.value);
    const pressure = parseInt(pressureEl.value, 10);
    const buttonsPct = parseInt(buttonsEl.value, 10);
    const practice = practiceEl.value;

    if (kgValEl) kgValEl.textContent = `${kg.toFixed(1).replace(".", ",")} kg`;
    if (pressureValEl) pressureValEl.textContent = `${pressure} rec./ha`;
    if (buttonsValEl) buttonsValEl.textContent = `${buttonsPct} %`;

    const sim = simulateScenario({ kg, pressure, buttonsPct, practice });
    renderChart(sim);

    const end = sim.series[sim.series.length - 1];
    const yield10 = Math.round(end.yieldPct);
    const vit10 = Math.round(end.vitalityPct);

    if (kpiYieldEl) {
      kpiYieldEl.textContent = `${yield10} %`;
      kpiYieldEl.style.color = yield10 >= 75 ? "#3B5B46" : yield10 >= 45 ? "#C48A34" : "#B44332";
    }
    if (kpiSporesEl) {
      kpiSporesEl.textContent = `${vit10} %`;
      kpiSporesEl.style.color = vit10 >= 75 ? "#3C6E8F" : vit10 >= 45 ? "#C48A34" : "#B44332";
    }

    let verdictText = "Equilibrio sostenible";
    let verdictColor = "#3B5B46";
    if (yield10 < 30 || practice === "rastrillado") {
      verdictText = "Riesgo severo de colapso";
      verdictColor = "#B44332";
    } else if (yield10 < 65) {
      verdictText = "Declive progresivo";
      verdictColor = "#C96442";
    }
    if (kpiVerdictEl) {
      kpiVerdictEl.textContent = verdictText;
      kpiVerdictEl.style.color = verdictColor;
    }

    if (narrativeEl) {
      const demandStr = sim.demandKgHa.toFixed(0);
      const trPct = Math.round(sim.tramplingLoss * 100);
      let driver = "Equilibrio entre extracción, pisoteo mínimo y liberación normal de esporas en cesta de mimbre.";
      if (practice === "rastrillado") {
        driver = "Limitante crítico: el rastrillado destruye las hifas superficiales y el horizonte orgánico (−75 a −90 % según Luoma et al.).";
      } else if (buttonsPct >= 30) {
        driver = "Limitante principal: la recogida de botones inmaduros (< 4 cm) bloquea el ciclo reproductor y agota el reclutamiento de esporas.";
      } else if (sim.overExtraction > 0.8 || trPct >= 20) {
        driver = `Limitante principal: presión de ${demandStr} kg/ha frente a ~33 kg/ha medios y ${trPct} % de pérdida directa por pisoteo de primordios.`;
      }
      narrativeEl.textContent = `Demanda estacional estimada: ~${demandStr} kg/ha·año (capacidad media pinar: ~33 kg/ha·año). ${driver}`;
    }

    presetBtns.forEach((btn) => {
      const p = PRESETS[btn.dataset.preset];
      const match =
        p &&
        Math.abs(p.kg - kg) < 0.05 &&
        p.pressure === pressure &&
        p.buttons === buttonsPct &&
        p.practice === practice;
      btn.classList.toggle("active", Boolean(match));
    });
  }

  presetBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const p = PRESETS[btn.dataset.preset];
      if (!p) return;
      kgEl.value = String(p.kg);
      pressureEl.value = String(p.pressure);
      buttonsEl.value = String(p.buttons);
      practiceEl.value = p.practice;
      update();
    });
  });

  [kgEl, pressureEl, buttonsEl, practiceEl].forEach((el) => {
    el.addEventListener("input", update);
    el.addEventListener("change", update);
  });

  update();
})();
