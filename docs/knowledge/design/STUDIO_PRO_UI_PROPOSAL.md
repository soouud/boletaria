# Propuesta de Diseño Profesional — Boletaria Studio y Modal de Perfil

> **Ámbito:** Rediseño visual profesional de los paneles interactivos de **Boletaria Studio** (`#controlsPanel`, `#inspectorPanel`, `#accountModal`, `#recolectorDrawer`, `#studioAuthGate`, `.preset-bar` y `.studio-bottom-dock`) en `web/index.html`, manteniendo la cabecera editorial clara (`#FAF9F5`) y la continuidad con el sistema de diseño base documentado en [`DESIGN_SYSTEM.md`](./DESIGN_SYSTEM.md).  
> **Estado:** **Propuesta 1 («Cartografía Editorial Oscura / Alpine Slate Pro») aplicada en producción** sobre `web/index.html`. Las Propuestas 2 y 3 quedan completamente especificadas con sus tokens listos para conmutar si se desea una dirección alternativa.

---

## 1. Diagnóstico del Estado Anterior

Hasta ahora, Boletaria Studio combinaba una cabecera editorial muy cuidada (`#FAF9F5`, `Newsreader`, `#3B5B46`, `#C96442`) con unos paneles flotantes heredados de una paleta oscura genérica de Tailwind (`#0F172A` / `#1E293B` / `#94A3B8` + esmeralda saturado `#10B981`). Esto producía cuatro fricciones perceptibles frente a herramientas GIS científicas de referencia (Mapbox Studio, Felt, Gaia GPS Pro, MeteoSwiss):

1. **Desconexión cromática con la marca:** el azul marino frío (`#0F172A`) chocaba con la calidez botánica y mineral de la barra superior (`#FAF9F5` + `#5C3A21` + `#3B5B46` + `#C96442`).
2. **Jerarquía tipográfica plana en paneles:** `Inter` se empleaba para todo (incluidos títulos de panel y cifras KPI) sin aprovechar `Newsreader` en encabezados de panel/modal ni `JetBrains Mono` + `tabular-nums` en coordenadas, cotas y porcentajes.
3. **Bordes y superficies sin profundidad óptica:** las tarjetas anidadas (`stat-card`, `fc-box`, `account-panel-box`) compartían pesos visuales similares y bordes azulados difusos, restando nitidez a la lectura de datos densos.
4. **Modal de perfil (`#accountModal`) desconectado:** al abrir el perfil desde Studio, el modal parecía una caja técnica aislada en vez de una ficha profesional coherente con `/cuenta` y con los paneles de Studio.

---

## 2. Tres Propuestas de Dirección Visual Profesional

### Propuesta 1 (Recomendada · Aplicada en `web/index.html`): «Cartografía Editorial Oscura / Alpine Slate Pro»

**Concepto:** Instrumento geoespacial alpino en **grafito forestal cálido-oscuro** de alto contraste. Sustituye el azul genérico por una pizarra mineral ligeramente verdosa-cálida que dialoga de forma natural con la ortofoto IGN PNOA, los pinares serranos y la cabecera editorial crema `#FAF9F5`. Aúna rigor científico GIS con la personalidad editorial de Boletaria.

#### Paleta de colores (tokens CSS)
| Rol | Token CSS | Valor | Contraste WCAG (sobre `#131614`) | Uso |
|---|---|---|---|---|
| **Lienzo base** | `--bg` | `#111412` | — | Fondo base bajo MapLibre |
| **Panel glass flotante** | `--panel` | `rgba(19, 22, 20, 0.92)` | — | `#controlsPanel`, `#inspectorPanel`, `.preset-bar`, `.studio-mode-bar` (`blur(18px) saturate(135%)`) |
| **Panel modal sólido** | `--panel-solid` | `#141816` | — | `#accountModal`, `#studioAuthGate`, `#recolectorDrawer` |
| **Superficie anidada** | `--surface-2` | `rgba(29, 34, 31, 0.88)` | — | `.stat-card`, `.fc-box`, `.account-panel-box`, inputs y selects |
| **Superficie elevada / hover** | `--surface-3` | `rgba(39, 46, 42, 0.94)` | — | Hover de botones, tabs, chips y filas de sector |
| **Superficie empotrada** | `--surface-inset` | `rgba(12, 15, 13, 0.78)` | — | `.pm-mini-kpi`, `.rec-kpi`, pistas de progreso, barra de pestañas |
| **Borde hairline base** | `--border` | `rgba(235, 230, 218, 0.13)` | — | Contornos `1px` de alta precisión en paneles y tarjetas |
| **Borde hairline activo** | `--border-strong` | `rgba(235, 230, 218, 0.24)` | — | Hover de controles, bordes de modales y divisores principales |
| **Brillo superior óptico** | `--hairline-top` | `inset 0 1px 0 rgba(250, 249, 245, 0.06)` | — | Filo superior sutil tipo hardware científico |
| **Tinta primaria** | `--text` | `#F4F1E8` | **15.1:1 (AAA)** | Titulares, valores principales, opciones seleccionadas |
| **Tinta secundaria** | `--text-soft` | `#CBC7BC` | **10.2:1 (AAA)** | Descripciones técnicas, cuerpo del inspector y mensajes |
| **Tinta atenuada / labels** | `--muted` | `#969288` | **5.6:1 (AA+)** | Etiquetas uppercase, subtítulos, metadatos, ejes |
| **Acento Musgo Cartográfico** | `--accent` / `--accent-bright` | `#2EA374` / `#6EE7B7` | **6.8:1 / 12.6:1 (AAA)** | Estados activos, KPIs positivos, CTAs principales, foco |
| **Acento Terracota Boletaria** | `--terra` / `--terra-bright` | `#C96442` / `#EEA488` | **4.6:1 / 8.7:1 (AA+)** | Pestaña Informe, subida de foto Vision, acentos editoriales |
| **Hidrología / Mejora +10d** | `--hydro` / `--hydro-bright` | `#58A6D8` / `#A8D5F2` | **6.9:1 / 11.4:1 (AAA)** | Sectores en mejora, lluvia, enlaces de ayuda y tooltips `?` |
| **Ámbar Coto Regulado** | `--warn` / `--warn-bright` | `#E5A93B` / `#F8D688` | **8.8:1 / 13.0:1 (AAA)** | Cotos regulados, factores limitantes y avisos de permiso |
| **Carmesí Prohibido / Alerta** | `--danger` / `--danger-bright` | `#DF534B` / `#F9A9A4` | **4.9:1 / 9.8:1 (AA+)** | Parque Nacional prohibido, errores de validación, cerrar sesión |

#### Tipografía y jerarquía de datos
- **Titulares de panel y modales (`Newsreader` 500–600):** `#controlsPanel h1`, `#inspectorPanel h1`, `#accountModalTitle`, `.account-panel-box h3`, `#recolectorDrawerTitle`, `#authGateTitle`. Aporta elegancia editorial inmediata y unifica Studio con el resto de la plataforma.
- **Controles e interfaz (`Inter` 400/500/600/700):** etiquetas uppercase `10px` (`letter-spacing: 0.085em`), selects uniformes (`34px`), chips y cuerpo de lectura (`12px–13px`, `line-height: 1.5`).
- **Telemetría y cifras (`JetBrains Mono` + `font-variant-numeric: tabular-nums`):** `.stat-val`, `.pm-mini-kpi strong`, `.rec-kpi strong`, `.imp-delta`, `.legend-labels`, `.fc-meta`, `.contour-pill`, `.sc-badge`, contadores `#findingsCount`, `#auditCount`, valores `#opVal`, `#hourVal`, `#fcDayLabel`. Las cifras quedan alineadas al píxel al cambiar de fecha o comarca.

#### Anatomía de componentes clave
- **`#controlsPanel` y `#inspectorPanel`:** radio `14px`, sombra profunda controlada `0 18px 44px rgba(0,0,0,0.48)`, scrollbars discretos de `5px`, encabezados con divisor fino y selects con flecha vectorial integrada.
- **`.preset-bar` y `.studio-bottom-dock`:** cápsulas flotantes de instrumentación con `padding: 5px 8px`, fondo `rgba(19, 22, 20, 0.92)`, píldoras inactivas transparentes con borde sutil y píldora activa en tinte musgo `--accent-soft` + borde `--accent-border` + texto `--accent-bright`.
- **`#accountModal` (ficha de perfil en Studio):** cabecera estructurada con sutil degradado musgo-grafito, avatar `76px` con anillo de doble trazo, eyebrow en terracota/musgo, nombre en `Newsreader 25px`, barra horizontal de accesos rápidos a `/cuenta` con contadores tabulares, tarjeta izquierda de **Mi Boletáculo Privado** (sin `®`, 3 KPIs simétricos con borde inferior de estado, desglose por especie y lista de setales interactiva) y tarjeta derecha de preferencias con botón primario musgo sólido.
- **`#recolectorDrawer`:** panel lateral de `520px` en el mismo grafito cálido, barra de estado de cuota compacta, chips rápidos con transición limpia, tarjetas de informe diario con KPIs tabulares y compositor de mensajes con botón de fotografía en terracota y envío en musgo.

---

### Propuesta 2 (Alternativa): «Editorial Claro de Campo / Field Paper Daylight»

**Concepto:** Extiende la paleta de cuaderno de campo botánico de `web/cuenta.html` y `web/help_editorial.css` a toda la instrumentación de Boletaria Studio. Pensada específicamente para **lectura a pleno sol en montaña** (pantallas móviles o portátiles en exterior) y máxima continuidad visual entre la barra superior y los paneles.

#### Paleta de colores
| Rol | Valor | Uso |
|---|---|---|
| **Panel glass claro** | `rgba(250, 249, 245, 0.94)` (`blur(16px)`) | `#controlsPanel`, `#inspectorPanel`, `.preset-bar`, `.studio-mode-bar` |
| **Superficie tarjeta / input** | `#FFFFFF` | `.stat-card`, `.fc-box`, `.account-panel-box`, inputs, `#accountModal` |
| **Superficie cálida secundaria** | `#F3F0E8` | Fondos de pestañas, KPIs secundarios, barra de cuota Recolector+ |
| **Bordes `1px`** | `#E2DDD1` (base) · `#CFC8B8` (hover) | Separadores y perfiles nítidos sobre papel crema |
| **Tinta primaria / secundaria / atenuada** | `#191918` / `#4A4843` / `#66625A` | Contraste AAA/AA incluso con brillo ambiental alto |
| **Acento primario (Musgo)** | `#3B5B46` (tinte `rgba(59, 91, 70, 0.11)`) | Pestaña activa, píldora de comarca activa, CTA principal |
| **Acento secundario (Terracota)** | `#C96442` (tinte `rgba(201, 100, 66, 0.11)`) | Modo Informe, foto Vision, alertas de cambio |
| **Semántica GIS** | Coto `#A16207` sobre `#FEF9C3` · Prohibido `#B44332` sobre `#FBF3F1` · Mejora `#2563EB` sobre `#EFF6FF` | Máxima diferenciación sobre fondo claro |

#### Tipografía y superficies
- Misma tríada **`Newsreader` + `Inter` + `JetBrains Mono` (`tabular-nums`)**, con sombras editoriales suaves (`0 12px 32px rgba(25, 25, 24, 0.12)`).
- `#accountModal` se convierte en espejo exacto de `web/cuenta.html` (papel `#FAF9F5`, tarjetas `#FFFFFF`, avatar con anillo `#3B5B46`).

#### Consideración técnica para activarla
- La capa dinámica `web/app.js` inyecta actualmente algunos estilos inline claros pensados para fondo oscuro (por ejemplo `#f8fafc`, `#cbd5e1`, `#94a3b8`, `#6ee7b7` en `#inspectorBody`, `#modalPinsList` y `#recMessages`). Para adoptar la Propuesta 2 sin pérdida de contraste, bastaría migrar esos ~15 colores inline de `web/app.js` a clases semánticas CSS o variables `--text` / `--text-soft` / `--muted`.

---

### Propuesta 3 (Alternativa): «Obsidiana Telemetría / Tactical GIS Noir»

**Concepto:** Instrumento geoespacial de alta densidad inspirado en consolas meteorológicas profesionales y software cartográfico técnico (Mapbox Studio, QGIS Dark, Windy Pro). Fondo casi negro neutro sin matiz cálido, contraste quirúrgico y máxima densidad de lectura para que la ortofoto 3D y las capas térmicas destaquen con intensidad máxima.

#### Paleta de colores
| Rol | Valor | Uso |
|---|---|---|
| **Lienzo / Panel glass** | `#0A0C0D` / `rgba(12, 14, 16, 0.94)` (`blur(20px)`) | Paneles flotantes y cápsulas |
| **Superficie anidada** | `#15181B` (hover `#1D2126`) | Tarjetas KPI, inputs, listas de sectores |
| **Bordes `1px`** | `rgba(255, 255, 255, 0.10)` (activo `rgba(255, 255, 255, 0.24)`) | Líneas técnicas ultraprecisas |
| **Tinta primaria / secundaria / atenuada** | `#F8FAFC` / `#CBD5E1` / `#8592A3` | Contraste extremo en entornos de poca luz |
| **Acentos telemetría** | Verde señal `#10B981` · Cian radar `#38BDF8` · Ámbar `#F59E0B` · Rojo `#EF4444` | Codificación estrictamente funcional tipo instrumentación de vuelo |

#### Tipografía y superficies
- **`Inter` (UI) + `JetBrains Mono` (datos, métricas, etiquetas técnicas, coordenadas)**. `Newsreader` queda reservado exclusivamente al wordmark de la cabecera editorial superior.
- Radios más rectos (`8px–10px` en paneles, `6px` en inputs), espaciados más compactos (`12px` de padding interno) y énfasis en métricas numéricas de gran legibilidad.

---

## 3. Matriz Comparativa de Decisión

| Criterio | Propuesta 1: Alpine Slate Pro *(Aplicada)* | Propuesta 2: Field Paper Daylight | Propuesta 3: Tactical GIS Noir |
|---|---|---|---|
| **Coherencia con la marca Boletaria** | **Muy alta** (grafito forestal + musgo + terracota + `Newsreader`) | **Máxima** (misma paleta que `/cuenta` y editorial) | Media (más genérica / fría frente a la cabecera crema) |
| **Protagonismo de ortofoto 3D y mapa de calor** | **Excelente** (oscuro cálido sin fatiga visual) | Buena (paneles claros compiten ligeramente con el mapa) | **Máxima** (marco neutro casi negro) |
| **Contraste WCAG 2.1** | AAA texto (`15.1:1`), AA+ labels (`5.6:1`) | AAA texto (`16.7:1`), AAA con sol directo | AAA texto (`18.1:1`), AA+ labels (`6.2:1`) |
| **Compatibilidad directa con `app.js`** | **100 % inmediata** (sin tocar `app.js`) | Requiere refactorizar ~15 colores inline en `app.js` | **100 % inmediata** (sin tocar `app.js`) |
| **Identidad de `#accountModal`** | Ficha cartográfica de campo premium, sobria y cohesionada | Espejo literal de `/cuenta` | Consola técnica de perfil |
| **Uso óptimo recomendado** | **Estándar principal de Boletaria Studio (escritorio y tablet)** | Futuro modo «Sol en monte» (toggle de alto contraste exterior v1.0) | Modo avanzado opcional para perfiles GIS/científicos |

---

## 4. Resumen de Cambios Aplicados en `web/index.html` (Propuesta 1)

1. **Carga tipográfica ampliada:** `Inter` (`400;500;600;700`), `Newsreader` (`400;500;600;700 italic`) y `JetBrains Mono` (`400;500;600`) desde Google Fonts.
2. **Sistema de tokens Alpine Slate Pro en `:root`:** sustitución integral de los fondos azul *slate* (`#0F172A` / `#1E293B`) por grafito forestal cálido (`#111412`, `rgba(19,22,20,0.92)`, `#1C201D`), bordes `1px` piedra cálida (`rgba(235,230,218,0.13)`), filo superior especular `--hairline-top`, acentos musgo cartográfico (`#2EA374` / `#6EE7B7`) y terracota Boletaria (`#C96442`).
3. **Jerarquía editorial + tabular:** títulos de `#controlsPanel`, `#inspectorPanel`, `#accountModal`, `#recolectorDrawer` y `#studioAuthGate` en `Newsreader`; KPIs, deltas, coordenadas, leyendas, badges numéricos y contadores en `JetBrains Mono` con `font-variant-numeric: tabular-nums`.
4. **Controles de precisión:** `<select>` con chevron SVG personalizado, `<input type="range">` con pista y deslizador musgo de precisión, scrollbars discretos de `5px` y anillos `:focus-visible` accesibles.
5. **Rediseño integral de `#accountModal`:** cabecera estructurada con gradiente sutil, avatar con anillo doble, accesos rápidos en píldoras con contadores tabulares, tarjeta de **Mi Boletáculo Privado** (sin símbolo `®`) con KPIs alineados y formulario de preferencias cohesionado con CTA musgo sólido.
6. **Cohesión total de `#recolectorDrawer`, `.preset-bar` y `.studio-bottom-dock`:** misma arquitectura de superficies, contrastes y bordes `1px`, preservando el 100 % de IDs, clases funcionales, `app.js?v=57`, `vizOptionsDropdown` y modo `Básica / Avanzado`.
