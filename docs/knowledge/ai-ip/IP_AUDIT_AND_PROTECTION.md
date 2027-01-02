# Auditoría y Blindaje de Propiedad Intelectual (IP) — Boletaria / Boletáculo®

**Responsable:** Líder de IA y Propiedad Intelectual (`ai-ip-lead`)  
**Alcance:** Páginas públicas de libre acceso (`web/*.html`), generador de documentos técnicos (`scripts/generate_papers.py`) y PDFs públicos (`web/docs/boletaria_paper_*.pdf`).  
> **2 de enero de 2027.** `scripts/generate_papers.py` y los dos PDF que hacía ya no existen. Ahora hay un solo dosier, `scripts/generate_dossier.py`. Lo que sigue sobre esos ficheros es historia.

**Estado:** Auditoría completada; remediación aplicada en las 7 páginas públicas editables y en `scripts/generate_papers.py` (`--edition public` por defecto); recomendaciones documentadas para `web/negocio.html` (solo lectura en este ciclo).

---

## 1. Resumen Ejecutivo

La auditoría línea por línea de los activos públicos de Boletaria reveló una **exposición crítica de propiedad intelectual replicable** (*trade secrets* y ventaja competitiva compuesta). Hasta esta revisión, tanto las páginas web de libre acceso como los PDFs descargables sin registro ni NDA exponían:

1. **La receta matemática exacta del motor Boletáculo®** (`scripts/generate_papers.py`): los 7 pesos estáticos (`0,30 / 0,16 / 0,16 / 0,14 / 0,10 / 0,08 / 0,06`), los 4 pesos dinámicos (`0,34 / 0,26 / 0,18 / 0,22`), la compuerta de Liebig (`<= 0,01`), pisos y decaimiento exponencial hidrológico (`API-25`, `exp(-0,030 k)`), gradientes térmicos y orográficos (`-0,0065 °C/m`, `1,45(1-0,65·FCC)`, `0,00035`), parámetros de *ray-marching* (`4,5 km`, `16 %` difusa) y constantes de propagación hidrotopográfica (`Quinn MFD 0,5 / 0,354`).
2. **Los hiperparámetros exactos del módulo bayesiano privado y federado**: radio del núcleo gaussiano (`σ = 180 m`), ventana temporal (`Δt <= 12 d`, `τ = 7 d`), parámetros de nicho (`σ_z = 140 m`, `σ_N = 0,55`, `+0,28 / -0,14`), payload federado (`20 bytes/ronda`, `DP-FedAvg`, `ε = 8,0`) y umbral exacto de cuarentena anti-corrupción (`45 %`).
3. **La arquitectura y calibración exacta de Boletáculo Vision v1.0**: backbone exacto (`BVRA/convnext_base.in1k_ft_fungitastic_224`), cabeza `1024 -> 384 -> 11` con `skip 0,35`, `dropout 0,30`, penalización asimétrica `5×`, regularización `L2-SP + KD`, temperatura exacta `T = 0,9138`, umbral del Safety Gate `τ_danger = 0,35` y `dHash <= 4`.
4. **El catálogo completo de fuentes primarias, proveedores externos y arquitectura interna**: listados explícitos de `IGN MDT02/05`, `PNOA-LiDAR`, `MITECO MFE25 / IDEM`, `IGME MAGNA 50.000`, `AEMET OpenData`, `SAIH`, `SIAR`, `Open-Meteo`, `ECMWF ERA5-Land`, `Google DeepMind WeatherNext 3` (`SatWeave`, `station heads`, `IMERG/PARDIG`), `Copernicus Sentinel-2`, `GBIF`, `iNaturalist`, `Cesefor/Micocyl`, `Tobler + DGT`, `SQLite` y costes exactos de infraestructura `AWS`.

**Principio rector del blindaje:** mantener **máximo rigor científico y credibilidad comercial** ante recolectores, prensa y cotos (*«cartografía oficial de alta resolución»*, *«teledetección forestal 3D»*, *«redes meteorológicas oficiales de montaña»*, *«modelos probabilísticos de nueva generación»*, *«motor propietario Boletáculo®»*) **sin entregar la lista de ingredientes exacta ni las ecuaciones calibradas** que permitirían a un competidor clonar el stack en semanas.

---

## 2. Política de Clasificación: Público vs. Confidencial-NDA

| Nivel | Destinatarios | Qué SE PUEDE publicar | Qué queda ESTRICTAMENTE PROHIBIDO |
| :--- | :--- | :--- | :--- |
| **Nivel 0 — Público** (`web/*.html`, `boletaria_paper_*` `--edition public`, marketing, RRSS, app store) | Recolectores, público general, buscadores, prensa | Propuesta de valor, resultados empíricos agregados (p. ej. ROC-AUC global, mejora de falsos negativos, rechazo de especies tóxicas), conceptos ecológicos accesibles (relieve 3D, humedad del suelo, choque térmico, memoria privada aislada), garantías de privacidad (0 coordenadas compartidas) y avisos de seguridad alimentaria. | Ecuaciones explícitas, vectores de pesos, coeficientes físicos/estadísticos, umbrales calibrados (`45 %`, `180 m`, `150 m`, `12 días`, `ε = 8,0`, `T = 0,9138`, `τ = 0,35`), nombres exactos de proveedores/APIs/datasets primarios (`AEMET`, `WeatherNext 3`, `ERA5`, `IGN MDT05`, `PNOA`, `MFE25`, `MAGNA`, `SAIH`, `SIAR`, `Open-Meteo`, `GBIF`, `iNaturalist`, `Sentinel-2`), nombres de modelos/backbones (`ConvNeXt`, `FungiTastic`, `DP-FedAvg`, `L2-SP`) y stack interno (`SQLite`, `AWS` desglose unitario). |
| **Nivel 1 — Comercial / Inversor sin NDA** (pitch deck resumen, `web/negocio.html` saneado) | Inversores en primer contacto, socios institucionales exploratorios | Métricas de negocio agregadas, fases de hoja de ruta, diferenciación competitiva por capacidades (sin revelar arquitectura ni recetas), rangos de unit economics de alto nivel. | Desglose exacto de fuentes/APIs por capa, costes exactos por proveedor cloud, fórmulas, nombres de algoritmos de privacidad o visión y parámetros de calibración. |
| **Nivel 2 — Confidencial bajo NDA** (`scripts/generate_papers.py --edition internal`, Data Room, anexos técnicos) | Inversores en *due diligence*, auditores científicos, socios estratégicos con NDA firmado | Metodología matemática completa, tablas de fuentes oficiales y licencias, estudios de ablación y sensibilidad completos, arquitectura de visión computacional y benchmarks detallados, auditorías de calibración y forgetting. | Prohibida su indexación web, descarga libre o inclusión en contenedores públicos sin control de acceso. |
| **Nivel 3 — Secreto Industrial Interno** (`src/boletus_madrid/`, `docs/knowledge/`, repositorios privados, pesos `.pt`) | Equipo núcleo de ingeniería e IA de Boletaria | Código fuente, scripts de entrenamiento, datasets curados, calibraciones de producción, claves de API y políticas internas de seguridad. | Nunca sale del perímetro privado ni siquiera bajo NDA estándar (solo inspección controlada si aplica en M&A). |

### Reglas operativas permanentes para el equipo
1. **Generación de PDFs:** `scripts/generate_papers.py` usa `--edition public` por defecto. Cualquier artefacto colocado en `web/docs/` debe generarse exclusivamente en modo `public` y pasar una verificación automatizada de términos prohibidos.
2. **Tests de regresión IP:** `tests/test_api.py` valida que las páginas públicas de libre acceso no filtren nombres de proveedores primarios, arquitecturas internas ni parámetros secretos.
3. **Copy de producto y simuladores:** los simuladores didácticos (`ayuda_privado.html`, `ayuda_microclima.html`, `ayuda_evolucion.html`) pueden usar curvas ilustrativas suaves, pero **nunca** deben declarar parámetros reales de producción (`~180 m`, `12 días`, `API-25`, pesos reales).

---

## 3. Auditoría Detallada Línea por Línea

### 3.1. Páginas públicas editables (remediación aplicada)

| Archivo | Línea(s) | Elemento expuesto | Categoría | Riesgo | Acción aplicada |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `web/landing.html` | L576 | `LiDAR` (tecnología específica del stack) | Fuente / Stack | Medio | Sustituido por *«cartografía forestal 3D de alta resolución»*. |
| `web/landing.html` | L723 | `índice topográfico de humedad (TWI)` y `densidad de copas (FCC)` | Fórmula / Variable interna | Medio | Generalizado a *«acumulación natural de humedad del terreno»* y *«cobertura del bosque»*. |
| `web/landing.html` | L733 | `lluvia antecedente (API-25)` y `previsión de Open-Meteo y AEMET` | Fórmula + Proveedores | Alto | Sustituido por *«lluvia acumulada reciente»* y *«modelos meteorológicos de alta precisión»*. |
| `web/landing.html` | L754 | `ortofoto IGN PNOA` | Fuente primaria | Alto | Sustituido por *«ortofoto aérea oficial de alta resolución»*. |
| `web/ayuda_modelo.html` | L80, L175 | `12.766 días de lluvia AEMET` / `pluviómetros AEMET` | Fuente primaria + métrica exacta de dataset | Alto | Sustituido por *«series históricas de redes meteorológicas oficiales de sierra»* (validación a 16 años). |
| `web/ayuda_modelo.html` | L85 | `20 bytes/ronda`, `&epsilon; = 8,0` | Parámetros internos DP | Alto | Sustituido por *«pequeños paquetes anónimos con privacidad diferencial certificada»* (manteniendo `0 bytes GPS`). |
| `web/ayuda_modelo.html` | L90 | Cifras antiguas de CV (`0 % a 50,0 %`, `Macro-F1 57,9 % en 7 especies`) | Consistencia + detalle de prototipo | Medio | Actualizado a resumen ejecutivo divulgativo de alto nivel del módulo visual propietario (descarte prioritario de especies tóxicas/amargas en pruebas ciegas), sin revelar arquitectura ni dataset. |
| `web/ayuda_modelo.html` | L95, L116, L207 | `AEMET`, `ERA5`, `WeatherNext 3` | Proveedores primarios | Crítico | Sustituido por *«redes meteorológicas oficiales y modelos probabilísticos de nueva generación»*; aclarado que el PDF descargable es la **edición pública divulgativa** y los anexos matemáticos completos son confidenciales bajo NDA. |
| `web/ayuda_modelo.html` | L159 | `índice de humedad topográfica (TWI)` | Variable interna | Medio | Sustituido por *«acumulación natural de humedad en el relieve»*. |
| `web/ayuda_modelo.html` | L223–L224 | `cartografía LiDAR a 2–5 m` | Fuente / resolución exacta | Medio | Sustituido por *«cartografía 3D de ultra-alta resolución»*. |
| `web/ayuda.html` | L57 | `Ortofoto IGN PNOA` | Fuente primaria | Alto | Sustituido por *«Ortofoto aérea oficial»*. |
| `web/ayuda.html` | L74, L118, L136, L139 | `TWI` en texto visible y `alt` | Variable interna | Medio | Sustituido en copy y texto alternativo por *«Humedad topográfica»* (conservando la ruta estática de imagen `/static/images/help/twi_3d.png` para no romper assets). |
| `web/ayuda.html` | L115 | `extraídas del MDT05 del IGN` | Fuente primaria exacta | Alto | Sustituido por *«extraídas de cartografía topográfica oficial de alta resolución»*. |
| `web/ayuda.html` | L149 | `guardada localmente en SQLite` | Arquitectura / BD interna | Alto | Sustituido por *«almacenamiento privado aislado en tu cuenta»*. |
| `web/qa.html` | L37 | `(AEMET, SAIH y WeatherNext 3)` | Proveedores primarios | Crítico | Sustituido por *«redes meteorológicas oficiales de montaña y modelos predictivos de nueva generación»*. |
| `web/qa.html` | L70 | `(IGN MDT05)`, `LiDAR`, `AEMET` | Fuentes primarias | Crítico | Sustituido por *«cartografía topográfica 3D de alta resolución, estructura forestal, litología del suelo y series de lluvia real de montaña»*. |
| `web/qa.html` | L71 | Promesa de «todo el desarrollo matemático» en PDF público | Expectativa IP | Medio | Ajustado a edición divulgativa y resumen técnico público (reservando anexos matemáticos completos bajo NDA). |
| `web/qa.html` | L76–L83 | Bloque completo Q&A comparando `Google DeepMind WeatherNext 3` (`0,1°`, `0,05°`, `station heads`, `SatWeave`, `IMERG/PARDIG`, `ERA5/ECMWF`) vs `AEMET OpenData`, `SAIH`, `SIAR`, `API-25`, `0–25 días`, `79 %` | Proveedores + Receta meteorológica | Crítico | Reescrito íntegro como *«¿Cómo combina Boletáculo® las estaciones meteorológicas de montaña con los modelos predictivos avanzados?»*, preservando rigor (verdad terreno en sierra vs previsión probabilística a medio plazo) sin revelar proveedores ni parámetros. |
| `web/qa.html` | L90 | Listado explícito de 9 fuentes: `IGN MDT02/05, MITECO MFE25 / IDEM, IGME MAGNA 50.000, AEMET OpenData, SAIH, SIAR, Copernicus Sentinel-2, ERA5-Land y GBIF/iNaturalist` | Catálogo completo de fuentes | Crítico | Sustituido por categorías genéricas (*«cartografía topográfica, inventario forestal y litológico oficial, redes meteorológicas de montaña, teledetección satelital y registros micológicos científicos verificados»*). |
| `web/qa.html` | L107 | `Tolerancia GPS de 150 m` / `ventana de 150 m` | Parámetro calibrado | Medio | Sustituido por *«Tolerancia GPS de entorno local»* (absorbe el error habitual del GPS bajo dosel forestal). |
| `web/qa.html` | L130, L132–L133 | `180–350 m`, `20 bytes anónimos`, `DP-FedAvg`, `&epsilon; = 8,0` | Parámetros internos + algoritmo | Crítico | Sustituido por *«entorno microclimático local»*, *«pequeños ajustes climáticos anónimos»* y *«privacidad diferencial»* sin exponer radios, bytes ni presupuesto `ε`. |
| `web/qa.html` | L141 | Métricas antiguas `0 % al 50,0 %` | Consistencia / prototipo | Medio | Actualizado a redacción divulgativa del módulo de visión propietario centrado en especies ibéricas y filtrado prioritario de especies tóxicas o amargas. |
| `web/qa.html` | L154 | Umbral exacto `45 %` de cuarentena anti-corrupción | Umbral calibrado de seguridad | Crítico | Sustituido por *«si supera nuestro umbral interno de anomalía, la cita entra en cuarentena automática con peso cero»* (evita ingeniería inversa del filtro anti-spoofing). |
| `web/qa.html` | L164 | `WeatherNext 3` en tarjeta de navegación | Proveedor primario | Alto | Sustituido por *«previsión meteorológica avanzada»*. |
| `web/ayuda_privado.html` | L533, L650 | `Memoria local (~180 m)` / `entorno de ~180 m` | Parámetro kernel gaussiano (`σ = 180 m`) | Crítico | Sustituido por *«Memoria local del rodal»* / *«entorno cercano»*. |
| `web/ayuda_privado.html` | L539, L543, L650, L666, L682 | `Ventana activa de 12 días` y porcentajes exactos (`+2% hasta +6%`, `+14%`, `-18%`, `-3%`) | Parámetros temporales y pesos bayesianos | Alto | Sustituido `12 días` por *«Ventana temporal de brotación activa»* y suavizados los textos para presentar el simulador como demostración ilustrativa cualitativa sin desvelar las constantes exactas del motor. |
| `web/ayuda_microclima.html` | L314, L323, L346, L348, L356, L358 | `TWI`, `FCC`, `LiDAR · FCC`, rango `50–75%` | Variables internas + fuente | Medio | Sustituido en etiquetas visibles por *«Forma del relieve (humedad)»*, *«Cobertura del bosque»*, *«Estructura del bosque»* y explicación intuitiva de equilibrio sombra/humedad. (Nota: el JS L418–421 usa pesos didácticos `0.45/0.35/0.20` distintos a `suitability.py`; riesgo Bajo, conservado como simulador ilustrativo). |
| `web/ayuda_evolucion.html` | L179, L205, L267 | `API-25` y `(25 días previos)` | Fórmula hidrológica + ventana | Alto | Sustituido por *«lluvia acumulada reciente»* / *«humedad acumulada en el suelo»*. |
| `web/ayuda_evolucion.html` | L214, L284 | `AEMET + Open-Meteo` / `AEMET y Open-Meteo` | Proveedores primarios | Alto | Sustituido por *«Observación + Previsión avanzada»* y *«modelos meteorológicos de alta precisión»*. |

### 3.2. Auditoría de SOLO LECTURA de `web/negocio.html` (no editado; acción recomendada para `@coordinator` / `economics-lead`)

> **Nota de coordinación:** `web/negocio.html` no se ha editado en este ciclo por estar en lectura concurrente por otros equipos. Se documentan todas las exposiciones detectadas para su saneamiento coordinado.

| Archivo | Línea(s) | Elemento expuesto | Categoría | Riesgo | Recomendación de saneamiento |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `web/negocio.html` | L52 | `SAIH y SIAR`, referencia a infra `AWS` | Fuentes + Infraestructura | Alto | Sustituir `SAIH y SIAR` por *«redes oficiales de estaciones de montaña y cuenca»* y `AWS` por *«infraestructura cloud escalable»*. |
| `web/negocio.html` | L61 | `IGN` y `AEMET` | Fuentes primarias | Alto | Sustituir por *«cartografía oficial de alta resolución»* y *«datos meteorológicos oficiales»*. |
| `web/negocio.html` | L69, L94 | `DP-FedAvg` | Algoritmo específico | Medio | Sustituir por *«aprendizaje federado con privacidad diferencial»*. |
| `web/negocio.html` | L74, L154 | `LiDAR PNOA/MDT02`, `humedad TWI` | Fuentes + Variable interna | Alto | Sustituir por *«cartografía forestal 3D de ultra-alta resolución»* y *«humedad topográfica»*. |
| `web/negocio.html` | L84 | `AWS` y cifra exacta `330 €/mes a 1.000 MAU` | Coste unitario de infraestructura | Medio | Generalizar en web pública (*«infraestructura cloud de bajo coste marginal, rentable desde los primeros ~100 suscriptores»*) y dejar el desglose exacto en el Data Room / PDF bajo NDA. |
| `web/negocio.html` | L98 | `relieve IGN, clima AEMET/SAIH`, `Gemini, Claude, OpenAI` | Fuentes + Proveedores LLM | Alto | Sustituir por *«relieve 3D oficial, meteorología de montaña»* y *«arquitectura modular agnóstica de modelos de lenguaje privados o propios»*. |
| `web/negocio.html` | L114 | `API-25`, `8–22 días`, umbral `70 %` | Fórmula + Ventana calibrada | Alto | Sustituir por *«lluvias acumuladas recientes y disparo del choque térmico estacional»* sin fijar el intervalo exacto en días ni el porcentaje de disparo. |
| `web/negocio.html` | L156 | `Tobler + DGT + parkings` | Fórmula de accesibilidad + fuente | Alto | Sustituir por *«modelo propietario de accesibilidad peatonal, tráfico de accesos y ocupación de áreas recreativas»*. |
| `web/negocio.html` | L185 | `WeatherNext 3` | Proveedor primario | Alto | Sustituir por *«previsión meteorológica avanzada»*. |

### 3.3. Auditoría de `scripts/generate_papers.py` (Dosier corto y Paper largo)

| Sección / Páginas | Líneas aprox. | Elementos IP críticos detectados | Riesgo | Acción aplicada (`--edition public` vs `--edition internal`) |
| :--- | :--- | :--- | :--- | :--- |
| Tablas de fuentes (`OFFICIAL_SOURCES_FULL`, `OFFICIAL_SOURCES_COMPACT`) | L629–L654 | Listado completo de `IGN MDT05/02`, `IDEM MFE25-IFN4`, `PNOA-LiDAR`, `IGME MAGNA`, `AEMET OpenData`, `ECMWF ERA5-Land`, `SAIH`, `SIAR`, `DeepMind WeatherNext 3`, `GBIF`, `iNaturalist`, `Cesefor/Micocyl`, `Sentinel-2`, `SQLite`. | Crítico | En `--edition public`, se sustituyen por `PUBLIC_SOURCES_COMPACT` y `PUBLIC_SOURCES_FULL` con categorías oficiales genéricas sin nombres de proveedores ni datasets. |
| Dosier Corto (`build_short_paper`, 11 págs.) | L2080–L2950 | Menciones reiteradas a `AEMET`, `ERA5-Land`, `WeatherNext 3`, `IGN MDT05`, `PNOA-LiDAR`, `MFE25`, `MAGNA`, `GBIF`, `iNaturalist`, `FungiTastic`, `ConvNeXt`, `DP-FedAvg`, `ε = 8,0`, `20 bytes`, `45 %`, `API-25`, `180 m`, `SQLite`, `Tobler`. | Crítico | En `--edition public` (defecto), sanitización íntegra de textos, títulos de figuras, notas al pie y tabla de fuentes + badge *"Edición pública divulgativa"*. |
| Paper Largo — Formulación estática y dinámica (Págs. 6–7) | L3345–L3565 | Ecuaciones LaTeX completas con todos los pesos (`0,30/0,16/0,16/0,14/0,10/0,08/0,06`; `0,34/0,26/0,18/0,22`), `Liebig <= 0,01`, `Quinn MFD 0,5/0,354`, `ray-marching 4,5 km / 16 %`, `exp(-0,030 k)`, `-0,0065 °C/m`, `1,45(1-0,65·FCC)`, `0,00035`, `1,2·FCC^1,3`, `σ = 180 m`, `Δt <= 12 d`, `τ = 7 d`, `σ_z = 140 m`, `σ_N = 0,55`, `+0,28/-0,14`. | Crítico | En `--edition public`, las cajas de ecuaciones exactas se sustituyen por bloques conceptuales de arquitectura propietaria (sin coeficientes ni ecuaciones cerradas) con referencia explícita al **Anexo Técnico bajo NDA (`--edition internal`)**. |
| Paper Largo — Validación, Federado, Anti-Corrupción, Clima y Sensibilidad (Págs. 8–18, 23–31) | L3570–L4570, L4915–L5700 | Referencias a `AEMET`, `ERA5-Land`, `WeatherNext 3` (`SatWeave`, `IMERG/PARDIG`), `SAIH/SIAR`, `DP-FedAvg`, `ε = 8,0`, `20 bytes`, `45 %` cuarentena, `150 m`, `Tobler`, `OpenFold`, `Melloddy`, `Cesefor/Micocyl`, `SQLite`. | Crítico | Sanitizado sistemáticamente en modo `public` (textos, tablas y leyendas de gráficos) preservando métricas empíricas agregadas de validación y gráficos de rendimiento sin exponer proveedores ni constantes. |
| Paper Largo — Visión Computacional y Sentinel-2 (Págs. 19–22) | L4575–L4910 | `BVRA/convnext_base.in1k_ft_fungitastic_224`, `1024 -> 384 -> 11`, `skip 0,35`, `dropout 0,30`, `5×`, `L2-SP`, `KD α`, `T = 0,9138`, `τ_danger = 0,35`, `dHash <= 4/6`, `Sentinel-2 [6x64x64]`, `Atlas of Danish Fungi`. | Crítico | En `--edition public`, se sustituyen por descripción funcional del módulo propietario **Boletáculo Vision®** (clasificación multi-especie con penalización asimétrica de seguridad y calibración probabilística) y línea de evolución en teledetección satelital multiespectral, sin exponer backbones, pesos ni umbrales. |
| CLI y salida (`main`) | L5700–L5760 | Generación única sin distinción de audiencia; sobreescribía directamente `web/docs/boletaria_paper_*.pdf` con versión completa. | Crítico | Añadido `--edition {public,internal}` con valor por defecto `public`. En modo `internal` se añade marca *"CONFIDENCIAL · EDICIÓN INTERNA BAJO NDA"* y por seguridad escribe con sufijo `_internal.pdf` salvo que se indique explícitamente `--output-dir`. |

---

## 4. Verificación y Gobernanza

1. **Verificación automatizada en páginas web:** `tests/test_api.py` ejecuta comprobaciones tanto positivas (navegación, avisos legales, privacidad, funcionalidad) como negativas (ausencia de términos IP restringidos en las 7 páginas públicas limpiadas).
2. **Verificación de PDFs públicos:** tras regenerar `web/docs/boletaria_paper_short.pdf` y `web/docs/boletaria_paper_long.pdf` con `--edition public`, se valida mediante extracción de texto que ningún proveedor primario, ecuación de pesos ni arquitectura reservada aparezca en el texto del PDF.
3. **Próximo paso coordinado:** una vez `@economics-lead` y `recolector-plus` concluyan su trabajo sobre `web/negocio.html`, aplicar la tabla de la Sección 3.2 en dicho archivo para cerrar el 100 % del perímetro público.
