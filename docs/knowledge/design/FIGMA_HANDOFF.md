# Guía de Montaje en Figma e Inventario de Assets (Boletaria)

> Esta guía permite abrir, reconstruir y evolucionar todo el sistema de diseño de **Boletaria** en **Figma** desde cero hasta la **v1.0**, partiendo directamente de los tokens reales de [`figma_tokens.json`](./figma_tokens.json) y de los 32 assets verificados en `web/images/`.

---

## 1. Preparación e Importación Paso a Paso en Figma

### Paso 1: Crear el archivo maestro y habilitar las tipografías
1. Crea un archivo en Figma llamado **`Boletaria — Design System & Product (v0.4 → v1.0)`**.
2. Verifica que las tres familias de Google Fonts estén disponibles en Figma (vienen preinstaladas en Figma Web y Figma Desktop; si trabajas offline, instálalas en macOS vía Font Book):
   - **`Newsreader`** (Optical Size `6..72`, pesos `400`, `500`, `600`, `700 Italic`).
   - **`Inter`** (pesos `400`, `500`, `600`, `700`).
   - **`JetBrains Mono`** (pesos `400`, `500`, `600`).

### Paso 2: Importar `figma_tokens.json` con Tokens Studio for Figma
1. En Figma, abre **Resources → Plugins → `Tokens Studio for Figma`** (gratuito para importación local JSON).
2. Selecciona **New empty file** o **Load stored document → JSON**.
3. Abre la pestaña **`{}` JSON** (o **Tools → Load from file**) y pega/importa el archivo:
   - `docs/knowledge/design/figma_tokens.json`
4. Comprueba que aparezcan los grupos raíz:
   - `color` (`editorial`, `brand`, `semantic`, `mapScales`)
   - `typography` (`fontFamily`, `fontWeight`, `styles`)
   - `spacing` (+ `spacing.layout`)
   - `borderRadius`
   - `boxShadow`
   - `studio`
5. Haz clic en **Styles & Variables → Export styles & variables to Figma**:
   - Activa **Color styles / Color variables** (`color.*` y `studio.*`).
   - Activa **Text styles** (`typography.styles.*`).
   - Activa **Effect styles** (`boxShadow.*`).
   - Activa **Number variables** (`spacing.*`, `borderRadius.*`).

### Paso 3: Configurar Variables Locales (Modes: `Editorial Light` vs `Studio Dark`)
Para diseñar pantallas híbridas y preparar la v1.0 (incluyendo app móvil), crea una colección de **Figma Variables** llamada **`Surface & Semantic`** con dos modos iniciales (y un tercer modo futuro `Field High-Contrast`):

| Variable Figma | Modo `Editorial Light` | Modo `Studio Dark` |
|---|---|---|
| `bg/canvas` | `#FAF9F5` | `#0F172A` |
| `bg/surface` | `#FFFFFF` | `rgba(15, 23, 42, 0.90)` |
| `bg/surface-subtle` | `#F3F0E8` | `#1E293B` |
| `border/default` | `#E5E1D6` | `rgba(148, 163, 184, 0.22)` |
| `text/primary` | `#191918` | `#F1F5F9` |
| `text/secondary` | `#4A4843` | `#CBD5E1` |
| `text/muted` | `#7A766E` *(v1.0: `#6B6860`)* | `#94A3B8` |
| `accent/primary` | `#C96442` | `#10B981` |
| `accent/primary-text` | `#B35434` | `#6EE7B7` |
| `accent/forest` | `#3B5B46` | `#10B981` |
| `status/warn` | `#C48A34` | `#F59E0B` |
| `status/danger` | `#B44332` | `#EF4444` |
| `wordmark/dot` | `#5C3A21` | `#C96442` |

### Paso 4: Construir el componente Wordmark `Boletar ı a` en Figma
Para replicar el logotipo tipográfico al píxel sin rasterizar:
1. Crea un **Auto Layout Frame** horizontal (`gap: 0`, `align: baseline`) llamado `Brand / Wordmark`.
2. Texto 1: `Boletar` — `Newsreader Medium (500)`, `32px`, `line-height: 100%`, `letter-spacing: -2.5%`, color `text/primary`.
3. Crea un sub-frame `ia` (no Auto Layout o con `Absolute position` para el punto):
   - Texto 2: `ıa` (copiar el carácter sin punto `ı` `U+0131` + `a`) — `Newsreader Bold Italic (700)`, `32px`, `line-height: 100%`, `letter-spacing: -2.5%`.
   - Elipse `brand-dot`: `5.76 × 5.76 px` (`0.18em` a `32px`), rellena de `#5C3A21` (en claro) o `#C96442` (en oscuro), colocada centrada-derecha sobre el asta inclinada de la `ı` (`top: -0.6px`, `left: 9px` respecto al glifo `ı`).
4. Crea 3 variantes (`Size=Header 32`, `Size=Footer 26`, `Size=Splash 64`) × 2 temas (`Theme=Light`, `Theme=Dark`).

---

## 2. Estructura Recomendada de Páginas y Frames en Figma (v1.0)

Organiza el documento maestro en 8 páginas numeradas para mantener paridad 1:1 con el repositorio:

| Página Figma | Contenido y Frames principales | Tamaños de Frame recomendados |
|---|---|---|
| `00 · Cover & Changelog` | Portada con wordmark, estado actual (`v0.4 → v1.0`), enlaces a docs del repo | `1920 × 1080` |
| `01 · Foundations` | Paleta Editorial + Studio + Escalas de mapa, matriz WCAG, escala tipográfica `Newsreader/Inter/Mono`, grids y elevación | `1440 × auto` |
| `02 · Brand & Illustrations` | Wordmark (claro/oscuro), Favicon SVG, stickers editoriales RGBA y galería de 10 avatares circulares | `1440 × auto` |
| `03 · Components — Editorial` | Navbar (signed-out / signed-in / mobile), Hero Split, Cards (`pillar`, `zone`, `headline`, `paper`, `pricing`, `evo`, `qa`), Tabs, Simuladores SVG, Footer 3 cols | `1440 × auto` |
| `04 · Components — Studio` | Paneles glass (`316px` / `320px`), `.preset-bar`, barra flotante **Simple / Avanzado**, Inspector Microclimático, tarjetas `simple-guide-card`, pills de cotos/cumbres/cotas, Modales (`AuthGate`, `Account`, `Tour` claro), Cajón **Recolector+** | `1440 × auto` |
| `05 · Web Public & Guides` | Pantallas completas: `/` (`landing.html` con showcase 3D), `/ayuda/modelo`, `/ayuda/boletaculo-privado`, `/ayuda/microclima-3d`, `/ayuda/evolucion-10-dias`, `/explorador`, `/compromiso`, `/qa`, `/negocio` | Desktop `1440` + Tablet `920` + Mobile `390` |
| `06 · Boletaria Studio & Cuenta` | `/studio` en modo **Simple** y **Avanzado** (incl. estado guest-locked y pestaña Informe PDF) + `/cuenta` (5 pestañas: Perfil, Calendario óptimo, Permisos QR, Informes, Recolector+) | Desktop `1440 × 900` + Tablet `1024 × 768` |
| `07 · Mobile App v1.0 (iOS/Android)` | Flujos táctiles nativos/PWA: Mapa 3D + bottom sheet, Recolector+ con cámara Boletáculo Vision, Cartera QR offline, Registro de setal con GPS | `390 × 844` (iPhone 15) + `360 × 800` (Android) |

---

## 3. Inventario Completo de Assets en `web/images/`

Inventario verificado programáticamente con **Python / Pillow** sobre los **32 archivos** reales existentes en `/Users/acorrochanon/.gemini/antigravity/scratch/boletus-madrid/web/images/`.

> **Leyenda de transparencia:**  
> - **Sí (transparente):** PNG `RGBA` con fondo recortado real (`alpha min = 0`, `max = 255`), listo para colocar como sticker sin caja sobre `#FAF9F5` o `#FFFFFF`.  
> - **RGBA opaco:** PNG con canal alfa presente pero completamente opaco (`min = 255, max = 255`); los avatares usan recorte CSS `border-radius: 50%`.  
> - **No (opaco):** PNG `RGB` sin canal alfa (capturas 3D y fotografía de campo).

### 3.1 Identidad y Monograma (1 archivo)

| Ruta (`web/...`) | Dimensiones | Formato / Modo | Transparencia | Peso | Dónde se usa |
|---|---:|---|---|---:|---|
| `images/favicon.svg` | `64 × 64` (vector) | SVG | Sí (vectorial con fondo `#FAF9F5` redondeado) | 0.4 KB | Todas las 14 páginas HTML (`<link rel="icon">`) |

### 3.2 Ilustraciones Editoriales y Evolución de Boletáculo® (15 archivos)

| Ruta (`web/...`) | Dimensiones (px) | Modo | Transparencia | Peso | Dónde se usa |
|---|---:|---|---|---:|---|
| `images/boletus_familia_montana.png` | `608 × 588` | RGBA | Sí (transparente) | 514.5 KB | `web/landing.html` (Hero principal) |
| `images/boletus_brujula_tecnologia.png` | `813 × 1141` | RGBA | Sí (transparente) | 1195.4 KB | `web/ayuda_modelo.html` (Hero split Tecnología) |
| `images/boletaculo_brujula.png` | `852 × 818` | RGBA | Sí (transparente) | 1158.8 KB | `web/cuenta.html` (Tarjeta «Mi Boletáculo® Privado») |
| `images/boletaculo_cofre_setal.png` | `794 × 818` | RGBA | Sí (transparente) | 1349.8 KB | `web/ayuda_privado.html` (Hero split Boletáculo Privado) |
| `images/boletus_profesor.png` | `507 × 461` | RGBA | Sí (transparente) | 318.5 KB | `web/index.html` (Modal `#tourPopup` Recorrido Studio) |
| `images/boletus_compromiso.png` | `466 × 490` | RGBA | Sí (transparente) | 344.7 KB | `web/compromiso.html` (Hero) y `scripts/generate_commitment_paper.py` |
| `images/boletaria_cesta_qa.png` | `760 × 711` | RGBA | Sí (transparente) | 833.5 KB | `web/qa.html` (Hero split Preguntas frecuentes) |
| `images/boletus_montana.png` | `707 × 574` | RGBA | Sí (transparente) | 357.3 KB | `web/ayuda_especies.html` (Hero split Guía del Explorador) |
| `images/boletus_cientifico.png` | `456 × 602` | RGBA | Sí (transparente) | 380.1 KB | Asset de archivo/reserva (validado en `tests/test_api.py`, sin uso directo actual en HTML; disponible para v1.0/dosieres) |
| `images/boletaculo_v00.png` | `405 × 480` | RGBA | Sí (transparente) | 273.9 KB | `web/ayuda_modelo.html` (Timeline `v0.0` Base biofísica) |
| `images/boletaculo_v01.png` | `480 × 439` | RGBA | Sí (transparente) | 276.3 KB | `web/ayuda_modelo.html` (Timeline `v0.1` Relieve 3D y microclima) |
| `images/boletaculo_v02.png` | `387 × 480` | RGBA | Sí (transparente) | 217.5 KB | `web/ayuda_modelo.html` (Timeline `v0.2` Lluvia real de montaña) |
| `images/boletaculo_v03.png` | `338 × 480` | RGBA | Sí (transparente) | 279.9 KB | `web/ayuda_modelo.html` (Timeline `v0.3` Memoria privada por GPS) |
| `images/boletaculo_v04.png` | `393 × 480` | RGBA | Sí (transparente) | 229.5 KB | `web/ayuda_modelo.html` (Timeline `v0.4 · Actual` Federado y CV) |
| `images/boletaculo_v10.png` | `424 × 480` | RGBA | Sí (transparente) | 314.3 KB | `web/ayuda_modelo.html` (Timeline `v1.0 · Hoja de ruta` Despliegue nacional) |

### 3.3 Avatares Circulares de Usuario — `web/images/avatars/` (10 archivos)

Todos los avatares son cuadrados `512 × 512 px`, modo `RGBA` opaco (`min=255, max=255`) con medallón circular pintado sobre fondo papel cálido, recortados en interfaz mediante `border-radius: 50%` (tamaños en UI: `26px` en header editorial, `34px` en header Studio, `44–48px` en selector Studio, `78–80px` en galería/modal, `104px` en hero `/cuenta`).

| Ruta (`web/...`) | Dimensiones (px) | Modo | Transparencia | Peso | Nombre en UI y uso |
|---|---:|---|---|---:|---|
| `images/avatars/avatar_01_explorador.png` | `512 × 512` | RGBA | RGBA opaco (marco circular) | 490.3 KB | **Explorador de Sierra** (avatar por defecto) — `index.html`, `cuenta.html`, `app.js` |
| `images/avatars/avatar_02_micologo.png` | `512 × 512` | RGBA | RGBA opaco (marco circular) | 472.2 KB | **Micólogo de Campo** — `index.html`, `cuenta.html`, `app.js` |
| `images/avatars/avatar_03_montanero.png` | `512 × 512` | RGBA | RGBA opaco (marco circular) | 505.2 KB | **Montañero Invernal** — `index.html`, `cuenta.html`, `app.js` |
| `images/avatars/avatar_04_fotografo.png` | `512 × 512` | RGBA | RGBA opaco (marco circular) | 464.9 KB | **Fotógrafo Naturalista** — `index.html`, `cuenta.html`, `app.js` |
| `images/avatars/avatar_05_chef.png` | `512 × 512` | RGBA | RGBA opaco (marco circular) | 462.3 KB | **Chef Micológico** — `index.html`, `cuenta.html`, `app.js` |
| `images/avatars/avatar_06_botanico.png` | `512 × 512` | RGBA | RGBA opaco (marco circular) | 391.6 KB | **Botánico del Bosque** — `index.html`, `cuenta.html`, `app.js` |
| `images/avatars/avatar_07_guardabosques.png` | `512 × 512` | RGBA | RGBA opaco (marco circular) | 476.9 KB | **Guardabosques** — `index.html`, `cuenta.html`, `app.js` |
| `images/avatars/avatar_08_meteorologo.png` | `512 × 512` | RGBA | RGBA opaco (marco circular) | 526.2 KB | **Meteorólogo de Montaña** — `index.html`, `cuenta.html`, `app.js` |
| `images/avatars/avatar_09_cartografo.png` | `512 × 512` | RGBA | RGBA opaco (marco circular) | 490.7 KB | **Cartógrafo 3D** — `index.html`, `cuenta.html`, `app.js` |
| `images/avatars/avatar_10_artesano.png` | `512 × 512` | RGBA | RGBA opaco (marco circular) | 497.5 KB | **Cestero Tradicional** — `index.html`, `cuenta.html`, `app.js` |

### 3.4 Capturas de Documentación — `web/images/help/` (4 archivos)

| Ruta (`web/...`) | Dimensiones (px) | Modo | Transparencia | Peso | Dónde se usa |
|---|---:|---|---|---:|---|
| `images/help/overview_3d.png` | `1024 × 640` | RGB | No (opaco) | 892.9 KB | `web/ayuda.html` (Vista general 3D de Boletaria Studio) |
| `images/help/twi_3d.png` | `1024 × 640` | RGB | No (opaco) | 904.5 KB | `web/ayuda.html` (Capa temática TWI sobre relieve 3D) |
| `images/help/vista_madrid.png` | `1024 × 640` | RGB | No (opaco) | 1012.2 KB | `web/ayuda.html` (Vista regional de las 4 comarcas piloto) |
| `images/help/legal_zones.png` | `1024 × 640` | RGB | No (opaco) | 884.1 KB | `web/ayuda.html` (Capa de zonificación legal en Guadarrama) |

### 3.5 Mockups y Fotografía de Campo — `web/images/mockups/` (2 archivos)

| Ruta (`web/...`) | Dimensiones (px) | Modo | Transparencia | Peso | Dónde se usa |
|---|---:|---|---|---:|---|
| `images/mockups/boletaria_app_renders.png` | `4500 × 2280` | RGBA | RGBA opaco (`min=255`) | 1011.5 KB | `web/negocio.html` y `scripts/generate_business_plan.py` (generado por `scripts/generate_mobile_mockups.py`) |
| `images/mockups/boletus_field_photo.png` | `864 × 1152` | RGB | No (opaco) | 1715.7 KB | Insumo fotográfico incrustado dentro de la pantalla CV en `scripts/generate_mobile_mockups.py` y probado en `scripts/test_fungitastic_cv.py` |

---

## 4. Recomendaciones de Optimización de Assets para v1.0
1. **Compresión WebP/AVIF con fallback PNG:** las 4 ilustraciones mayores (`boletaculo_cofre_setal.png` 1.35 MB, `boletus_brujula_tecnologia.png` 1.20 MB, `boletaculo_brujula.png` 1.16 MB, `boletaria_cesta_qa.png` 833 KB) pueden servirse en WebP RGBA a ~120–220 KB manteniendo el PNG original como fuente maestra en Figma.
2. **Dimensiones 2x coherentes:** al exportar nuevas ilustraciones desde Figma o IA para v1.0, fijar ancho máximo `900–1024 px` (2× respecto a `max-width: 460–500 px` en pantalla Retina).
3. **Captura renovada de `web/images/help/`:** regenerar las 4 capturas de `1024 × 640` cuando la barra flotante **Simple / Avanzado** y **Recolector+** pasen a producción v1.0.
