(function () {
  "use strict";

  // =========================================================================
  // Deterministic PRNG so the 3D Sierra de Guadarrama diorama is always crisp
  // =========================================================================
  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function clamp(v, min, max) {
    return v < min ? min : v > max ? max : v;
  }

  function lerp(a, b, t) {
    return a + (b - a) * t;
  }

  function smoothstep(edge0, edge1, x) {
    const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
    return t * t * (3 - 2 * t);
  }

  function easeInOutCubic(t) {
    return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  }

  function mixRgb(c1, c2, t) {
    const k = clamp(t, 0, 1);
    return [
      Math.round(c1[0] + (c2[0] - c1[0]) * k),
      Math.round(c1[1] + (c2[1] - c1[1]) * k),
      Math.round(c1[2] + (c2[2] - c1[2]) * k),
    ];
  }

  function rgbStr(c, alpha) {
    if (alpha === undefined || alpha >= 0.999) {
      return "rgb(" + c[0] + "," + c[1] + "," + c[2] + ")";
    }
    return "rgba(" + c[0] + "," + c[1] + "," + c[2] + "," + alpha.toFixed(3) + ")";
  }

  // =========================================================================
  // Editorial Copy & Candidate Zone Data (Plain-language Spanish)
  // =========================================================================
  const STEPS = [
    {
      kicker: "Paso 01 · Lectura del monte",
      title: "Primero observamos el bosque entero",
      body:
        "Cada ladera recibe una cantidad distinta de sol, viento y lluvia. Nuestra inteligencia artificial analiza el relieve y el tipo de arbolado para entender cómo respira el monte en cada rincón.",
      badge: "Vista general · Relieve y bosque 3D",
      targetT: 0.08,
    },
    {
      kicker: "Paso 02 · Comparativa Boletáculo®",
      title: "Comparamos dos laderas vecinas al detalle",
      body:
        "Aunque estén a pocos minutos andando, dos zonas pueden comportarse de forma opuesta. Boletáculo® cruza cinco factores sencillos —lluvia, humedad, temperatura, orientación y hábitat— y puntúa cada punto del 0 al 100.",
      badge: "Comparando dos zonas candidatas",
      targetT: 0.52,
    },
    {
      kicker: "Paso 03 · El rincón elegido",
      title: "Bajamos al suelo donde brota el boletus",
      body:
        "Cuando la humedad aguanta bajo el musgo y el pinar protege del sol directo, aparecen las condiciones que busca el boletus. Así vas directo a las zonas con más opciones y evitas caminar en balde.",
      badge: "Zona A · Suelo de pinar umbrío",
      targetT: 0.96,
    },
  ];

  const RADAR_AXES = [
    { key: "lluvia", label: "Lluvia" },
    { key: "humedad", label: "Humedad" },
    { key: "temperatura", label: "Temp." },
    { key: "orientacion", label: "Orientación" },
    { key: "habitat", label: "Hábitat" },
  ];

  const SPOTS = {
    north: {
      id: "north",
      code: "Zona A",
      name: "Ladera Norte",
      score: 87,
      verdictStrong: "Muy favorable.",
      verdictRest: "Suelo fresco bajo pinar y humedad estable tras la lluvia.",
      axes: { lluvia: 88, humedad: 92, temperatura: 84, orientacion: 90, habitat: 86 },
      worldX: -3.2,
      worldZ: -1.6,
    },
    south: {
      id: "south",
      code: "Zona B",
      name: "Ladera Sur",
      score: 34,
      verdictStrong: "Poco favorable.",
      verdictRest: "Demasiado sol directo; el mantillo se seca demasiado rápido.",
      axes: { lluvia: 52, humedad: 28, temperatura: 36, orientacion: 22, habitat: 48 },
      worldX: 3.4,
      worldZ: -1.35,
    },
  };

  // =========================================================================
  // Terrain Heightfield (Sierra de Guadarrama stylized valley)
  // =========================================================================
  function terrainHeight(x, z) {
    // North-facing ridge on the left/back (x < 0, z < 0), central valley, sunny south slope on right
    const ridgeNorth = 2.45 * Math.exp(-((x + 6.4) * (x + 6.4)) / 42 - ((z + 5.8) * (z + 5.8)) / 38);
    const ridgeSouth = 1.95 * Math.exp(-((x - 6.8) * (x - 6.8)) / 36 - ((z - 2.2) * (z - 2.2)) / 34);
    const valley = -0.62 * Math.exp(-((x - 0.4 + z * 0.25) * (x - 0.4 + z * 0.25)) / 7.5);
    const undulation =
      0.28 * Math.sin(x * 0.34 + 0.5) * Math.cos(z * 0.29 - 0.2) +
      0.14 * Math.cos(x * 0.65 - z * 0.52);

    // Gently flatten a cozy mossy terrace right around Zona A (-3.2, -1.6) so the boletus sits cleanly
    const dxA = x - SPOTS.north.worldX;
    const dzA = z - SPOTS.north.worldZ;
    const distA2 = dxA * dxA + dzA * dzA;
    const terraceBlend = Math.exp(-distA2 / 1.4);

    const raw = ridgeNorth + ridgeSouth + valley + undulation;
    const terraceTarget = 0.88;
    return raw * (1 - terraceBlend * 0.65) + terraceTarget * (terraceBlend * 0.65);
  }

  function terrainNormal(x, z) {
    const eps = 0.16;
    const hL = terrainHeight(x - eps, z);
    const hR = terrainHeight(x + eps, z);
    const hD = terrainHeight(x, z - eps);
    const hU = terrainHeight(x, z + eps);
    const nx = hL - hR;
    const ny = 2 * eps;
    const nz = hD - hU;
    const len = Math.hypot(nx, ny, nz) || 1;
    return [nx / len, ny / len, nz / len];
  }

  // =========================================================================
  // 3D Vector & Camera Projection Helpers
  // =========================================================================
  function sub3(a, b) {
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  }
  function cross3(a, b) {
    return [
      a[1] * b[2] - a[2] * b[1],
      a[2] * b[0] - a[0] * b[2],
      a[0] * b[1] - a[1] * b[0],
    ];
  }
  function dot3(a, b) {
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  }
  function norm3(v) {
    const l = Math.hypot(v[0], v[1], v[2]) || 1;
    return [v[0] / l, v[1] / l, v[2] / l];
  }

  function buildCamera(pos, target, fovDeg, width, height) {
    const forward = norm3(sub3(target, pos));
    const worldUp = [0, 1, 0];
    const right = norm3(cross3(forward, worldUp));
    const up = cross3(right, forward);
    const f = (height * 0.5) / Math.tan(((fovDeg * Math.PI) / 180) * 0.5);
    return {
      pos: pos,
      right: right,
      up: up,
      forward: forward,
      f: f,
      cx: width * 0.5,
      cy: height * 0.5,
      width: width,
      height: height,
    };
  }

  function projectPoint(cam, p) {
    const dx = p[0] - cam.pos[0];
    const dy = p[1] - cam.pos[1];
    const dz = p[2] - cam.pos[2];
    const vx = dx * cam.right[0] + dy * cam.right[1] + dz * cam.right[2];
    const vy = dx * cam.up[0] + dy * cam.up[1] + dz * cam.up[2];
    const vz = dx * cam.forward[0] + dy * cam.forward[1] + dz * cam.forward[2];
    if (vz <= 0.08) return null;
    const scale = cam.f / vz;
    return {
      x: cam.cx + vx * scale,
      y: cam.cy - vy * scale,
      z: vz,
      scale: scale,
    };
  }

  // =========================================================================
  // Procedural 3D Geometry Builders (Terrain, Pines, Oaks, Moss, Boletus)
  // =========================================================================
  const SUN_DIR = norm3([0.62, 0.72, 0.32]);
  const FOG_COLOR = [238, 234, 222]; // Warm editorial morning mist

  function buildSceneData() {
    const rand = mulberry32(42197);

    // 1. Terrain Quads (26 x 26)
    const gridN = 26;
    const halfSpan = 12.2;
    const step = (halfSpan * 2) / gridN;
    const verts = [];
    for (let iz = 0; iz <= gridN; iz++) {
      const row = [];
      const z = -halfSpan + iz * step;
      for (let ix = 0; ix <= gridN; ix++) {
        const x = -halfSpan + ix * step;
        row.push([x, terrainHeight(x, z), z]);
      }
      verts.push(row);
    }

    const terrainFaces = [];
    for (let iz = 0; iz < gridN; iz++) {
      for (let ix = 0; ix < gridN; ix++) {
        const p00 = verts[iz][ix];
        const p10 = verts[iz][ix + 1];
        const p11 = verts[iz + 1][ix + 1];
        const p01 = verts[iz + 1][ix];
        const cx = (p00[0] + p10[0] + p11[0] + p01[0]) * 0.25;
        const cy = (p00[1] + p10[1] + p11[1] + p01[1]) * 0.25;
        const cz = (p00[2] + p10[2] + p11[2] + p01[2]) * 0.25;
        const n = terrainNormal(cx, cz);
        const light = clamp(dot3(n, SUN_DIR), 0, 1);

        // North-west mossy pine slope vs south-east dry ochre slope
        const moisture = clamp(0.55 - cx * 0.065 - cz * 0.035 + (cy > 1.2 ? 0.08 : 0), 0, 1);
        const lushBase = [76, 108, 82]; // Deep Boletaria pine/moss green
        const dryBase = [166, 152, 118]; // Warm dry granite/ochre grass
        const valleyDark = [62, 86, 68];

        let baseCol = mixRgb(dryBase, lushBase, moisture);
        if (cy < 0.05) {
          baseCol = mixRgb(baseCol, valleyDark, 0.35);
        }

        // Shade with warm sun & cool shadow
        const shaded = mixRgb(
          [Math.round(baseCol[0] * 0.68), Math.round(baseCol[1] * 0.72), Math.round(baseCol[2] * 0.74)],
          [
            Math.min(255, Math.round(baseCol[0] * 1.16 + 14)),
            Math.min(255, Math.round(baseCol[1] * 1.13 + 10)),
            Math.min(255, Math.round(baseCol[2] * 1.04 + 4)),
          ],
          light
        );

        terrainFaces.push({
          pts: [p00, p10, p11, p01],
          center: [cx, cy, cz],
          color: shaded,
          stroke: mixRgb(shaded, [250, 249, 245], 0.14),
        });
      }
    }

    // 2. Stylized 3D Trees (Scots Pines + Pyrenean Oaks)
    const trees = [];
    const spotA = [SPOTS.north.worldX, SPOTS.north.worldZ];
    const spotB = [SPOTS.south.worldX, SPOTS.south.worldZ];

    for (let i = 0; i < 64; i++) {
      const x = lerp(-10.6, 10.6, rand());
      const z = lerp(-10.2, 9.6, rand());

      // Keep clear sightline around Zona A clearing (and camera approach corridor from +x/+z toward Zona A)
      const distA = Math.hypot(x - spotA[0], z - spotA[1]);
      const distB = Math.hypot(x - spotB[0], z - spotB[1]);
      if (distA < 1.35) continue;
      if (distB < 1.15) continue;
      // Clear approach corridor for Step 3 camera
      if (x > spotA[0] - 0.4 && x < spotA[0] + 2.8 && z > spotA[1] + 0.3 && z < spotA[1] + 3.6) {
        continue;
      }

      const y = terrainHeight(x, z);
      const isNorthSide = x < 0.8 + (rand() - 0.5) * 2.4;
      const type = isNorthSide ? (rand() < 0.82 ? "pine" : "oak") : rand() < 0.42 ? "pine" : "oak";
      const scale = lerp(0.75, 1.32, rand());
      trees.push({
        x: x,
        y: y,
        z: z,
        type: type,
        scale: scale,
        rot: rand() * Math.PI * 2,
        tint: (rand() - 0.5) * 18,
      });
    }

    // Add a few framing pines gently behind Zona A so Step 3 has a lush forest backdrop
    const backdropPines = [
      { x: spotA[0] - 1.75, z: spotA[1] - 1.55, scale: 1.28 },
      { x: spotA[0] - 0.55, z: spotA[1] - 2.15, scale: 1.18 },
      { x: spotA[0] + 0.95, z: spotA[1] - 1.85, scale: 1.24 },
      { x: spotA[0] - 2.25, z: spotA[1] - 0.15, scale: 1.08 },
    ];
    for (let i = 0; i < backdropPines.length; i++) {
      const bp = backdropPines[i];
      trees.push({
        x: bp.x,
        y: terrainHeight(bp.x, bp.z),
        z: bp.z,
        type: "pine",
        scale: bp.scale,
        rot: i * 1.3,
        tint: -6 + i * 4,
      });
    }

    // 3. Detailed Forest Floor & Hero 3D Boletus Mushroom at Zona A
    const bx = SPOTS.north.worldX;
    const bz = SPOTS.north.worldZ;
    const by = terrainHeight(bx, bz);

    // Moss cushions around the boletus
    const mossMounds = [];
    for (let i = 0; i < 14; i++) {
      const ang = (i / 14) * Math.PI * 2 + rand() * 0.4;
      const rad = i === 0 ? 0 : lerp(0.18, 0.72, rand());
      const mx = bx + Math.cos(ang) * rad;
      const mz = bz + Math.sin(ang) * rad;
      mossMounds.push({
        x: mx,
        y: terrainHeight(mx, mz),
        z: mz,
        rx: i === 0 ? 0.52 : lerp(0.16, 0.34, rand()),
        ry: i === 0 ? 0.11 : lerp(0.05, 0.11, rand()),
        color: mixRgb([56, 94, 65], [102, 138, 86], rand()),
      });
    }

    // Scattered 3D pine needles & pebbles
    const needles = [];
    for (let i = 0; i < 34; i++) {
      const ang = rand() * Math.PI * 2;
      const rad = lerp(0.12, 0.82, rand());
      const nx = bx + Math.cos(ang) * rad;
      const nz = bz + Math.sin(ang) * rad;
      const ny = terrainHeight(nx, nz) + 0.035;
      const dir = rand() * Math.PI * 2;
      const len = lerp(0.09, 0.19, rand());
      needles.push({
        p1: [nx - Math.cos(dir) * len * 0.5, ny, nz - Math.sin(dir) * len * 0.5],
        p2: [nx + Math.cos(dir) * len * 0.5, ny + 0.012, nz + Math.sin(dir) * len * 0.5],
        color: rand() < 0.65 ? [148, 102, 62] : [118, 82, 48],
      });
    }

    // Floating forest light motes
    const motes = [];
    for (let i = 0; i < 24; i++) {
      motes.push({
        x: bx + lerp(-0.9, 0.9, rand()),
        y: by + lerp(0.18, 1.15, rand()),
        z: bz + lerp(-0.8, 0.8, rand()),
        phase: rand() * Math.PI * 2,
        speed: lerp(0.6, 1.4, rand()),
        size: lerp(1.3, 2.8, rand()),
      });
    }

    return {
      terrainFaces: terrainFaces,
      trees: trees,
      boletusOrigin: [bx, by, bz],
      mossMounds: mossMounds,
      needles: needles,
      motes: motes,
      spotAY: by,
      spotBY: terrainHeight(SPOTS.south.worldX, SPOTS.south.worldZ),
    };
  }

  // Build 3D faces for a stylized Boletus edulis mushroom (revolved lathe mesh)
  function pushBoletusFaces(drawList, cam, origin, scale, revealAlpha, tiltX, tiltZ) {
    if (revealAlpha <= 0.01) return;
    const ox = origin[0];
    const oy = origin[1];
    const oz = origin[2];

    const segs = 14;
    const grow = 0.25 + 0.75 * easeInOutCubic(revealAlpha);
    const s = scale * grow;

    function localToWorld(lx, ly, lz) {
      // Subtle organic lean
      const rx = lx + ly * tiltX;
      const rz = lz + ly * tiltZ;
      return [ox + rx * s, oy + ly * s, oz + rz * s];
    }

    function addLatheSection(profile, baseRgb, highlightRgb, specularBoost) {
      for (let r = 0; r < profile.length - 1; r++) {
        const y0 = profile[r][0];
        const rad0 = profile[r][1];
        const y1 = profile[r + 1][0];
        const rad1 = profile[r + 1][1];
        const tint0 = profile[r][2] || 0;

        for (let i = 0; i < segs; i++) {
          const a0 = (i / segs) * Math.PI * 2;
          const a1 = ((i + 1) / segs) * Math.PI * 2;
          const am = (a0 + a1) * 0.5;

          const p0 = localToWorld(Math.cos(a0) * rad0, y0, Math.sin(a0) * rad0);
          const p1 = localToWorld(Math.cos(a1) * rad0, y0, Math.sin(a1) * rad0);
          const p2 = localToWorld(Math.cos(a1) * rad1, y1, Math.sin(a1) * rad1);
          const p3 = localToWorld(Math.cos(a0) * rad1, y1, Math.sin(a0) * rad1);

          const pr0 = projectPoint(cam, p0);
          const pr1 = projectPoint(cam, p1);
          const pr2 = projectPoint(cam, p2);
          const pr3 = projectPoint(cam, p3);
          if (!pr0 || !pr1 || !pr2 || !pr3) continue;

          // Approximate outward surface normal for warm shading
          const dy = y1 - y0;
          const dr = rad1 - rad0;
          const ny = -dr;
          const nr = dy;
          const nLen = Math.hypot(nr, ny) || 1;
          const nx = (Math.cos(am) * nr) / nLen;
          const nz = (Math.sin(am) * nr) / nLen;
          const normal = [nx, ny / nLen, nz];

          const ndl = clamp(dot3(normal, SUN_DIR), 0, 1);
          let col = mixRgb(baseRgb, highlightRgb, clamp(ndl * 0.9 + tint0, 0, 1));
          if (specularBoost > 0 && ndl > 0.72) {
            const spec = Math.pow((ndl - 0.72) / 0.28, 2) * specularBoost;
            col = mixRgb(col, [252, 244, 232], clamp(spec, 0, 0.55));
          }

          const avgZ = (pr0.z + pr1.z + pr2.z + pr3.z) * 0.25;
          drawList.push({
            z: avgZ,
            pts: [pr0, pr1, pr2, pr3],
            fill: rgbStr(col, revealAlpha),
            stroke: rgbStr(col, revealAlpha * 0.45),
            lineWidth: 0.6,
          });
        }
      }
    }

    // 1. Plump, bulbous pale stipe (pie del boletus)
    const stipeProfile = [
      [0.0, 0.14, -0.15],
      [0.08, 0.21, -0.05],
      [0.19, 0.22, 0.05],
      [0.31, 0.17, 0.08],
      [0.42, 0.145, 0.02],
      [0.50, 0.155, -0.12],
    ];
    addLatheSection(stipeProfile, [202, 184, 152], [246, 238, 220], 0.12);

    // 2. Spongy cream-olive pore layer under the cap (himenio)
    const poreProfile = [
      [0.48, 0.15, -0.1],
      [0.455, 0.29, 0.05],
      [0.47, 0.39, 0.12],
    ];
    addLatheSection(poreProfile, [176, 172, 126], [232, 224, 184], 0.05);

    // 3. Pale cream rim edge of Boletus edulis cap
    const rimProfile = [
      [0.47, 0.39, 0.1],
      [0.505, 0.415, 0.18],
    ];
    addLatheSection(rimProfile, [196, 168, 132], [238, 222, 198], 0.1);

    // 4. Glossy chestnut-brown domed cap (sombrero)
    const capProfile = [
      [0.505, 0.415, -0.05],
      [0.585, 0.39, 0.04],
      [0.675, 0.32, 0.12],
      [0.745, 0.21, 0.18],
      [0.782, 0.09, 0.22],
      [0.794, 0.01, 0.24],
    ];
    addLatheSection(capProfile, [94, 50, 29], [176, 102, 58], 0.55);
  }

  // Push stylized 3D tree faces into depth-sorted drawList
  function pushTreeFaces(drawList, cam, tree, fadeAlpha) {
    if (fadeAlpha <= 0.02) return;
    const tx = tree.x;
    const ty = tree.y - 0.05;
    const tz = tree.z;
    const s = tree.scale;

    // Quick frustum cull on tree center
    const centerProj = projectPoint(cam, [tx, ty + 0.9 * s, tz]);
    if (!centerProj) return;
    if (centerProj.x < -140 || centerProj.x > cam.width + 140) return;
    if (centerProj.z > 32) return;

    const fogT = smoothstep(10, 26, centerProj.z);

    // Trunk (2-sided vertical quad facing camera right vector)
    const trunkH = (tree.type === "pine" ? 0.85 : 0.72) * s;
    const trunkW = 0.085 * s;
    const rx = cam.right[0] * trunkW;
    const rz = cam.right[2] * trunkW;
    const t0 = projectPoint(cam, [tx - rx, ty, tz - rz]);
    const t1 = projectPoint(cam, [tx + rx, ty, tz + rz]);
    const t2 = projectPoint(cam, [tx + rx * 0.65, ty + trunkH, tz + rz * 0.65]);
    const t3 = projectPoint(cam, [tx - rx * 0.65, ty + trunkH, tz - rz * 0.65]);
    if (t0 && t1 && t2 && t3) {
      const trunkBase = tree.type === "pine" ? [118, 78, 56] : [86, 68, 54];
      const trunkCol = mixRgb(trunkBase, FOG_COLOR, fogT * 0.75);
      drawList.push({
        z: (t0.z + t1.z + t2.z + t3.z) * 0.25,
        pts: [t0, t1, t2, t3],
        fill: rgbStr(trunkCol, fadeAlpha),
      });
    }

    if (tree.type === "pine") {
      // 3-tier faceted Scots pine pyramid
      const tiers = [
        { y0: 0.56 * s, y1: 1.32 * s, r: 0.56 * s, cDark: [44, 72, 54], cLit: [82, 114, 84] },
        { y0: 1.02 * s, y1: 1.72 * s, r: 0.43 * s, cDark: [50, 82, 60], cLit: [94, 126, 92] },
        { y0: 1.44 * s, y1: 2.08 * s, r: 0.28 * s, cDark: [58, 92, 66], cLit: [110, 140, 102] },
      ];
      const sides = 5;
      for (let ti = 0; ti < tiers.length; ti++) {
        const tier = tiers[ti];
        const apexW = [tx, ty + tier.y1, tz];
        const apexP = projectPoint(cam, apexW);
        if (!apexP) continue;
        for (let si = 0; si < sides; si++) {
          const a0 = tree.rot + (si / sides) * Math.PI * 2;
          const a1 = tree.rot + ((si + 1) / sides) * Math.PI * 2;
          const am = (a0 + a1) * 0.5;
          const b0 = projectPoint(cam, [tx + Math.cos(a0) * tier.r, ty + tier.y0, tz + Math.sin(a0) * tier.r]);
          const b1 = projectPoint(cam, [tx + Math.cos(a1) * tier.r, ty + tier.y0, tz + Math.sin(a1) * tier.r]);
          if (!b0 || !b1) continue;

          const n = norm3([Math.cos(am), 0.42, Math.sin(am)]);
          const ndl = clamp(dot3(n, SUN_DIR), 0, 1);
          let col = mixRgb(tier.cDark, tier.cLit, ndl);
          col = [
            clamp(col[0] + tree.tint, 20, 240),
            clamp(col[1] + tree.tint, 20, 240),
            clamp(col[2] + tree.tint * 0.5, 20, 240),
          ];
          col = mixRgb(col, FOG_COLOR, fogT * 0.72);
          drawList.push({
            z: (apexP.z + b0.z + b1.z) / 3,
            pts: [apexP, b0, b1],
            fill: rgbStr(col, fadeAlpha),
            stroke: rgbStr(col, fadeAlpha * 0.35),
            lineWidth: 0.5,
          });
        }
      }
    } else {
      // Pyrenean oak: warm autumn-olive & ochre faceted crown clusters
      const puffs = [
        { dx: 0, dy: 1.05 * s, dz: 0, r: 0.52 * s, col: [116, 118, 72] },
        { dx: 0.24 * s, dy: 0.94 * s, dz: 0.16 * s, r: 0.38 * s, col: [164, 124, 70] },
        { dx: -0.22 * s, dy: 0.98 * s, dz: -0.14 * s, r: 0.36 * s, col: [98, 108, 66] },
      ];
      for (let pi = 0; pi < puffs.length; pi++) {
        const pf = puffs[pi];
        const cp = projectPoint(cam, [tx + pf.dx, ty + pf.dy, tz + pf.dz]);
        if (!cp) continue;
        const screenR = pf.r * cp.scale;
        if (screenR < 1.5) continue;
        const col = mixRgb(pf.col, FOG_COLOR, fogT * 0.72);
        const hi = mixRgb(col, [238, 224, 186], 0.26);
        drawList.push({
          z: cp.z,
          circle: true,
          x: cp.x,
          y: cp.y,
          r: screenR,
          fill: rgbStr(col, fadeAlpha),
          hiFill: rgbStr(hi, fadeAlpha * 0.7),
        });
      }
    }
  }

  // =========================================================================
  // 5-Axis SVG Star Graph (Radar Chart) Renderer
  // =========================================================================
  function buildRadarSvg(svgEl, values, strokeColor, fillColor, animFactor) {
    if (!svgEl) return;
    const cx = 100;
    const cy = 94;
    const maxR = 46;
    const count = RADAR_AXES.length;

    function pt(idx, radius) {
      const angle = -Math.PI / 2 + (idx * Math.PI * 2) / count;
      return [cx + Math.cos(angle) * radius, cy + Math.sin(angle) * radius];
    }

    // Concentric pentagon rings (33%, 66%, 100%)
    const rings = [0.33, 0.66, 1.0];
    let html = "";
    for (let ri = 0; ri < rings.length; ri++) {
      const r = maxR * rings[ri];
      const coords = [];
      for (let i = 0; i < count; i++) {
        const p = pt(i, r);
        coords.push(p[0].toFixed(1) + "," + p[1].toFixed(1));
      }
      html +=
        '<polygon points="' +
        coords.join(" ") +
        '" fill="none" stroke="#E5E1D6" stroke-width="' +
        (ri === 2 ? "1.2" : "0.9") +
        '" />';
    }

    // Axis spokes + crisp Spanish labels
    for (let i = 0; i < count; i++) {
      const outer = pt(i, maxR);
      html +=
        '<line x1="' +
        cx +
        '" y1="' +
        cy +
        '" x2="' +
        outer[0].toFixed(1) +
        '" y2="' +
        outer[1].toFixed(1) +
        '" stroke="#E5E1D6" stroke-width="0.9" />';

      const lbl = pt(i, maxR + 13);
      const anchor = Math.abs(lbl[0] - cx) < 8 ? "middle" : lbl[0] > cx ? "start" : "end";
      const dy = lbl[1] < cy - 30 ? "-2" : lbl[1] > cy + 30 ? "8" : "3";
      html +=
        '<text x="' +
        lbl[0].toFixed(1) +
        '" y="' +
        (lbl[1] + parseFloat(dy)).toFixed(1) +
        '" text-anchor="' +
        anchor +
        '" font-family="Inter, sans-serif" font-size="8.8" font-weight="500" fill="#4A4843">' +
        RADAR_AXES[i].label +
        "</text>";
    }

    // Animated data polygon
    const dataCoords = [];
    const dots = [];
    const k = clamp(animFactor, 0.08, 1);
    for (let i = 0; i < count; i++) {
      const val = clamp(values[RADAR_AXES[i].key] || 0, 0, 100) / 100;
      const p = pt(i, maxR * val * k);
      dataCoords.push(p[0].toFixed(1) + "," + p[1].toFixed(1));
      dots.push(p);
    }

    html +=
      '<polygon points="' +
      dataCoords.join(" ") +
      '" fill="' +
      fillColor +
      '" stroke="' +
      strokeColor +
      '" stroke-width="2" stroke-linejoin="round" />';

    for (let i = 0; i < dots.length; i++) {
      html +=
        '<circle cx="' +
        dots[i][0].toFixed(1) +
        '" cy="' +
        dots[i][1].toFixed(1) +
        '" r="3" fill="' +
        strokeColor +
        '" stroke="#FFFFFF" stroke-width="1.2" />';
    }

    svgEl.innerHTML = html;
  }

  // =========================================================================
  // Camera Choreography across the 3 Scroll Transitions
  // =========================================================================
  function getCameraState(t, timeSec, parallaxX, parallaxY, boletusOrigin) {
    const bx = boletusOrigin[0];
    const by = boletusOrigin[1];
    const bz = boletusOrigin[2];

    // Gentle living camera sway
    const swayX = Math.sin(timeSec * 0.45) * 0.22 + parallaxX * 0.45;
    const swayY = Math.cos(timeSec * 0.35) * 0.09 + parallaxY * 0.22;

    // Keyframe 0 (t = 0.00): Wide editorial panorama of the whole mountain forest
    const k0Pos = [0.6 + swayX, 7.2 + swayY, 13.8];
    const k0Tar = [0.0, 0.65, -0.6];
    const k0Fov = 46;

    // Keyframe 1 (t = 0.34): Gliding closer over the valley toward the two slopes
    const k1Pos = [0.65 + swayX * 0.85, 5.65 + swayY * 0.85, 11.2];
    const k1Tar = [0.1, -0.85, -0.45];
    const k1Fov = 44;

    // Keyframe 2 (t = 0.62): Framing BOTH Zona A (left) and Zona B (right) cleanly in upper open band above cards
    const k2Pos = [0.45 + swayX * 0.65, 5.15 + swayY * 0.65, 10.4];
    const k2Tar = [0.1, -1.35, -0.45];
    const k2Fov = 43;

    // Keyframe 3 (t = 1.00): Macro forest-floor reveal right beside the 3D Boletus in Zona A
    // Slight offset so the boletus sits cleanly around center-right, clear of the bottom-left caption
    const orbit = Math.sin(timeSec * 0.5) * 0.16 + parallaxX * 0.18;
    const k3Pos = [bx + 0.56 + orbit, by + 0.62 + parallaxY * 0.08, bz + 1.38];
    const k3Tar = [bx - 0.16, by + 0.28, bz - 0.05];
    const k3Fov = 38;

    let pos, tar, fov;
    if (t <= 0.34) {
      const u = easeInOutCubic(t / 0.34);
      pos = [lerp(k0Pos[0], k1Pos[0], u), lerp(k0Pos[1], k1Pos[1], u), lerp(k0Pos[2], k1Pos[2], u)];
      tar = [lerp(k0Tar[0], k1Tar[0], u), lerp(k0Tar[1], k1Tar[1], u), lerp(k0Tar[2], k1Tar[2], u)];
      fov = lerp(k0Fov, k1Fov, u);
    } else if (t <= 0.66) {
      const u = easeInOutCubic((t - 0.34) / 0.32);
      pos = [lerp(k1Pos[0], k2Pos[0], u), lerp(k1Pos[1], k2Pos[1], u), lerp(k1Pos[2], k2Pos[2], u)];
      tar = [lerp(k1Tar[0], k2Tar[0], u), lerp(k1Tar[1], k2Tar[1], u), lerp(k1Tar[2], k2Tar[2], u)];
      fov = lerp(k1Fov, k2Fov, u);
    } else {
      const u = easeInOutCubic((t - 0.66) / 0.34);
      // Smooth arcing descent down into the pine clearing
      const arcY = Math.sin(u * Math.PI) * 0.45;
      pos = [
        lerp(k2Pos[0], k3Pos[0], u),
        lerp(k2Pos[1], k3Pos[1], u) + arcY,
        lerp(k2Pos[2], k3Pos[2], u),
      ];
      tar = [lerp(k2Tar[0], k3Tar[0], u), lerp(k2Tar[1], k3Tar[1], u), lerp(k2Tar[2], k3Tar[2], u)];
      fov = lerp(k2Fov, k3Fov, u);
    }

    return { pos: pos, target: tar, fov: fov };
  }

  // =========================================================================
  // Main Canvas Renderer
  // =========================================================================
  function renderFrame(ctx, width, height, scene, t, timeSec, parallaxX, parallaxY) {
    // 1. Editorial warm sunlit sky & distant Sierra silhouettes
    const skyGrad = ctx.createLinearGradient(0, 0, 0, height);
    const floorBlend = smoothstep(0.7, 0.98, t);
    skyGrad.addColorStop(0, floorBlend > 0.5 ? "#ECE8DC" : "#F6F2E7");
    skyGrad.addColorStop(0.48, "#EDE7D8");
    skyGrad.addColorStop(1, "#DCE2D4");
    ctx.fillStyle = skyGrad;
    ctx.fillRect(0, 0, width, height);

    // Soft warm sun glow in upper right
    const sunX = width * lerp(0.76, 0.68, t);
    const sunY = height * lerp(0.18, 0.14, t);
    const sunRad = Math.max(width, height) * 0.42;
    const sunGrad = ctx.createRadialGradient(sunX, sunY, 8, sunX, sunY, sunRad);
    sunGrad.addColorStop(0, "rgba(255, 245, 224, 0.72)");
    sunGrad.addColorStop(0.45, "rgba(246, 232, 204, 0.25)");
    sunGrad.addColorStop(1, "rgba(246, 232, 204, 0)");
    ctx.fillStyle = sunGrad;
    ctx.fillRect(0, 0, width, height);

    // Distant hazy Guadarrama mountain ridge silhouettes (fades out as we dive to floor)
    const ridgeAlpha = (1 - smoothstep(0.72, 0.95, t)) * 0.65;
    if (ridgeAlpha > 0.02) {
      ctx.save();
      ctx.fillStyle = "rgba(176, 186, 174, " + (ridgeAlpha * 0.55).toFixed(3) + ")";
      ctx.beginPath();
      const baseH = height * (0.44 - t * 0.08);
      ctx.moveTo(0, height);
      ctx.lineTo(0, baseH);
      ctx.quadraticCurveTo(width * 0.18, baseH - 46, width * 0.36, baseH - 12);
      ctx.quadraticCurveTo(width * 0.56, baseH - 58, width * 0.74, baseH - 22);
      ctx.quadraticCurveTo(width * 0.88, baseH - 44, width, baseH - 14);
      ctx.lineTo(width, height);
      ctx.closePath();
      ctx.fill();
      ctx.restore();
    }

    // 2. Build 3D Camera
    const camState = getCameraState(t, timeSec, parallaxX, parallaxY, scene.boletusOrigin);
    const cam = buildCamera(camState.pos, camState.target, camState.fov, width, height);

    // 3. Collect all 3D geometry into depth-sorted drawList
    const drawList = [];

    // 3a. Terrain faces
    for (let i = 0; i < scene.terrainFaces.length; i++) {
      const f = scene.terrainFaces[i];
      const p0 = projectPoint(cam, f.pts[0]);
      const p1 = projectPoint(cam, f.pts[1]);
      const p2 = projectPoint(cam, f.pts[2]);
      const p3 = projectPoint(cam, f.pts[3]);
      if (!p0 || !p1 || !p2 || !p3) continue;

      // Coarse off-screen check
      if (
        Math.max(p0.x, p1.x, p2.x, p3.x) < -20 ||
        Math.min(p0.x, p1.x, p2.x, p3.x) > width + 20 ||
        Math.max(p0.y, p1.y, p2.y, p3.y) < -20 ||
        Math.min(p0.y, p1.y, p2.y, p3.y) > height + 20
      ) {
        continue;
      }

      const avgZ = (p0.z + p1.z + p2.z + p3.z) * 0.25;
      const fogT = smoothstep(12, 27, avgZ);
      const col = mixRgb(f.color, FOG_COLOR, fogT * 0.78);
      drawList.push({
        z: avgZ + 0.12, // Slight bias so ground details sit cleanly on top
        pts: [p0, p1, p2, p3],
        fill: rgbStr(col, 1),
        stroke: rgbStr(mixRgb(col, [250, 249, 245], 0.12), 0.45),
        lineWidth: 0.65,
      });
    }

    // 3b. Trees (fade trees that get extremely close to the macro camera in Step 3)
    for (let i = 0; i < scene.trees.length; i++) {
      const tr = scene.trees[i];
      const dCam = Math.hypot(tr.x - cam.pos[0], tr.z - cam.pos[2]);
      const closeFade = smoothstep(0.85, 2.0, dCam);
      pushTreeFaces(drawList, cam, tr, closeFade);
    }

    // 3c. Step 3 Mossy Forest Floor & Hero 3D Boletus Mushroom
    const boletusReveal = smoothstep(0.68, 0.9, t);
    if (boletusReveal > 0.01) {
      // Moss cushions
      for (let i = 0; i < scene.mossMounds.length; i++) {
        const m = scene.mossMounds[i];
        const mp = projectPoint(cam, [m.x, m.y + 0.02, m.z]);
        if (!mp) continue;
        drawList.push({
          z: mp.z + 0.05,
          ellipse: true,
          x: mp.x,
          y: mp.y,
          rx: m.rx * mp.scale,
          ry: m.ry * mp.scale * 1.45,
          fill: rgbStr(m.color, boletusReveal * 0.92),
          hiFill: rgbStr(mixRgb(m.color, [176, 198, 138], 0.35), boletusReveal * 0.55),
        });
      }

      // Pine needles on the forest floor
      for (let i = 0; i < scene.needles.length; i++) {
        const nd = scene.needles[i];
        const a = projectPoint(cam, nd.p1);
        const b = projectPoint(cam, nd.p2);
        if (!a || !b) continue;
        drawList.push({
          z: (a.z + b.z) * 0.5 + 0.02,
          line: true,
          x1: a.x,
          y1: a.y,
          x2: b.x,
          y2: b.y,
          stroke: rgbStr(nd.color, boletusReveal * 0.85),
          lineWidth: Math.max(1, 0.012 * a.scale),
        });
      }

      // Soft contact shadow beneath the hero Boletus
      const bo = scene.boletusOrigin;
      const shP = projectPoint(cam, [bo[0], bo[1] + 0.015, bo[2]]);
      if (shP) {
        drawList.push({
          z: shP.z + 0.03,
          ellipse: true,
          x: shP.x,
          y: shP.y + 0.02 * shP.scale,
          rx: 0.28 * shP.scale,
          ry: 0.1 * shP.scale,
          fill: "rgba(30, 44, 32, " + (boletusReveal * 0.36).toFixed(3) + ")",
        });
      }

      // Hero Boletus edulis
      pushBoletusFaces(drawList, cam, [bo[0], bo[1] + 0.02, bo[2]], 0.62, boletusReveal, 0.05, -0.04);

      // Companion smaller young boletus nestled beside it
      const babyReveal = smoothstep(0.75, 0.95, t);
      if (babyReveal > 0.01) {
        const babyOrigin = [bo[0] - 0.3, terrainHeight(bo[0] - 0.3, bo[2] + 0.16) + 0.02, bo[2] + 0.16];
        pushBoletusFaces(drawList, cam, babyOrigin, 0.33, babyReveal, -0.14, 0.08);
      }
    }

    // 4. Painter's Algorithm: sort back-to-front (largest view Z first)
    drawList.sort(function (a, b) {
      return b.z - a.z;
    });

    for (let i = 0; i < drawList.length; i++) {
      const item = drawList[i];
      if (item.circle) {
        ctx.beginPath();
        ctx.arc(item.x, item.y, item.r, 0, Math.PI * 2);
        ctx.fillStyle = item.fill;
        ctx.fill();
        if (item.hiFill) {
          ctx.beginPath();
          ctx.arc(item.x + item.r * 0.22, item.y - item.r * 0.22, item.r * 0.56, 0, Math.PI * 2);
          ctx.fillStyle = item.hiFill;
          ctx.fill();
        }
      } else if (item.ellipse) {
        ctx.beginPath();
        ctx.ellipse(item.x, item.y, Math.max(1, item.rx), Math.max(1, item.ry), 0, 0, Math.PI * 2);
        ctx.fillStyle = item.fill;
        ctx.fill();
        if (item.hiFill) {
          ctx.beginPath();
          ctx.ellipse(
            item.x + item.rx * 0.14,
            item.y - item.ry * 0.16,
            Math.max(1, item.rx * 0.55),
            Math.max(1, item.ry * 0.5),
            0,
            0,
            Math.PI * 2
          );
          ctx.fillStyle = item.hiFill;
          ctx.fill();
        }
      } else if (item.line) {
        ctx.beginPath();
        ctx.moveTo(item.x1, item.y1);
        ctx.lineTo(item.x2, item.y2);
        ctx.strokeStyle = item.stroke;
        ctx.lineWidth = item.lineWidth;
        ctx.lineCap = "round";
        ctx.stroke();
      } else if (item.pts) {
        ctx.beginPath();
        ctx.moveTo(item.pts[0].x, item.pts[0].y);
        for (let k = 1; k < item.pts.length; k++) {
          ctx.lineTo(item.pts[k].x, item.pts[k].y);
        }
        ctx.closePath();
        ctx.fillStyle = item.fill;
        ctx.fill();
        if (item.stroke) {
          ctx.strokeStyle = item.stroke;
          ctx.lineWidth = item.lineWidth || 0.6;
          ctx.stroke();
        }
      }
    }

    // 5. Transition 2: 3D Ground Rings & Projected Pin Badges for Zona A & Zona B
    const markersAlpha = smoothstep(0.26, 0.4, t) * (1 - smoothstep(0.68, 0.8, t));
    if (markersAlpha > 0.02) {
      drawCandidateBeacon(
        ctx,
        cam,
        [SPOTS.north.worldX, scene.spotAY + 0.06, SPOTS.north.worldZ],
        "Zona A · Ladera Norte",
        SPOTS.north.score + "/100",
        "#3B5B46",
        "#C96442",
        markersAlpha,
        timeSec,
        true
      );
      drawCandidateBeacon(
        ctx,
        cam,
        [SPOTS.south.worldX, scene.spotBY + 0.06, SPOTS.south.worldZ],
        "Zona B · Ladera Sur",
        SPOTS.south.score + "/100",
        "#7A766E",
        "#B59B78",
        markersAlpha,
        timeSec + 1.4,
        false
      );
    }

    // 6. Transition 3: Dappled warm sunbeam & floating forest motes
    if (boletusReveal > 0.05) {
      ctx.save();
      const beamX = width * 0.58;
      const beamGrad = ctx.createLinearGradient(beamX + 110, 0, beamX - 80, height * 0.9);
      beamGrad.addColorStop(0, "rgba(255, 245, 218, " + (boletusReveal * 0.24).toFixed(3) + ")");
      beamGrad.addColorStop(0.6, "rgba(255, 242, 210, " + (boletusReveal * 0.1).toFixed(3) + ")");
      beamGrad.addColorStop(1, "rgba(255, 242, 210, 0)");
      ctx.fillStyle = beamGrad;
      ctx.beginPath();
      ctx.moveTo(beamX + 20, 0);
      ctx.lineTo(beamX + 185, 0);
      ctx.lineTo(beamX + 40, height);
      ctx.lineTo(beamX - 160, height);
      ctx.closePath();
      ctx.fill();

      // Drifting sunlit motes
      for (let i = 0; i < scene.motes.length; i++) {
        const m = scene.motes[i];
        const mx = m.x + Math.sin(timeSec * m.speed + m.phase) * 0.06;
        const my = m.y + Math.cos(timeSec * m.speed * 0.8 + m.phase) * 0.05;
        const mp = projectPoint(cam, [mx, my, m.z]);
        if (!mp) continue;
        const pulse = 0.45 + 0.55 * Math.sin(timeSec * 1.8 + m.phase);
        ctx.beginPath();
        ctx.arc(mp.x, mp.y, m.size, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(255, 247, 224, " + (boletusReveal * pulse * 0.65).toFixed(3) + ")";
        ctx.fill();
      }
      ctx.restore();
    }
  }

  function drawCandidateBeacon(ctx, cam, worldPos, label, scoreText, primaryHex, ringHex, alpha, timeSec, isWinner) {
    // Draw 3D ground circle projected onto terrain plane
    const segs = 28;
    const baseR = isWinner ? 0.95 : 0.82;
    const pulse = (timeSec * 0.55) % 1;
    const pulseR = baseR * (0.7 + pulse * 0.9);

    function strokeGroundRing(radius, strokeStyle, lineW) {
      ctx.beginPath();
      let started = false;
      for (let i = 0; i <= segs; i++) {
        const a = (i / segs) * Math.PI * 2;
        const wx = worldPos[0] + Math.cos(a) * radius;
        const wz = worldPos[2] + Math.sin(a) * radius;
        const wy = terrainHeight(wx, wz) + 0.07;
        const p = projectPoint(cam, [wx, wy, wz]);
        if (!p) continue;
        if (!started) {
          ctx.moveTo(p.x, p.y);
          started = true;
        } else {
          ctx.lineTo(p.x, p.y);
        }
      }
      ctx.strokeStyle = strokeStyle;
      ctx.lineWidth = lineW;
      ctx.stroke();
    }

    ctx.save();
    ctx.globalAlpha = alpha;
    strokeGroundRing(baseR, primaryHex, isWinner ? 2.4 : 1.8);
    ctx.globalAlpha = alpha * (1 - pulse) * 0.75;
    strokeGroundRing(pulseR, ringHex, 1.8);

    // Floating editorial pin tether + pill label
    const groundP = projectPoint(cam, worldPos);
    const pinTop = projectPoint(cam, [worldPos[0], worldPos[1] + 1.45, worldPos[2]]);
    if (groundP && pinTop) {
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ctx.moveTo(groundP.x, groundP.y);
      ctx.lineTo(pinTop.x, pinTop.y);
      ctx.strokeStyle = primaryHex;
      ctx.lineWidth = 1.5;
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(groundP.x, groundP.y, 4.2, 0, Math.PI * 2);
      ctx.fillStyle = primaryHex;
      ctx.fill();
      ctx.strokeStyle = "#FAF9F5";
      ctx.lineWidth = 1.5;
      ctx.stroke();

      // Pill background
      ctx.font = '600 11.5px "Inter", -apple-system, sans-serif';
      const fullText = label + " · " + scoreText;
      const tw = ctx.measureText(fullText).width;
      const pw = tw + 20;
      const ph = 26;
      const px = clamp(pinTop.x - pw * 0.5, 12, cam.width - pw - 12);
      const py = clamp(pinTop.y - ph - 4, 12, cam.height - ph - 12);

      roundRect(ctx, px, py, pw, ph, 13);
      ctx.fillStyle = isWinner ? "rgba(59, 91, 70, 0.94)" : "rgba(250, 249, 245, 0.94)";
      ctx.fill();
      ctx.strokeStyle = isWinner ? "rgba(250, 249, 245, 0.55)" : "rgba(122, 118, 110, 0.45)";
      ctx.lineWidth = 1;
      ctx.stroke();

      ctx.fillStyle = isWinner ? "#FAF9F5" : "#191918";
      ctx.textBaseline = "middle";
      ctx.fillText(fullText, px + 10, py + ph * 0.5 + 0.5);
    }
    ctx.restore();
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  // =========================================================================
  // Controller & Scroll Orchestration
  // =========================================================================
  function initForestScroll() {
    const track = document.getElementById("forestStoryTrack");
    const canvas = document.getElementById("forestStoryCanvas");
    if (!track || !canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const pillBtns = Array.from(document.querySelectorAll(".forest-step-pill"));
    const progressFill = document.getElementById("forestProgressFill");
    const stageBadgeText = document.getElementById("forestStageBadgeText");
    const captionKicker = document.getElementById("forestCaptionKicker");
    const captionTitle = document.getElementById("forestCaptionTitle");
    const captionBody = document.getElementById("forestCaptionBody");
    const captionCta = document.getElementById("forestCaptionCta");
    const radarPanel = document.getElementById("forestRadarPanel");
    const radarNorthSvg = document.getElementById("forestRadarNorth");
    const radarSouthSvg = document.getElementById("forestRadarSouth");
    const boletusBadge = document.getElementById("forestBoletusBadge");

    const scene = buildSceneData();
    const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const prevBtns = [
      document.getElementById("forestPrevBtn"),
      document.getElementById("forestStagePrev"),
    ].filter(Boolean);
    const nextBtns = [
      document.getElementById("forestNextBtn"),
      document.getElementById("forestStageNext"),
    ].filter(Boolean);
    const stepCounterEl = document.getElementById("forestStepCounter");

    let width = 800;
    let height = 520;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);

    let selectedStepIdx = 0;
    let targetT = STEPS[0].targetT;
    let currentT = STEPS[0].targetT;
    let activeStepIdx = -1;
    let lastRadarAnim = -1;
    let isVisible = true;
    let rafId = null;
    let parallaxX = 0;
    let parallaxY = 0;
    let targetParallaxX = 0;
    let targetParallaxY = 0;

    function resize() {
      const rect = canvas.parentElement.getBoundingClientRect();
      width = Math.max(280, Math.round(rect.width));
      height = Math.max(240, Math.round(rect.height));
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function updateNavState(stepIdx) {
      if (stepCounterEl) {
        stepCounterEl.textContent = (stepIdx + 1) + " / " + STEPS.length;
      }
      prevBtns.forEach(function (btn) {
        btn.disabled = stepIdx <= 0;
      });
      nextBtns.forEach(function (btn) {
        btn.disabled = stepIdx >= STEPS.length - 1;
      });
    }

    function goToStep(idx) {
      const clamped = clamp(idx, 0, STEPS.length - 1);
      selectedStepIdx = clamped;
      targetT = STEPS[clamped].targetT;
      if (reducedMotion) {
        currentT = targetT;
      }
      updateNavState(clamped);
      updateUiForProgress(currentT);
      startLoop();
    }

    function updateUiForProgress(t) {
      if (progressFill) {
        progressFill.style.width = (clamp(t, 0, 1) * 100).toFixed(1) + "%";
      }

      const stepIdx = t < 0.34 ? 0 : t < 0.7 ? 1 : 2;
      if (stepIdx !== activeStepIdx) {
        activeStepIdx = stepIdx;
        const step = STEPS[stepIdx];
        if (captionKicker) captionKicker.textContent = step.kicker;
        if (captionTitle) captionTitle.textContent = step.title;
        if (captionBody) captionBody.textContent = step.body;
        if (stageBadgeText) stageBadgeText.textContent = step.badge;
        if (captionCta) captionCta.classList.toggle("is-visible", stepIdx === 2);

        pillBtns.forEach(function (btn, idx) {
          const active = idx === stepIdx;
          btn.classList.toggle("is-active", active);
          btn.setAttribute("aria-pressed", active ? "true" : "false");
        });
      }

      // Show twin 5-axis star graph comparison during Transition 2
      const showRadar = stepIdx === 1;
      if (radarPanel) {
        radarPanel.classList.toggle("is-visible", showRadar);
      }
      if (showRadar) {
        const animFactor = reducedMotion ? 1 : smoothstep(0.32, 0.48, t);
        const quantized = Math.round(animFactor * 25) / 25;
        if (quantized !== lastRadarAnim) {
          lastRadarAnim = quantized;
          buildRadarSvg(
            radarNorthSvg,
            SPOTS.north.axes,
            "#3B5B46",
            "rgba(59, 91, 70, 0.24)",
            quantized
          );
          buildRadarSvg(
            radarSouthSvg,
            SPOTS.south.axes,
            "#C96442",
            "rgba(201, 100, 66, 0.18)",
            quantized
          );
        }
      }

      // Show Boletus discovery badge during Transition 3
      if (boletusBadge) {
        boletusBadge.classList.toggle("is-visible", t >= 0.78);
      }
    }

    // Clickable step pills & prev/next arrow buttons (no scroll hijacking)
    pillBtns.forEach(function (btn, idx) {
      btn.addEventListener("click", function () {
        goToStep(idx);
      });
    });

    prevBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        goToStep(selectedStepIdx - 1);
      });
    });

    nextBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        goToStep(selectedStepIdx + 1);
      });
    });

    track.addEventListener("keydown", function (ev) {
      if (ev.key === "ArrowLeft") {
        goToStep(selectedStepIdx - 1);
      } else if (ev.key === "ArrowRight") {
        goToStep(selectedStepIdx + 1);
      }
    });

    // Subtle pointer parallax on desktop stage
    const stageEl = canvas.parentElement;
    if (stageEl && !reducedMotion) {
      stageEl.addEventListener("pointermove", function (ev) {
        const r = stageEl.getBoundingClientRect();
        targetParallaxX = ((ev.clientX - r.left) / r.width - 0.5) * 2;
        targetParallaxY = ((ev.clientY - r.top) / r.height - 0.5) * 2;
      });
      stageEl.addEventListener("pointerleave", function () {
        targetParallaxX = 0;
        targetParallaxY = 0;
      });
    }

    function tick(nowMs) {
      if (!isVisible) {
        rafId = null;
        return;
      }
      const timeSec = reducedMotion ? 0 : nowMs * 0.001;
      const damp = reducedMotion ? 1 : 0.11;
      currentT += (targetT - currentT) * damp;
      parallaxX += (targetParallaxX - parallaxX) * 0.07;
      parallaxY += (targetParallaxY - parallaxY) * 0.07;

      updateUiForProgress(currentT);
      renderFrame(ctx, width, height, scene, currentT, timeSec, parallaxX, parallaxY);
      rafId = window.requestAnimationFrame(tick);
    }

    function startLoop() {
      if (!rafId && isVisible) {
        rafId = window.requestAnimationFrame(tick);
      }
    }

    // Initial render of radar SVGs so they are ready immediately
    buildRadarSvg(radarNorthSvg, SPOTS.north.axes, "#3B5B46", "rgba(59, 91, 70, 0.24)", 1);
    buildRadarSvg(radarSouthSvg, SPOTS.south.axes, "#C96442", "rgba(201, 100, 66, 0.18)", 1);

    resize();
    updateNavState(selectedStepIdx);
    currentT = targetT;
    updateUiForProgress(currentT);
    renderFrame(ctx, width, height, scene, currentT, 0, 0, 0);

    window.addEventListener("resize", function () {
      resize();
      renderFrame(ctx, width, height, scene, currentT, performance.now() * 0.001, parallaxX, parallaxY);
    });

    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver(
        function (entries) {
          isVisible = entries[0] && entries[0].isIntersecting;
          if (isVisible) {
            startLoop();
          }
        },
        { rootMargin: "120px 0px" }
      );
      io.observe(track);
    }

    startLoop();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initForestScroll);
  } else {
    initForestScroll();
  }
})();
