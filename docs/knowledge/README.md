# Base de Conocimiento Persistente de Boletaria (`docs/knowledge/`)

> **Propósito:** Este directorio es la memoria institucional y operativa viva de Boletaria hacia el lanzamiento **v1.0**. Toda investigación, decisión de producto, especificación técnica, modelo financiero, diseño y auditoría generada en sesiones de trabajo debe quedar registrada y actualizada aquí para que cualquier sesión o agente futuro continúe con contexto completo sin partir de cero.
>
> **Última actualización:** 2026-12-22

> **Para decidir cómo seguir, empieza por [`INFORME_PARA_DECIDIR.md`](INFORME_PARA_DECIDIR.md)** (diciembre de 2026): todas las pruebas, sus límites y las decisiones pendientes.

---

## Mapa de Dominios

| Dominio | Ruta | Documentos y Artefactos Clave | Estado |
|---|---|---|---|
| **1. Diseño y Figma** | `docs/knowledge/design/` | `DESIGN_SYSTEM.md`, `figma_tokens.json`, `FIGMA_HANDOFF.md`, `IMAGE_GENERATION_GUIDE.md` | Activo (v0.9 → v1.0) |
| **2. Cotos y Licencias** | `docs/knowledge/cotos/` + `data/cotos_registry/` | `ACTIVE_ZONES_LICENSES.md`, `INTERMEDIATION_FEASIBILITY.md`, `SPAIN_REGISTRY_ARCHITECTURE.md`, `schema.json`, `es_madrid.json`, `es_expansion_roadmap.json` | Activo (Madrid verificado + 10 CCAA) |
| **3. Recolector+ & Vision** | `docs/knowledge/recolector-plus/` + `src/boletus_madrid/recolector/` | `ARCHITECTURE.md`, `SYSTEM_PROMPTS.md`, `QUOTAS_AND_VISION_TIERING.md` + Piloto funcional en Studio | Piloto operativo en `dev` |
| **4. App Móvil (Beta)** | `docs/knowledge/mobile/` | `INFRASTRUCTURE_STUDY.md`, `BETA_ON_PHONE_PLAYBOOK.md`, `OFFLINE_AND_CV_SPEC.md` | Fase 0 PWA implementada en `dev` |
| **5. IA, IP, Sentinel-2 & CV** | `docs/knowledge/ai-ip/` | `IP_AUDIT_AND_PROTECTION.md`, `SENTINEL2_INTEGRATION_PLAN.md`, `CV_MODEL_EVALUATION.md`, `VISION_MODELO_BASE_INVESTIGACION.md`, `VISION_ENTRENAR_EN_MAC.md`, `APRENDIZAJE_COLABORATIVO.md`, `HALLAZGOS_FALSOS.md`, `../bocetos/PREGUNTA_DEL_LUNES.md` | Perímetro web/PDF blindado |
| **6. Economía y Mercado** | `docs/knowledge/economics/` | `MARKET_AND_VIABILITY.md`, `SEASONALITY_AND_UNIT_ECONOMICS.md`, `unit_economics_model.py`, `scenarios_summary.json`, **`REVISION_PLAN_ECONOMICO.md`** (diciembre de 2026: léelo primero) | Modelo 36m reproducible; supuestos por corregir |
| **7. Meteorología y Validación** | `docs/knowledge/meteo/` | `HONEST_VALIDATION.md`, `TESIS_MODELO.md`, `AFLUENCIA.md`, `AEMET_SIRVE.md`, `CINCO_ESTACIONES.md`, `PROPUESTA_BOLETACULO_2.md`, `MODELO_CONGELADO.md`, **`CAMBIOS_PARA_REVISAR.md`**, **`TAREAS_COLABORADOR.md`** + `scripts/run_honest_validation.py`, `scripts/run_external_validation.py` | Motor corregido, con 4 o 5 estaciones por comarca. En años empata con la lluvia. Modelo nuevo en paralelo, sin mostrar |
| **8. Ayuntamientos y cotos** | `docs/knowledge/institucional/` | `DOSIER_AYUNTAMIENTOS.md`, `.pdf` y `.docx` | Borrador; falta el contacto |

---

## Decisiones Transversales y Hallazgos Críticos (2026-12-12)

### 1. Propiedad Intelectual (IP) — Regla de Oro
- **Clasificación en 4 niveles** (`docs/knowledge/ai-ip/IP_AUDIT_AND_PROTECTION.md`): **Público** (web abierta + PDFs divulgativos), **Comercial**, **NDA** (`scripts/generate_papers.py --edition internal`) y **Secreto Industrial** (código/pesos/umbrales calibrados).
- Las 7 páginas de libre acceso (`landing`, `ayuda*`, `qa`) y los PDFs públicos (`web/docs/boletaria_paper_*.pdf`) han sido saneados para **no revelar** nombres de fuentes/proveedores primarios, ecuaciones exactas ni hiperparámetros calibrados. `tests/test_api.py` incluye aserciones negativas anti-fuga.
- **Pendiente para revisión consciente:** aplicar la tabla de 9 puntos de saneamiento sobre `web/negocio.html` documentada en `docs/knowledge/ai-ip/IP_AUDIT_AND_PROTECTION.md` §3.2.

### 2. Boletáculo® Vision v1.0 — Seguridad y Roadmap v1.1
- **Bloqueante de seguridad antes de abrir Vision a usuarios reales:** en `v1.0` persiste un error de falso comestible crítico (*Caloboletus calopus → Imleria badia*, safety gate `98,88 %` frente al **100 % obligatorio**). Ver análisis completo en `docs/knowledge/ai-ip/CV_MODEL_EVALUATION.md`.
- **Hallazgo de arquitectura:** `head-only (5×)` supera a `dual-l2sp` en Top-1 (`85,32 %`), Macro-F1 (`85,44 %`), ECE (`0,0267`) y **0,0 % de olvido** (frente a `36,67 %` de olvido en `dual-l2sp`).
- **Política comercial de Vision (`docs/knowledge/recolector-plus/QUOTAS_AND_VISION_TIERING.md` + `economics`):** la devolución básica de especie + % de fiabilidad + alerta de tóxicas **no bloquea ni consume cuota de chat** (freemium con rate-limit anti-abuso; coste marginal de ~324 €/año en GPU L4 serverless frente a +61 k€ de contribución potencial por conversión), mientras el acceso ilimitado y el análisis experto conversacional viven en planes de pago.

### 3. Viabilidad Económica y Estacionalidad
- **Corrección crítica detectada (`docs/knowledge/economics/MARKET_AND_VIABILITY.md`):** el plan anterior sobreestimaba el ARPU Pro neto por **2,94x** (asumía `84 €/año` sin descontar IVA 21 %, comisiones App Store/Stripe ni churn estacional de `2,43` meses en plan mensual).
- **Pricing recomendado (v1):** anclar Pro Mensual en `8,99 €/mes` (o sustituirlo por **Pase de Temporada 90d a `24,90 €`**), subir **Pro Anual a `44,90 €/año`** (con *Early-Bird* `39 €` en ago–sep) y **Pro+ Anual a `99 €/año`**. Esto reduce la necesidad de caja Seed en Base de `314 k€` a `257 k€` y multiplica por `5,3x` el OCF del Año 3.
- **Picos de tráfico (48 h en octubre):** con arquitectura elástica (Cloudflare R2 + MapLibre + GPU serverless + router Gemini Flash-Lite/Flash + caché comarcal 65 %), un pico de **50.000 usuarios activos** cuesta solo **371,68 €** (`0,0074 €/usuario`).

### 4. Recolector+ — Piloto Operativo en Studio
- Implementado en `src/boletus_madrid/recolector/` + `src/boletus_madrid/api/server.py` + `web/index.html` + `web/app.js` + `tests/test_recolector_plus.py`.
- Incluye botón **Recolector+** en Studio, CTA **"Generar informe Recolector+"** ligado al selector de fecha del calendario (`#targetDate`), caché sin doble descuento de cuota, guardrails de comestibilidad e IP, hook opcional a `GEMINI_API_KEY` y subida de foto a `/api/recolector/vision`.

### 5. Versión Móvil — Camino más rápido a Beta en tu teléfono
- **Fase 0 (IMPLEMENTADA en `dev`):** PWA instalable (`/manifest.webmanifest`, `/sw.js`, iconos PNG 180/192/512 en `web/images/icons/`, bottom-sheets responsive `<720px`, safe-area iOS y `capture="environment"` para cámara en Boletáculo Vision). Lista para abrir en el móvil por túnel HTTPS (`cloudflared` o `tailscale serve`).
- **Fase 1 (Semana 1–2):** Wrapper **Capacitor** (`mobile/`) aprovechando >85 % del visor 3D actual + instalación USB 7 días (0 €) o TestFlight (99 $/año) + paquetes offline `PMTiles` (~38,8 MB por comarca; ~132 MB las 4 comarcas de Madrid) + SQLCipher.

### 7. Dosieres PDF Exportados (`docs/knowledge/pdfs/`)
- Regenerables en cualquier momento con `python3 scripts/generate_knowledge_pdfs.py` (6 PDFs editoriales completos con 0 advertencias de glifos).

### 6. Cotos y Licencias — Registro España e Intermediación
- **Mapa legal corregido (2026-12-22):** la capa servida es `data/zones/*/legal.npz`, hecha solo con límites oficiales (`scripts/build_legal_layers.py`, `scripts/audit_legal_zones.py`). Antes el Hayedo de Montejo salía como permitido y 4.595 ha de cotos de Lozoya como prohibidas. Cubre las 8 comarcas. En Ávila, el monte Valle de Iruelas está cerrado por el incendio de 2026 y el modelo descuenta el bosque quemado en 2025 y 2026 (`fire.npz`, `scripts/build_fire_layers.py`): ardió el 55 % de la comarca de Gredos – El Tiemblo y el 33 % de la de Sierra Oeste. El árbol y el suelo de Soria, Segovia y Ávila, antes en buena parte inventados, vienen ahora de mapas oficiales (`forest.npz`, `scripts/build_forest_layers.py`); **las cifras publicadas de esas comarcas están por recalcular**. Ver `docs/knowledge/meteo/TAREAS_COLABORADOR.md` §0.
- **Bug de ingeniería detectado para próximo sprint:** en `src/boletus_madrid/model/engine.py`, `_resolve_permit_info` enlaza `alto_guadarrama` a `setaspedrizasanblas.es` (Manzanares/Soto), cuando Fuenfría/Cercedilla (PNSG) no vende pases individuales y las alternativas legales cercanas son Valsaín (`reservasparquesnacionales.es`) y El Espinar (`micocyl.es`).
- **Intermediación de licencias:** descartado scraping por riesgo legal/técnico; **viable vía convenio B2B/API** (Fundación Cesefor/Micocyl, Montes de Soria, pilotos municipales Rascafría/Miraflores/Lozoya) con **Stripe Connect**, *zero-retention* de DNI (criterio AEPD) y factura desglosada en suplido (0 % IVA) + gestión (21 % IVA).

---

## Backlog Priorizado de Próximas Sesiones

1. **[Seguridad CV — Crítico]** Migrar checkpoint de producción a `head-only (5×)` + calibración temperatura + detector OOD (`ViM`/`Energy`) + protocolo multi-foto hasta alcanzar **100 % en safety gate de tóxicas**.
2. **[Móvil — Quick Win]** Ejecutar Fase 0 de `docs/knowledge/mobile/BETA_ON_PHONE_PLAYBOOK.md` (PWA responsive + HTTPS) para probar Boletaria en el teléfono del fundador.
3. **[Cotos — Bugfix]** Corregir `_resolve_permit_info` para `alto_guadarrama` en `src/boletus_madrid/model/engine.py` usando `data/cotos_registry/es_madrid.json`.
4. **[IP — Comercial]** Revisar y aplicar la tabla de saneamiento de `web/negocio.html` (`IP_AUDIT_AND_PROTECTION.md` §3.2) y actualizar sus cifras con el nuevo modelo financiero `docs/knowledge/economics/scenarios_summary.json`.
5. **[IA — Satélite]** Lanzar experimento piloto Fase 1 de Sentinel-2 (CDSE STAC + `dNBR`/`z-NDMI`) bajo criterio Go/No-Go en `run_ablation_study.py`.
6. **[Diseño — v1.0]** Importar `docs/knowledge/design/figma_tokens.json` en Figma y corregir los ratios de contraste WCAG señalados para `--muted` y `--accent` sobre crema.

---

## Protocolo de Persistencia para Futuras Sesiones

Cuando cualquier agente o sesión realice cambios relevantes en producto, diseño, IA, cotos, móvil o negocio:
1. **Leer primero** el documento correspondiente en `docs/knowledge/<dominio>/` antes de proponer o cambiar nada.
2. **Actualizar en la misma sesión** el archivo de dominio afectado (y este `README.md` si cambia una decisión transversal o se cierra un ítem del backlog).
3. **Nunca** subir pesos binarios `.pt/.pth/.ckpt` (>100 MB, ya bloqueados en `.gitignore`) ni exponer secretos industriales en páginas públicas o `--edition public`.
4. **Verificar siempre** `PYTHONPATH=src python3 -m pytest -q` antes de commitear en `dev`.
