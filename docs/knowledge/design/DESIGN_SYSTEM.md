# Sistema de Diseño de Boletaria (v0.4 → v0.9 → v1.0)

> **Estado:** Fuente de verdad viva del diseño visual, tipográfico y de componentes de **Boletaria** y **Boletaria Studio**.  
> **Última auditoría del repositorio:** extraída directamente de `web/help_editorial.css`, `web/landing.html`, `web/landing_forest_scroll.css`, `web/index.html`, `web/cuenta.html`, `web/ayuda_*.html`, `web/negocio.html`, `web/dev.html`, `web/images/favicon.svg`, `src/boletus_madrid/model/engine.py` y `src/boletus_madrid/reports/audit_pdf.py`.  
> **Tokens exportables a Figma:** [`figma_tokens.json`](./figma_tokens.json) · **Guía Figma e inventario de assets:** [`FIGMA_HANDOFF.md`](./FIGMA_HANDOFF.md) · **Guía de ilustraciones IA:** [`IMAGE_GENERATION_GUIDE.md`](./IMAGE_GENERATION_GUIDE.md).

---

## 1. Identidad Visual, Tono y Evolución

### 1.1 Posicionamiento estético: «Editorial Botánico + Precisión Cartográfica»
Boletaria une dos mundos que normalmente viven separados:
1. **Cuaderno de campo botánico y publicación científica editorial** (en la web pública, guías, Espacio Personal y dosieres PDF): papel crema cálido (`#FAF9F5`), tinta carbón suave (`#191918`), tipografía serif con carácter literario (`Newsreader`), ilustraciones en acuarela y tinta fina sepia sin caja rectangular, y acentos terrosos (terracota `#C96442`, verde musgo `#3B5B46`, marrón sombrero Boletus `#5C3A21`).
2. **Instrumento geoespacial 3D de alta legibilidad** (en **Boletaria Studio** y consola técnica): paneles translúcidos nocturnos en azul pizarra (`#0F172A` con `backdrop-filter: blur(12px)`) que dejan protagonismo absoluto a la ortofoto IGN PNOA y a los mapas de calor de probabilidad de brotación, coronados por la **misma cabecera editorial clara** para garantizar continuidad de marca.

### 1.2 Principios de diseño
- **Sin ruido visual:** el relieve y los datos micológicos mandan; la interfaz acompaña con bordes finos de `1px`, jerarquía clara y cero gradientes neón gratuitos.
- **Rigor accesible:** los indicadores científicos (ROC-AUC, humedad del suelo, TWI, API-25) coexisten con explicaciones en lenguaje natural y modos duales (**Simple** vs **Avanzado** en Studio).
- **Ética y privacidad visibles:** la sostenibilidad forestal y el aislamiento de setales privados se comunican con códigos visuales propios (escudo musgo, avisos de Parque Nacional en rojo claro/carmesí, badges de coto en ámbar).
- **Continuidad web → app → PDF:** todos los entregables (páginas HTML, simuladores SVG, renders móviles y dosieres PDF en `audit_pdf.py`) comparten los mismos tokens de papel, tinta, musgo, terracota y wordmark.

### 1.3 Evolución del sistema de diseño: v0.4 → v0.9 → v1.0

| Etapa | Estado | Hitos visuales y de UX |
|---|---|---|
| **v0.4 (Actual · Beta v0)** | En producción local/piloto | Identidad editorial consolidada (`help_editorial.css`), wordmark tipográfico `Boletar ı a`, 10 avatares circulares Boletus, ilustraciones sticker en acuarela RGBA, showcase 3D en `landing.html`, Studio dual **Simple / Avanzado** (`#studioModeBar`), Espacio Personal con 5 pestañas (`cuenta.html`), simuladores interactivos SVG (`ayuda_microclima.html`, `ayuda_evolucion.html`, `ayuda_privado.html`, `compromiso.html`) y dosieres PDF con paleta espejo. |
| **v0.9 (Pre-lanzamiento / Beta Móvil)** | En preparación | Consolidación de tokens CSS compartidos (eliminar duplicación de `:root` entre `landing.html`, `help_editorial.css`, `index.html` y `dev.html`), ajuste de contraste WCAG AA para `--muted` y botones terracota, librería oficial de componentes en Figma con Variables Light/Studio, integración UI de **Recolector+** y modo táctil móvil/PWA (bottom sheets y botones ≥ 44 px). |
| **v1.0 (Despliegue Nacional + App Móvil)** | Objetivo de lanzamiento | Sistema multi-tema formalizado (`editorial-light`, `studio-dark`, `field-high-contrast` para sol directo en montaña), iconografía vectorial unificada (1.5 px stroke en `24×24`), micro-interacciones accesibles con `prefers-reduced-motion`, biblioteca de ilustraciones v1.0 (cotos de España, estaciones, especies adicionales) y design kit sincronizado Figma ↔ código vía Tokens Studio. |

---

## 2. Paleta de Colores Exacta

### 2.1 Modo Claro Editorial (Web pública, Guías, Cuenta, Simuladores y PDFs)
Extraída de `web/help_editorial.css` (`:root`), `web/landing.html`, `web/cuenta.html` y `src/boletus_madrid/reports/audit_pdf.py`.

| Token lógico | Variable CSS | Hex / RGBA | Uso principal |
|---|---|---|---|
| **Papel / Fondo base** | `--bg` (`--ed-bg`) | `#FAF9F5` | Fondo global de página, texto sobre botones oscuros y papel de dosieres PDF |
| **Superficie tarjeta** | `--surface` | `#FFFFFF` | Cards principales (`term-card`, `ed-card`, `headline-card`, `species-plate`, `sim-card`) |
| **Superficie cálida** | `--surface-warm` | `#F3F0E8` | Footer, `callout`, `paper-card`, barra de pestañas (`cuenta-tabs`, `explorer-tabs`), controles de simuladores |
| **Superficie cálida destacada** | *(pricing featured / evo-current)* | `#FFFDF9` | Tarjeta destacada (`pricing-card.featured`, `evo-step.is-current .evo-card`) |
| **Superficie suave simuladores** | *(local en simuladores)* | `#F6F3EB` / `#FAF8F2` | Cabecera de pasos en simuladores (`sim-steps-bar`, `micro-presets`, `evo-top`) y fondos de gráficos SVG |
| **Borde base** | `--border` (`--ed-border`) | `#E5E1D6` | Divisores `1px`, bordes de tarjetas, cabeceras y tablas (`#DDD6C7` en PDF) |
| **Tinta primaria** | `--text` (`--ed-ink`) | `#191918` | Titulares, texto enfatizado, botones primarios (`btn-primary`), trazos botánicos |
| **Tinta secundaria** | `--text-soft` (`--ed-soft`) | `#4A4843` | Párrafos de lectura, listas, navegación inactiva (`#4A4842` en simuladores) |
| **Tinta atenuada** | `--muted` | `#7A766E` | Pies de foto, labels en mayúsculas, metadatos, fechas (`#6B6860` en controles de simuladores) |
| **Acento Terracota** | `--accent` (`--ed-accent`) | `#C96442` | Eyebrows, enlaces de acción, estado activo de nav/simulador, énfasis en cursiva, botón CTA de auditoría PDF |
| **Terracota hover** | *(hover)* | `#B35434` / `#B55433` | Estado `:hover` de botones terracota (`sim-btn-next`, `btn-terracotta`, `audit-pdf-btn`) |
| **Marrón Boletus** | `--boletus-brown` | `#5C3A21` | **Punto del wordmark** (`.brand-dot`, `favicon.svg`, `splash-dot-target`), borde de `.disclaimer-box`, TOC activo, icono de hallazgo en calendario |
| **Verde Musgo** | `--moss` (`--ed-moss`) | `#3B5B46` | Botones `.btn-moss`, cabecera Studio CTA, zonas óptimas, escudo de privacidad, estado vigente de permisos, radar ganador |
| **Verde Musgo hover** | *(hover)* | `#2F4A39` / `#2F4A38` | `:hover` de `.header-studio-btn` y `.tour-ok-btn` |
| **Azul Océano / Hidrología** | `--blue` | `#3C6E8F` | Indicadores de lluvia/agua, barras pluviométricas, arroyos en mapas topográficos, métrica CV |
| **Peligro / Tóxico / Prohibido** | `--danger` | `#B44332` | `.callout-danger`, botón cerrar sesión/eliminar pin, badges caducados (`#A64438` en PDF) |
| **Fondo alerta peligro** | *(callout-danger)* | `#FBF3F1` | Fondo de avisos críticos de toxicidad/seguridad |
| **Texto alerta peligro** | *(callout-danger)* | `#5E2219` | Texto de alto contraste sobre `#FBF3F1` |
| **Glass cabecera editorial** | `header` | `rgba(250, 249, 245, 0.90)` | Cabecera sticky con `backdrop-filter: blur(14px)` (`0.94` en Studio) |

#### Estados del Calendario Óptimo (`web/cuenta.html`)
- **Óptimo (≥ 60 %):** fondo `#3B5B46`, texto `#FAF9F5`, borde `#3B5B46`.
- **Favorable (35–59 %):** fondo `#F6E4B4`, texto `#4A3A12`, borde `#E4B95A`.
- **Bajo (< 35 %):** fondo `#F0EDE4`, texto `#7A766E`, borde `#E2DDCF`.
- **Previsión +10 días:** borde discontinuo `1.5px dashed #C96442`.
- **Día actual (Hoy):** anillo `box-shadow: 0 0 0 2.5px #C96442, 0 4px 12px rgba(201, 100, 66, 0.24)`.

### 2.2 Modo Oscuro de Boletaria Studio y Consola Técnica (`web/index.html`, `web/dev.html`)
Boletaria Studio emplea una cabecera editorial clara (`66px`) sobre un lienzo cartográfico oscuro para maximizar contraste con ortofotos y capas térmicas.

| Token lógico | Variable CSS | Hex / RGBA | Uso en Studio |
|---|---|---|---|
| **Fondo lienzo mapa** | `--bg` | `#0F172A` | Base del viewport de MapLibre (`#0B1220` en `dev.html`) |
| **Panel flotante glass** | `--panel` | `rgba(15, 23, 42, 0.90)` | `.panel`, `.inspector`, `.preset-bar`, `.studio-mode-bar` con `blur(12px)` |
| **Sub-tarjeta / Input** | *(rgba slate-800)* | `rgba(30, 41, 59, 0.85)` / `#1E293B` | Inputs, selects, `.stat-card`, `.fc-box`, `.sector-btn`, pestañas |
| **Borde Studio** | `--border` | `rgba(148, 163, 184, 0.22)` | Separadores y bordes de paneles/controles (`0.35` en botones activos) |
| **Texto primario Studio** | `--text` | `#F1F5F9` (`#F8FAFC` inputs) | Títulos de panel, valores principales, etiquetas activas |
| **Texto secundario Studio** | *(inline)* | `#CBD5E1` | Descripciones técnicas, cuerpo del inspector, leyendas |
| **Texto atenuado Studio** | `--muted` | `#94A3B8` | Labels uppercase, subtítulos, metadatos |
| **Esmeralda activo** | `--accent` | `#10B981` | CTA principal de acceso, KPIs positivos, perímetro zona activa, serie principal +10d |
| **Esmeralda claro (texto)** | *(inline)* | `#6EE7B7` / `#34D399` | Texto sobre tintes esmeralda (`rgba(16, 185, 129, 0.18)`), badges OK |
| **Ámbar / Coto regulado** | `--warn` | `#F59E0B` / `#FBBF24` | Cotos regulados, `.limit-box`, permisos requeridos, zonas futuras (`#FDE68A` texto) |
| **Rojo / Prohibido / Error** | `--danger` | `#EF4444` / `#FF4D4F` | Parque Nacional prohibido, botón eliminar pin, avisos de error (`#FCA5A5` / `#FECACA` texto) |
| **Azul cielo / GPS / Mejora** | *(sky)* | `#38BDF8` / `#93C5FD` | Botón GPS, sectores en mejora (+10d), lluvia en gráfica, tooltips `?` |
| **Oro / Chincheta hallazgo** | *(pin found)* | `#FACC15` | Chincheta de hallazgo confirmado en mapa (halo `rgba(250, 204, 21, 0.28)`) |

### 2.3 Escalas de Color del Mapa y Probabilidad (`src/boletus_madrid/model/engine.py` + `web/index.html`)

#### A. Idoneidad Boletus y Hábitat Estático (`_SUITABILITY_STOPS` · 0–100 %)
Barra CSS en Studio (`.legend-bar`): `linear-gradient(90deg, rgba(56,72,92,0.5), #d99b26, #ea580c, #10b981, #05f5af)`

| Parada normalizada | RGB (Hex) | Alfa (0–255) | RGBA | Interpretación en campo |
|---:|---|---:|---|---|
| `0.00` (0 %) | `#000000` | `0` | `rgba(0, 0, 0, 0.00)` | Nulo / transparente |
| `0.12` (12 %) | `#38485C` | `55` | `rgba(56, 72, 92, 0.22)` | Muy bajo (pizarra tenue) |
| `0.32` (32 %) | `#D99B26` | `145` | `rgba(217, 155, 38, 0.57)` | Bajo–moderado (ocre dorado) |
| `0.55` (55 %) | `#EA580C` | `185` | `rgba(234, 88, 12, 0.73)` | Medio–activo (naranja quemado) |
| `0.75` (75 %) | `#10B981` | `210` | `rgba(16, 185, 129, 0.82)` | Alto / óptimo (verde esmeralda) |
| `1.00` (100 %) | `#05F5AF` | `235` | `rgba(5, 245, 175, 0.92)` | Pico máximo (menta luminosa) |

#### B. Humedad del Suelo y TWI (`_MOISTURE_STOPS`)
| Parada | Hex | RGBA | Significado |
|---:|---|---|---|
| `0.00` | `#B45309` | `rgba(180, 83, 9, 0.67)` | Muy seco / cresta drenada |
| `0.35` | `#EAB308` | `rgba(234, 179, 8, 0.67)` | Seco–moderado |
| `0.60` | `#22C55E` | `rgba(34, 197, 94, 0.73)` | Humedad equilibrada |
| `0.82` | `#0EA5E9` | `rgba(14, 165, 233, 0.78)` | Húmedo / vaguada |
| `1.00` | `#2563EB` | `rgba(37, 99, 235, 0.86)` | Saturación / cauce |

#### C. Temperatura del Suelo (`_TEMP_STOPS`, 2 °C a 24 °C)
- `0.00`: `#3B82F6` (`rgba(59, 130, 246, 0.73)`) frío/helada → `0.35`: `#10B981` (`rgba(16, 185, 129, 0.69)`) óptimo fresco → `0.65`: `#F59E0B` (`rgba(245, 158, 11, 0.73)`) templado → `1.00`: `#DC2626` (`rgba(220, 38, 38, 0.80)`) cálido/estrés térmico.

#### D. Radiación Solar Diaria (`_SOLAR_STOPS`, 1,5 a 7,0 kWh/m²) y Sombras en Vivo (`sun_instant`)
- Radiación diaria: `0.00` `#0F172A` (α 200) → `0.40` `#475569` (α 150) → `0.70` `#FACC15` (α 170) → `1.00` `#F97316` (α 205).
- Sombras instantáneas (`sun_instant`): sol directo (`> 0.45`) `#FDE047` (α 0–120) vs sombra orográfica `#0F172A` (α 35–185).

#### E. Zonificación Legal y Semáforo de Factores en Inspector
- **Capa legal (`legal`):** Libre `#22C55E` (α 155) · Coto regulado `#F59E0B` (α 235) · Prohibido / Parque Nacional `#EF4444` (α 240).
- **Barras de los 8 factores (`web/app.js`):** `< 35 %` `#EF4444` (rojo limitante) · `35–64 %` `#F59E0B` (ámbar) · `≥ 65 %` `#10B981` (esmeralda).
- **Pills de referencias geográficas en mapa (`web/index.html` + `app.js`):** Picos `#F97316` / `#FED7AA` · Puertos `#FACC15` / `#FEF08A` · Pueblos `#38BDF8` / `#BAE6FD` · Curvas de nivel cada 100 m `#FEF3C7`.

### 2.4 Contraste WCAG 2.1 y Reglas de Uso
Ratios calculados matemáticamente sobre los valores hex reales del repositorio:

| Combinación | Primer plano / Fondo | Ratio | Nivel WCAG 2.1 | Regla de uso |
|---|---|---:|---|---|
| Tinta primaria sobre papel | `#191918` / `#FAF9F5` | **16.70:1** | AAA | Cuerpo, titulares, botones oscuros |
| Tinta secundaria sobre papel | `#4A4843` / `#FAF9F5` | **8.67:1** | AAA | Párrafos largos y listas |
| Marrón Boletus sobre papel | `#5C3A21` / `#FAF9F5` | **9.57:1** | AAA | Punto wordmark, bordes de aviso |
| Musgo sobre papel (y viceversa) | `#3B5B46` / `#FAF9F5` | **7.19:1** | AAA | Botones `.btn-moss`, badges activos, KPIs |
| Azul océano sobre papel | `#3C6E8F` / `#FAF9F5` | **5.22:1** | AA | Métricas de lluvia/CV y leyendas |
| Alerta texto sobre fondo peligro | `#5E2219` / `#FBF3F1` | **11.17:1** | AAA | `.callout-danger` |
| Peligro sobre fondo peligro | `#B44332` / `#FBF3F1` | **5.06:1** | AA | Bordes y botones destructivos |
| Favorable calendario | `#4A3A12` / `#F6E4B4` | **8.75:1** | AAA | Celdas favorables 35–59 % |
| Terracota sobre papel / blanco | `#C96442` / `#FAF9F5` (`#FFF`) | **3.70:1** (`3.90:1`) | AA-Large | Usar en texto grande/negrita, eyebrows con peso 600 o bordes; para texto pequeño interactivo en v1.0, oscurecer a `#B35434` (4.68:1) |
| Tinta atenuada sobre papel | `#7A766E` / `#FAF9F5` | **4.29:1** | AA-Large | Solo metadatos secundarios; en v1.0 ajustar a `#6B6860` (5.29:1) para AA completo |
| Texto Studio sobre panel | `#F1F5F9` / `#0F172A` | **16.30:1** | AAA | Todo texto base en Studio |
| Muted Studio sobre panel | `#94A3B8` / `#0F172A` | **6.96:1** | AA | Etiquetas y subtítulos en Studio |
| Esmeralda claro sobre panel | `#6EE7B7` / `#0F172A` | **11.71:1** | AAA | Valores y estados activos en Studio |
| Texto oscuro sobre CTA Esmeralda | `#022C22` / `#10B981` | **5.97:1** | AA | `.gate-primary-btn`, `#mapNotice.ok` |

---

## 3. Tipografía y Construcción del Wordmark

### 3.1 Familias tipográficas y carga en Google Fonts
Todas las páginas editoriales y Boletaria Studio cargan exactamente dos familias desde Google Fonts, más una tercera monoespaciada en `dev.html` (y fallback del sistema en códigos QR de `cuenta.html`):

```html
<!-- Editorial + Studio (landing.html, index.html, ayuda_*.html, qa.html, negocio.html, compromiso.html) -->
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400;1,6..72,700&display=swap" rel="stylesheet" />

<!-- Espacio Personal (cuenta.html) añade Inter 700 -->
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400;1,6..72,700&display=swap" rel="stylesheet" />

<!-- Consola técnica (dev.html) añade JetBrains Mono 400/500/600 -->
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400;1,6..72,700&display=swap" rel="stylesheet" />
```

| Rol | Familia principal | Stack de fallback | Uso |
|---|---|---|---|
| **Display / Editorial Serif** | `Newsreader` (Optical size `6..72`) | `Georgia, "Times New Roman", serif` | Wordmark, H1–H3 editoriales, cifras KPI de impacto (`headline-num`, `model-kpi-val`, `pricing-price`), nombres de zonas, preguntas Q&A, TOC activo en cursiva |
| **UI / Lectura Sans** | `Inter` | `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif` | Cuerpo de texto, navegación, botones, formularios, todos los paneles de Boletaria Studio, etiquetas uppercase |
| **Código / Coordenadas Mono** | `JetBrains Mono` (`dev.html`) | `ui-monospace, SFMono-Regular, Menlo, Consolas, monospace` | Códigos de permiso QR (`.permit-code`), métricas/tablas numéricas técnicas, etiquetas `<code>` |

> **Números tabulares (`font-variant-numeric: tabular-nums`):** obligatorios en contadores animados (`forest-arrow-counter`), porcentajes comparativos en simuladores (`.sim-metric-val`, `.micro-kpi strong`) y tablas de datos/coordenadas (`.num, .mono` en `dev.html`). En v1.0 se extenderá a todos los KPIs de Studio (`stat-val`, `cal-pct`, `topSectors`).

### 3.2 Jerarquía Tipográfica (H1–H6, Cuerpo y Etiquetas)

| Nivel / Rol | Familia | Tamaño | Peso | Line-height | Letter-spacing | Ejemplos en el repo |
|---|---|---:|---:|---:|---:|---|
| **Display Hero Landing (H1)** | `Newsreader` | `clamp(36px, 4.6vw, 56px)` | `400` (`em` italic terracota) | `1.09` | `-0.025em` | `landing.html` `.hero h1` |
| **Hero Editorial (H1)** | `Newsreader` | `clamp(30px, 4vw, 44px)` | `400` | `1.14` | `-0.02em` | `help_editorial.css` `.hero h1` |
| **KPI Destacado** | `Newsreader` | `46px` (`small` `22px`) | `500` | `1.00` | `-0.02em` | `.headline-num` |
| **Sección Landing (H2)** | `Newsreader` | `clamp(26px, 3vw, 34px)` | `400` | `1.20` | `-0.02em` | `landing.html` `.section-head h2` |
| **Sección Editorial (H2)** | `Newsreader` | `28px` | `500` | `1.24` | `-0.015em` | `help_editorial.css` `main h2`, `cuenta.html` `.panel-head h2` |
| **Subsección / Card (H3)** | `Newsreader` | `20px`–`22px` | `500` | `1.20`–`1.30` | `-0.015em` | `main h3`, `.pillar-card h3`, `.zone-card h3`, `.forest-caption-card h3` |
| **Título Card compacta (H4)** | `Newsreader` | `17px`–`19px` | `500` | `1.24`–`1.30` | `0` | `.term-card > strong`, `.evo-card h3`, `.forest-spot-name`, `.permit-card h3` |
| **Lead / Entradilla** | `Inter` | `16px`–`16.5px` | `400` | `1.65` | `0` | `.hero-lead`, `.hero p` |
| **Cuerpo Editorial (H5/Body)** | `Inter` | `14.5px` | `400` | `1.72` | `0` | `help_editorial.css` `p, li` |
| **Cuerpo Card / UI** | `Inter` | `13.5px`–`14px` | `400`–`500` | `1.55`–`1.60` | `0` | `.term-card p`, `.nav-links a`, `.btn-primary` |
| **Título Panel Studio (H6/UI)** | `Inter` | `16px` | `700` | `1.25` | `0` | `index.html` `.panel h1` / `.inspector h1` |
| **UI Densa Studio** | `Inter` | `11.5px`–`13px` | `400`–`600` | `1.40`–`1.50` | `0` | `.sector-btn`, `.factor-row`, `.tech-body` |
| **Eyebrow / Kicker / Label** | `Inter` | `10.5px`–`11.5px` | `600` | `1.20` | `+0.08em` a `+0.11em` | `.eyebrow`, `.hero-eyebrow`, `th`, `.footer-col h3`, `label` (uppercase) |
| **Código / Monospace** | `JetBrains Mono` / `ui-monospace` | `12px`–`12.5px` | `400`–`500` | `1.40` | `0` | `code`, `.permit-code`, `.mono` |

### 3.3 Construcción del Wordmark `Boletar ı a` y Favicon
El logotipo de Boletaria es 100 % tipográfico y expresa el cruce entre tradición botánica (*Boletus* + *-aria*) e Inteligencia Artificial (*ia*):

```html
<span class="brand-title" aria-label="Boletaria">
  Boletar<em class="brand-ia"><span class="brand-i">ı<span class="brand-dot" aria-hidden="true"></span></span>a</em>
</span>
```

**Anatomía exacta (en `help_editorial.css`, `landing.html`, `index.html` y `favicon.svg`):**
1. **Base (`Boletar`):** `Newsreader`, `font-weight: 500`, `letter-spacing: -0.025em`, `line-height: 1`, tamaño `32px` en cabecera (`26px` en footer y mobile `< 920px`; `clamp(46px, 7vw, 72px)` en el splash animado de Studio).
2. **Sufijo IA (`ıa`):** `<em class="brand-ia">` en `Newsreader`, **`font-weight: 700`**, **`font-style: italic`**. La letra `i` usa el carácter Unicode **Latin Small Letter Dotless I (`ı`, `U+0131`)** para sustituir su punto nativo por un punto geométrico controlado.
3. **El punto del sombrero (`.brand-dot`):**
   - Geometría: círculo perfecto `width: 0.18em; height: 0.18em; border-radius: 50%` posicionado en `top: -0.02em; left: 0.28em` sobre `.brand-i` (`position: relative`).
   - **Color real en producción pública y Studio:** `#5C3A21` (`--boletus-brown`, el marrón castaño del sombrero del *Boletus edulis*, documentado explícitamente en `web/qa.html` y en `web/images/favicon.svg`: `<circle cx="48" cy="21" r="5.5" fill="#5C3A21"/>`).
   - **Variante técnica/oscura (`web/dev.html`):** usa `background: var(--terra)` (`#C96442`, terracota rojizo) para mejorar visibilidad sobre fondo oscuro `#0B1220` con texto `#FAF9F5`.
   - **Regla de marca v1.0:** sobre fondos claros (`#FAF9F5`, `#FFFFFF`, `#F3F0E8`), usar siempre `#5C3A21` (marrón Boletus); sobre fondos oscuros (`#0F172A`, `#0B1220`), usar `#C96442` (terracota) para mantener luminancia y contraste.
4. **Animación de entrada (`#studioBrandSplash` en `web/index.html`):** comienza mostrando la inicial `B` + revelación horizontal (`clip-path: inset(...)`) de `oletarıa` y un rebote elástico (`splashDotWiggle`, `0.72s cubic-bezier(0.28, 0.08, 0.2, 1)`) del punto `#5C3A21`, con soporte nativo para `prefers-reduced-motion: reduce`.
5. **Monograma / Favicon (`web/images/favicon.svg`):** cuadrado `64×64` con radio `14px`, fondo `#FAF9F5`, borde `2px #E5E1D6`, letra `B` en Georgia `40px #191918` y punto satélite `r="5.5"` en `#5C3A21` en `(48, 21)`.

---

## 4. Retículas, Espaciado, Radios, Sombras y Breakpoints

### 4.1 Contenedores y Retículas
- **Landing (`web/landing.html`):** `.container` con `max-width: 1120px`, padding lateral `36px` (`20px` en `< 920px`). Hero en 2 columnas (`1.02fr 0.98fr`, `gap: 48px`), strip de métricas (`3` cols), pilares (`3` cols, `gap: 22px`), zonas y guías (`2` cols, `gap: 18px`).
- **Páginas editoriales con índice (`web/help_editorial.css`):** `.hero` y `.layout` con `max-width: 1080px`, padding lateral `32px`. `.layout` en 2 columnas: TOC sticky izquierdo de `205px` + contenido fluido `minmax(0, 1fr)` con `gap: 56px`. Hero split en `minmax(0, 1.04fr) minmax(300px, 0.96fr)` con `gap: 40px`.
- **Pricing (`negocio.html`):** `.pricing-grid` de `4` columnas (`2` cols en `≤ 980px`, `1` col en `≤ 720px`).
- **Evolución (`ayuda_modelo.html`):** `.evo-track` de `3` columnas (`2` cols en `≤ 760px`, `1` col en `≤ 520px`).
- **Avatares (`cuenta.html`, `index.html`):** `5` columnas (`2` cols en `≤ 960px` / `≤ 720px`).
- **Calendario (`cuenta.html`):** `.cal-layout` en `minmax(0, 1.7fr) minmax(0, 1fr)` (`gap: 24px`), grilla interna de `7` columnas (`gap: 6px`).
- **Boletaria Studio (`index.html`):** viewport fijo `100vw × calc(100vh - 66px)`. Panel izquierdo `316px` (`--panel-space: 330px`) y panel Inspector derecho `320px` (`--inspector-space: 334px`), colapsables mediante `transform` mientras los controles de MapLibre desplazan su margen dinámicamente (`calc(var(--inspector-space) + 12px)`). En `≤ 1050px`, ambos paneles estrechan a `265px`.

### 4.2 Escala de Espaciado (base `4px`)
| Token | Valor | Usos típicos en el repo |
|---|---:|---|
| `space.1` | `4px` | Padding interno de pills/tabs, separaciones micro |
| `space.2` | `8px` | Gaps de botones compactos, inputs, badges (`gap: 6px–8px`) |
| `space.3` | `12px` | Margen entre párrafos, paddings de KPIs compactos, separación de paneles Studio (`12px` del borde) |
| `space.4` | `16px` | Padding interno de `.panel` (`15px`), `.term-card`, filas de tabla |
| `space.5` | `20px` | Padding móvil de contenedores, gaps entre enlaces de navbar |
| `space.6` | `24px` | Padding de cards editoriales (`pillar-card`, `ed-card`, `sim-card`), `gap` en `account-grid` |
| `space.8` | `32px` | Padding lateral de `.hero` / `.layout`, `gap` de `.footer-grid` |
| `space.9` | `36px` | Padding lateral de `header` y `.container` de landing |
| `space.12` | `48px` | Separación vertical entre secciones (`main section`), gap del hero landing |
| `space.16` | `64px` | Padding vertical de bloques (`section.block`) y cierre inferior móvil |

### 4.3 Radios de Borde (`border-radius`)
| Token | Valor | Componentes |
|---|---:|---|
| `radius.xs` | `4px` | `code`, `.bar-wrap`, `.contour-pill`, botones `del-pin`, escala MapLibre |
| `radius.sm` | `6px`–`8px` | Inputs/selects Studio (`6px`), `.fc-box`, `.stat-card`, `.callout` (`0 8px 8px 0`), `.sim-field select` |
| `radius.md` | `10px`–`12px` | `.term-card`, `table`, `.panel`/`.inspector` Studio (`12px`), `.qa-item`, `.predict-pill`, `.cal-cell`, `.explorer-tabs` |
| `radius.lg` | `14px`–`16px` | `.pillar-card`, `.zone-card`, `.guide-card`, `.paper-card`, `.pricing-card`, `.evo-card`, `.ed-card`, `.sim-card`, `.tour-modal` |
| `radius.xl` | `18px`–`20px` | `.forest-stage`, `.profile-hero-card`, `.sim-shell`, `.micro-shell`, `.evo-shell`, `.account-modal`, `.auth-gate-modal` |
| `radius.pill` | `999px` | Botones primarios/secundarios, `.preset-bar`, `.studio-mode-bar`, `.forest-step-pills`, chips de usuario, badges |
| `radius.full` | `50%` | Avatares circulares, `.brand-dot`, flechas circulares 3D, números de paso |

### 4.4 Sombras y Elevación
| Nivel | Valor CSS | Uso |
|---|---|---|
| **Editorial sutil (hover/tab)** | `0 2px 8px rgba(25, 25, 24, 0.06)` | Pills y tabs activos (`forest-step-pill.is-active`, `cuenta-tab.active`) |
| **Editorial tarjeta elevada** | `0 10px 30px rgba(25, 25, 24, 0.05)` | `.profile-hero-card`, `.sim-shell`, `.micro-shell`, `.evo-shell` |
| **Editorial stage / flotante** | `0 14px 36px rgba(25, 25, 24, 0.06)` | `.forest-stage`, `.forest-caption-card` (`0 10px 28px rgba(25,25,24,0.08)`) |
| **Acento Terracota / Musgo** | `0 8px 24px rgba(201, 100, 66, 0.08)` / `0 8px 22px rgba(59, 91, 70, 0.16)` | `.pricing-card.featured`, `.profile-avatar-xl`, `.forest-spot-card--win` |
| **Sticker editorial (drop-shadow)** | `drop-shadow(0 10px 20px rgba(25, 25, 24, 0.08))` | Ilustraciones transparentes en `ayuda_modelo.html`, `ayuda_privado.html`, `cuenta.html` |
| **Studio panel flotante** | `0 12px 32px rgba(0, 0, 0, 0.45)` | `.panel`, `.inspector` |
| **Studio pill flotante** | `0 8px 24px rgba(0, 0, 0, 0.40)` | `.preset-bar`, `.studio-mode-bar`, `.reopen-btn` |
| **Studio modal / gate** | `0 28px 80px rgba(0, 0, 0, 0.65)` | `.auth-gate-modal`, `.account-modal` (`0 28px 72px rgba(0,0,0,0.62)`) |

### 4.5 Breakpoints Responsivos Reales
| Breakpoint | Reglas clave en el repo |
|---:|---|
| `1100px` | `header` Editorial reduce padding a `12px 20px` y hace `flex-wrap: wrap` bajando `.nav-links` a `order: 3; width: 100%` |
| `1050px` | Studio reduce paneles a `265px`, oculta `.studio-version-pill`, mueve `.preset-bar` a `bottom: 12px` y `.studio-mode-bar` a `bottom: 58px` |
| `980px` | `.pricing-grid` pasa de 4 a 2 columnas; `.forest-radar-panel` estrecha a `min-width: 330px` |
| `960px` | `cuenta.html`: `.profile-hero-card`, `.account-grid`, `.cal-layout`, `.permit-list`, `.rec-grid` pasan a 1 columna; `.avatar-grid` a 2 columnas |
| `920px` | Breakpoint principal tablet/móvil: `.hero-split`, `.layout`, `.pillars`, `.zones-grid`, `.guides-grid`, `.footer-grid` pasan a 1 columna; `nav.toc` pasa a `static`; `.forest-stage` apila canvas (`340px`), caption y radar |
| `760px` / `720px` | `.evo-track` pasa a 2 cols (`≤ 760px`); `.brand-title` baja a `26px`; `.papers-dual`, `.biz-grid`, `.pricing-grid`, `.sim-controls`, `.sim-kpis`, `.tour-body` pasan a 1 col; `nav-links` se oculta en Studio (`≤ 720px`) |
| `680px` | Editorial oculta `.nav-links` y `.header-user-name` (solo avatar circular en `.header-user-chip`) |
| `640px` / `560px` / `520px` | Móvil estrecho: `.forest-canvas-wrap` `280px`, `.forest-step-pill-label` oculto (solo números `1/2/3`), `.evo-track` 1 col, `.cal-cell` `min-height: 52px` |

---

## 5. Catálogo de Componentes

1. **Navbar Editorial Sticky (`header` / `header.site-header`):** altura `~66px`, fondo `rgba(250,249,245,0.90)` con `blur(14px)`, wordmark izquierdo, 4 enlaces centrales (`Tecnología`, `Preguntas frecuentes`, `Nuestro compromiso`, `Inversores`) con subrayado activo `1.5px solid #C96442`, y bloque derecho con chip de usuario/acceso + CTA `Boletaria Studio` (negro tinta `#191918` en web editorial, verde musgo `#3B5B46` dentro de Studio).
2. **Hero Editorial y Hero Split (`.hero`, `.hero-split`):** versión texto completo o 2 columnas con ilustración sticker transparente a la derecha sin caja (`background: transparent; border: none; max-height: 410–430px`) y eyebrow uppercase terracota.
3. **Tarjetas Editoriales:**
   - `.pillar-card`: icono SVG `44×44` sobre fondo `#F3F0E8` + título `Newsreader 21px` + link terracota.
   - `.zone-card`: perfil topográfico SVG inline (`112px` alto) con tag de cumbre flotante + región en musgo + pie con altitud y CTA.
   - `.headline-card`: gran cifra `Newsreader 46px` coloreada por dominio (`moss`, `accent`, `blue`, `text`).
   - `.paper-card` y `.paper-cta`: superficie `#F3F0E8` con badge uppercase y doble acción (Leer / Descargar PDF).
   - `.pricing-card` (+ `.featured`): comparativa 4 planes con plan recomendado resaltado en borde `#C96442` y fondo `#FFFDF9`.
   - `.species-plate`: lámina botánica a doble columna con dibujo vectorial SVG sobre `#FAF9F5` + tira fotográfica `2×2` + pills de parámetros `.sp-tag`.
   - `.qa-item`: acordeón nativo `<details>/<summary>` con indicador `+` / `−` y borde activo en `#C96442`.
   - `.evo-step` / `.evo-card` + `.evo-infinity`: línea temporal evolutiva (`v0.0` → `v0.4 Actual` → `v1.0` → `∞`) con rail, nodo circular, badge pill e ilustración transparente sobre halo radial `#F5F1E7`.
4. **Simuladores Interactivos (4 patrones armonizados):**
   - **Showcase 3D Bosque (`landing_forest_scroll.css/js`):** canvas 3D procedural HTML5, pills de paso `1/2/3`, flechas `← / →`, tarjeta narrativa glass (`.forest-caption-card`), doble radar SVG de 5 ejes (`.forest-spot-card--win` en `#3B5B46` vs `--dry` en `#C96442`) y pill de hallazgo *Boletus edulis*.
   - **Microclima 3D (`ayuda_microclima.html`):** presets pill + corte transversal SVG reactivo + 3 controles segmentados (`Orientación`, `TWI`, `FCC`) + 4 KPIs tabulares.
   - **Evolución +10d (`ayuda_evolucion.html`):** fases `1–4` + selector de escenario futuro (`Humedad estable`, `Viento norte seco`, `Helada temprana`) + gráfica SVG de barras de lluvia `#3C6E8F` y curva de probabilidad `#C96442`.
   - **Boletáculo Privado (`ayuda_privado.html`):** pasos `1–4` + mapa topográfico SVG con arcos de resonancia y tira de 4 tarjetas delta (`.sim-delta.up / soft-up / down / flat`).
   - **Sostenibilidad 10 años (`compromiso.html`):** `.sim-card` con presets pill, sliders `accent-color: #C96442`, 3 KPIs y gráfica SVG multianual.
5. **Barra Flotante Simple / Avanzado de Studio (`.studio-mode-bar`):** anclada en `bottom: 14px; left: 50%` (espejo visual de `.preset-bar` superior), cápsula `border-radius: 999px`, fondo `rgba(15,23,42,0.90)` + `blur(12px)`, etiqueta `VISTA` (`10.5px` uppercase `#94A3B8`) y switch segmentado `Simple | Avanzado` con estado activo en `rgba(16,185,129,0.20)` + borde `#10B981` + texto `#6EE7B7`. Persiste en `localStorage` (`boletaria_studio_mode_v1`) y gobierna `#mapShell.studio-mode-simple` ocultando `.studio-advanced-only` y revelando `.simple-guide-card` (`.studio-simple-only`).
6. **Pills, Badges y Estados:** `.version-pill`, `.studio-sidebar-badge`, `.meta-pill` (`active` / `accent`), `.badge-ok / warn / ban`, `.permit-badge` (`vigente` / `caducado` / `muestra`), `.coto-pill` (`coto` / `prohibited`), `.lm-pill` (`peak` / `pass` / `city`), `.boost-pill`.
7. **Modales Híbridos de Studio:**
   - **Acceso y Cuenta (`#studioAuthGate`, `#accountModal`):** tema oscuro Studio `#0F172A`, selector circular de 10 avatares (`.avatar-picker-grid`), KPIs privados y atajos a `/cuenta`.
   - **Recorrido rápido (`#tourPopup`):** modal **editorial claro** (`#FAF9F5`) dentro de Studio con ilustración `boletus_profesor.png` sin caja y 4 pasos numerados en musgo/terracota.
8. **Footer Global 3 Columnas (`footer.site-footer`):** fondo `#F3F0E8`, borde superior `1px solid #E5E1D6`, grilla `1.5fr 1fr 1fr` (`Brand + descripción` · `Plataforma` · `Campo y Ética / Guías`), caja legal obligatoria `.footer-disclaimer` en `#FAF9F5` con advertencia de seguridad micológica, y barra inferior `.footer-bottom`.

---

## 6. Checklist de Evolución hacia v1.0

- [ ] **Unificar tokens CSS en un único archivo `web/tokens.css`:** eliminar las definiciones repetidas de `:root` entre `landing.html`, `help_editorial.css`, `index.html` y `dev.html`.
- [ ] **Remediar accesibilidad WCAG AA (≥ 4.5:1) en texto pequeño:** oscurecer `--muted` de `#7A766E` (`4.29:1`) a `#66625A` (`5.85:1`) y crear `--accent-text: #B35434` (`4.68:1`) para enlaces/botones terracota con texto `< 18px`.
- [ ] **Extender `font-variant-numeric: tabular-nums`** a todos los porcentajes, alturas, coordenadas y KPIs de Studio y `cuenta.html`.
- [ ] **Sistema de iconos vectoriales unificado:** sustituir emojis residuales (ej. `🔒` en `.guest-veil-badge`, iconos en `cuenta.html`) por SVG monocromos coherentes (`24×24`, trazo `1.5px`, `stroke-linecap="round"`).
- [ ] **Navegación móvil completa (hamburguesa / bottom bar):** hoy `.nav-links` desaparece en `≤ 680px` sin menú desplegable alternativo.
- [ ] **Targets táctiles ≥ 44×44 px en Studio móvil:** ampliar `.preset-btn`, `.studio-mode-btn`, `.panel-toggle-btn` y controles del calendario para uso real con dedos fríos en montaña.
- [ ] **Modo de alto contraste exterior («Sol en monte»):** variante de Studio v1.0 con paneles claros de alto contraste o texto reforzado para lectura bajo luz solar directa en móvil.
- [ ] **Estados de foco accesibles (`:focus-visible`):** añadir anillos de foco explícitos (`2px solid var(--accent)` con `outline-offset: 2px`) en todos los botones, tabs y controles interactivos.
- [ ] **Sincronización continua Figma ↔ Código:** importar [`figma_tokens.json`](./figma_tokens.json) con Tokens Studio y versionar cambios de tokens junto con los PRs de frontend.
