# Base de Conocimiento Persistente de Boletaria (`docs/knowledge/`)

> **Propósito:** Este directorio es la memoria institucional y operativa viva de Boletaria hacia el lanzamiento **v1.0**. Toda investigación, decisión de producto, especificación técnica, modelo financiero, diseño y auditoría generada en sesiones de trabajo debe quedar registrada y actualizada aquí para que cualquier sesión o agente futuro continúe con contexto completo sin partir de cero.
>
> **Última actualización:** 2027-01-01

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
| **6. Economía y Mercado** | `docs/knowledge/economics/`, `docs/knowledge/pdfs/` | **`Boletaria_06_Plan_de_Negocio.pdf`** (el plan, 2027-01-01), **`PLAN_NUMEROS.xlsx`** (las cuentas: cambia las celdas amarillas), `PLAN_PERSONAL.md` (lo que no va en el PDF), `REVISION_PLAN_ECONOMICO.md` y `anexos_2026-12/` (de dónde salen). Anteriores a la revisión: `MARKET_AND_VIABILITY.md`, `SEASONALITY_AND_UNIT_ECONOMICS.md`, `unit_economics_model.py` | Al día |
| **7. Meteorología y Validación** | `docs/knowledge/meteo/` | `HONEST_VALIDATION.md`, `TESIS_MODELO.md`, `AFLUENCIA.md`, `AEMET_SIRVE.md`, `CINCO_ESTACIONES.md`, `PROPUESTA_BOLETACULO_2.md`, `MODELO_CONGELADO.md`, `SIN_INATURALIST.md`, **`CAMBIOS_PARA_REVISAR.md`**, **`TAREAS_COLABORADOR.md`** + `scripts/run_honest_validation.py`, `scripts/run_external_validation.py` | Motor corregido, con 4 o 5 estaciones por comarca. En años empata con la lluvia; desde el 31-12-2026 `shadow_v1` aporta la mitad de la fecha en los 4 boletus (`when_blend v2`, ver `7f`) |
| **0. Cambios y motivos** | `docs/knowledge/` | `CAMBIOS_Y_MOTIVOS.md` | Vivo: qué se cambia en la rama, por qué y qué se propone |
| **0b. Dosier técnico** | `web/docs/`, `scripts/dossier/` | **`boletaria_dosier_tecnologia.pdf`**, `generate_dossier.py` | Todos los estudios con su resultado vigente, en un solo PDF (2027-01-01). Al cerrar un estudio nuevo, añadirlo a `scripts/dossier/estudios.py` y volver a generar |
| **7g. Revisión del motor** | `docs/knowledge/meteo/` | **`REVISION_MOTOR.md`**, **`ESTACIONES_Y_PLUVIOMETROS.md`** | Qué se revisó del tiempo, los modelos, las fotos y los hallazgos, más auditoría de estaciones AEMET y recogida en sombra de pluviómetros SAIH Duero (2027-01-01) |
| **7f. Mezcla de los boletus** | `docs/knowledge/meteo/` | `MEZCLA_BOLETUS.md` | La fecha de los cuatro boletus: mitad fórmula, mitad modelo congelado (2026-12-31) |
| **7e. Citas y catálogo unificado** | `docs/knowledge/meteo/`, `data/training/` | `EXAMEN_CITAS_ANTIGUAS.md`, `README.md`, `citas_unificadas_libres.csv`, `catalogo_citas_resumen.json` | Catálogo unificado 1975–2026 separado por licencia (865 citas abiertas verificadas incl. 154 boletus modernos + 3.855 IDs de solo examen; 2027-01-01) |
| **7f. Repositorio de citas, comarcas y permisos** | `data/repositorio/`, `scripts/build_repository.py` | `README.md`, `citas/`, `comarcas.csv`, `permisos.csv`, `mapas_y_estaciones.csv`, `fuentes_de_citas.csv` | 54.911 citas de 41 setas y 52 comarcas de toda España (2027-01-01). Es la base del plan de otras regiones. La app no lo lee |
| **7d. Expansión** | `docs/knowledge/expansion/` | `OTRAS_REGIONES.md` (Navarra, La Rioja, Aragón, Cataluña y País Vasco), `NAVARRA.md` (Ultzama y Erro, ocultas; el examen de la ladera), `CAMEROS.md` (Sierra de Cameros y los días prohibidos), `ALBARRACIN.md` (Sierra de Albarracín, oculta), `PLAN_DE_EXPANSION.md`, `AYLLON.md`, `CANTALOJAS_GALVE.md`, `BURGOS.md`, `REBOZUELO.md`, `COLMENILLAS.md` | Qué setas y comarcas estudiar primero. El rebozuelo no pasa el examen; las colmenillas aciertan la temporada, pero ni el sitio ni apenas el año; prueba oculta en marcha. Dos comarcas nuevas en la app: Cantalojas–Galve y Pinares de Burgos (2026-12-31) |
| **7c. Heladas** | `docs/knowledge/meteo/` | `HELADAS.md` | Corrección 2.3 de la mínima y cifra de la web (2026-12-29) |
| **7b. Níscalo y seta de cardo** | `docs/knowledge/meteo/` | `NISCALO_Y_CARDO.md` | Regla nueva de época, lluvia y temperatura (2026-12-29); en validación |
| **8. Ayuntamientos y cotos** | `docs/knowledge/institucional/` | `DOSIER_AYUNTAMIENTOS.md` | Borrador; falta el contacto |
| **8b. Permisos desde la app** | `docs/knowledge/institucional/` | `PLAN_INTEGRACION_COTOS_Y_MICOCYL.md` (el plan), **`PERMISOS_DESDE_LA_APP.md`** (los portales, los asistentes que compran y el orden) | Enlaces, asistente, aviso y cartera con el permiso real, hechos (2027-01-02); falta probarlo en un teléfono |

---

## Decisiones Transversales y Hallazgos Críticos (2026-12-12)

### 1. Propiedad Intelectual (IP) — Regla de Oro
- **Clasificación en 4 niveles** (`docs/knowledge/ai-ip/IP_AUDIT_AND_PROTECTION.md`): **Público** (web abierta + PDFs divulgativos), **Comercial**, **NDA** (`scripts/generate_papers.py --edition internal`) y **Secreto Industrial** (código/pesos/umbrales calibrados).
- Las 7 páginas de libre acceso (`landing`, `ayuda*`, `qa`) y los PDFs públicos (`web/docs/boletaria_paper_*.pdf`) han sido saneados para **no revelar** nombres de fuentes/proveedores primarios, ecuaciones exactas ni hiperparámetros calibrados. `tests/test_api.py` incluye aserciones negativas anti-fuga.
- **Pendiente para revisión consciente:** aplicar la tabla de 9 puntos de saneamiento sobre `web/negocio.html` documentada en `docs/knowledge/ai-ip/IP_AUDIT_AND_PROTECTION.md` §3.2.

### 2. Boletáculo® Vision v2.0 — Seguridad y Licencia Comercial
- **Estado actual y licencia:** Vision v2.0 (`10.997` fotos, `1,6 MB`, adaptador `head-only` congelado sobre `BVRA/convnext_base.in1k_ft_fungitastic_224`) logra `85,7 %` sin puerta (`16/585` falsos comestibles), `81,7 %` con `τ=0,15` (`4/585`) y `78,4 %` en modo estricto `τ=0,08` (`3/585`, `0` tóxicas graves), con `0,0 %` de olvido. **Bloqueante comercial:** los pesos base de FungiTastic son `CC BY-NC 4.0` (no comercial); hay que pedir permiso a sus autores o reentrenar sobre base abierta (`scripts/train_vision_open.py`) antes de cobrar.
- **Despliegue y aviso fijo:** corre en un servicio aparte (`Dockerfile.vision`, CPU por petición en Cloud Run) con aviso permanente encima de cada resultado, sin sustituto por color. En planes comerciales: `3` fotos de bienvenida en Gratis y uso razonable en Pro sin consumir cuota de chat.

### 3. Viabilidad Económica y Planes Acordados (2026-12)
- **Planes vigentes en las páginas (lanzamiento otoño 2027, cobro y límites en preparación):** **Gratis** (`0 €`, permisos/cierres completos, nivel y tendencia por comarca, mapa detallado de una comarca, setales sin límite, `5` consultas de bienvenida, `3` fotos en Vision y `7` días de Pro), **Pro Anual** (`44,90 €/año`), **Pase de temporada** (`24,90 €` / 90 días sin renovación), **Fundadores** (`29 €/año`, plazas limitadas desde agosto de 2027), **Guía** (sin cuota en pruebas) y **Coto verificado** (`0 €`). Retirados `Pro+` (`99 €`) y la cuota mensual.
- **Infraestructura real (`docs/knowledge/economics/anexos_2026-12/COSTES.md`):** Google Cloud Run en Bélgica (1 vCPU y 2 GiB, CPU por petición desde el 1-1-2027) + Supabase Pro + Open-Meteo comercial + PNOA (IGN). Gasto estimado cobrando: `~122 €/mes` en servidores y `~3.270 €/año` con autónomo, gestoría y seguro: `143` clientes para sostenerse (`210` sin la cuota reducida). Ver `docs/knowledge/pdfs/Boletaria_06_Plan_de_Negocio.pdf`.

### 4. Recolector+ — Piloto Operativo en Studio
- Implementado en `src/boletus_madrid/recolector/` + `src/boletus_madrid/api/server.py` + `web/index.html` + `web/app.js` + `tests/test_recolector_plus.py`.
- Incluye botón **Recolector+** en Studio, CTA **"Generar informe Recolector+"** ligado al selector de fecha del calendario (`#targetDate`), caché sin doble descuento de cuota, guardrails de comestibilidad e IP, hook opcional a `GEMINI_API_KEY` y subida de foto a `/api/recolector/vision`.

### 5. Versión Móvil — Camino más rápido a Beta en tu teléfono
- **Fase 0 (IMPLEMENTADA en `dev`):** PWA instalable (`/manifest.webmanifest`, `/sw.js`, iconos PNG 180/192/512 en `web/images/icons/`, bottom-sheets responsive `<720px`, safe-area iOS y `capture="environment"` para cámara en Boletáculo Vision). Lista para abrir en el móvil por túnel HTTPS (`cloudflared` o `tailscale serve`).
- **Fase 1 (Semana 1–2):** Wrapper **Capacitor** (`mobile/`) aprovechando >85 % del visor 3D actual + instalación USB 7 días (0 €) o TestFlight (99 $/año) + paquetes offline `PMTiles` (~38,8 MB por comarca; ~132 MB las 4 comarcas de Madrid) + SQLCipher.

### 7. Dosieres PDF Exportados (`docs/knowledge/pdfs/`)
- **06, plan de negocio:** `python3 scripts/generate_business_plan.py`, a partir de `PLAN_NUMEROS.xlsx` (2027-01-01).
- **01 a 05:** quitados el 2027-01-01. Eran copias de los documentos de `design/`, `cotos/`, `recolector-plus/`, `mobile/` y `ai-ip/`. Si alguien necesita leerlos en PDF: `python3 scripts/generate_knowledge_pdfs.py`.

### 6. Cotos y Licencias — Registro España e Intermediación
- **Mapa legal corregido (2026-12-22):** la capa servida es `data/zones/*/legal.npz`, hecha solo con límites oficiales (`scripts/build_legal_layers.py`, `scripts/audit_legal_zones.py`). Antes el Hayedo de Montejo salía como permitido y 4.595 ha de cotos de Lozoya como prohibidas. Cubre las 8 comarcas. En Ávila, el monte Valle de Iruelas está cerrado por el incendio de 2026 y el modelo descuenta el bosque quemado en 2025 y 2026 (`fire.npz`, `scripts/build_fire_layers.py`): ardió el 55 % de la comarca de Gredos – El Tiemblo y el 33 % de la de Sierra Oeste. El árbol y el suelo de Soria, Segovia y Ávila, antes en buena parte inventados, vienen ahora de mapas oficiales (`forest.npz`, `scripts/build_forest_layers.py`); **las cifras publicadas de esas comarcas están por recalcular**. Ver `docs/knowledge/meteo/TAREAS_COLABORADOR.md` §0.
- **Bug de ingeniería detectado para próximo sprint:** en `src/boletus_madrid/model/engine.py`, `_resolve_permit_info` enlaza `alto_guadarrama` a `setaspedrizasanblas.es` (Manzanares/Soto), cuando Fuenfría/Cercedilla (PNSG) no vende pases individuales y las alternativas legales cercanas son Valsaín (`reservasparquesnacionales.es`) y El Espinar (`micocyl.es`).
- **Intermediación de licencias:** descartado scraping por riesgo legal/técnico; **viable vía convenio B2B/API** (Fundación Cesefor/Micocyl, Montes de Soria, pilotos municipales Rascafría/Miraflores/Lozoya) con **Stripe Connect**, *zero-retention* de DNI (criterio AEPD) y factura desglosada en suplido (0 % IVA) + gestión (21 % IVA).

---

## Backlog Priorizado de Próximas Sesiones

1. **[Vision — Licencia y despliegue]** Solicitar licencia comercial a los autores de `BVRA/convnext_base.in1k_ft_fungitastic_224` y, en paralelo, entrenar alternativa con licencia abierta (`scripts/train_vision_open.py`) + desplegar `Dockerfile.vision` en Cloud Run.
2. **[Cobro y límites comerciales]** Implementar cobro de suscripciones, prueba de 7 días de Pro, límites del plan Gratis y subida del tope diario global de Gemini antes del lanzamiento de otoño de 2027.
3. **[Cotos y datos oficiales]** Confirmar Canencia, Zona de Reserva de Urbión, Cidones/Junta en Soria y automatizar avisos de cierres temporales para el piloto de Coto verificado.
4. **[Validación de campo — Otoño 2027]** Organizar salidas ciegas con registros de hallazgos y ausencias reales y contrastar el modelo en paralelo (`boletaculo_shadow_v1`) frente a la fórmula actual.
5. **[Infraestructura comercial]** Contratar Open-Meteo comercial, activar Supabase en producción (`002_app_storage.sql`), cambiar fondo por defecto a PNOA con atribución en móvil y subir memoria de Cloud Run a 4 GiB con CPU por petición.
6. **[Diseño — v1.0]** Importar `docs/knowledge/design/figma_tokens.json` en Figma y corregir los ratios de contraste WCAG señalados para `--muted` y `--accent` sobre crema.

---

## Protocolo de Persistencia para Futuras Sesiones

Cuando cualquier agente o sesión realice cambios relevantes en producto, diseño, IA, cotos, móvil o negocio:
1. **Leer primero** el documento correspondiente en `docs/knowledge/<dominio>/` antes de proponer o cambiar nada.
2. **Actualizar en la misma sesión** el archivo de dominio afectado (y este `README.md` si cambia una decisión transversal o se cierra un ítem del backlog).
3. **Nunca** subir pesos binarios `.pt/.pth/.ckpt` (>100 MB, ya bloqueados en `.gitignore`) ni exponer secretos industriales en páginas públicas o `--edition public`.
4. **Verificar siempre** `PYTHONPATH=src python3 -m pytest -q` antes de commitear en `dev`.
