# Estudio de Infraestructura Móvil — Boletaria

> **Versión:** 1.0 · **Ámbito:** Arquitectura móvil iOS & Android para campo micológico sin cobertura  
> **Base técnica auditada:** `src/boletus_madrid/api/server.py`, `src/boletus_madrid/model/engine.py`, `web/index.html`, `web/app.js` (MapLibre GL JS `4.7.1`), `config/madrid_zones.yaml`, `web/negocio.html`, `scripts/generate_mobile_mockups.py`, `data/models/boletaculo_vision_v1.0.pt` y `data/validation/boletaculo_vision_v1_report.json`.

---

## 1. Resumen Ejecutivo

Boletaria parte de una ventaja técnica muy clara: su visor principal (`web/index.html` + `web/app.js`, ~198 KB sin minificar) **ya está construido sobre MapLibre GL JS 4.7.1 con relieve 3D WebGL (`raster-dem` Terrain-RGB), ortofoto IGN PNOA, curvas de nivel, límites de cotos, selector temporal +10 días y gestión de chinchetas privadas**, servido por un backend Flask (`src/boletus_madrid/api/server.py`) que expone todos los datos como REST JSON y tiles PNG (`256×256`).

Sin embargo, el **entorno operativo real de Boletaria es hostil para una web tradicional**: bosques cerrados de montaña (Guadarrama, Sierra del Rincón, Sierra Oeste, Soria, Pirineos) sin cobertura 4G/5G durante 4–6 horas, necesidad de precisión GNSS bajo dosel, ahorro extremo de batería, almacenamiento cifrado de setales privados (activo emocional más valioso del usuario), captura fotográfica para identificación con **Boletáculo Vision** y consulta instantánea del permiso municipal QR ante agentes forestales.

### Decisión arquitectónica recomendada (hoja de ruta en 3 fases)

| Fase | Horizonte | Arquitectura elegida | Objetivo | Coste tiendas |
| :--- | :--- | :--- | :--- | :--- |
| **Fase 0 — Beta Propia** | **Días 1–2** | **PWA Instalable** sobre `web/` actual + HTTPS (Cloudflare Tunnel / Tailscale / Fly.io) | Tener Boletaria instalada como app en el teléfono del fundador esta misma semana y probar UX/GPS en campo con cobertura parcial. | **0 €** |
| **Fase 1 — Beta Nativa & v1.0 Tiendas** | **Semanas 2–8** | **Capacitor (Ionic)** envolviendo `web/` responsive + plugins nativos (Filesystem, SQLite cifrado, GPS, Cámara, Push, puente CV CoreML/ONNX) | Lanzamiento completo en **TestFlight / APK** y posterior **App Store + Google Play** con **offline total en montaña** (PMTiles locales), reutilizando >85 % del código actual de Boletaria Studio. | **99 $/año** (Apple) + **25 $** únicos (Google) |
| **Fase 2 — Escala / 3D Ultra-Detalle (opcional)** | **Meses 9–18 (>15k MAU)** | **Capacitor + motor nativo MapLibre Native** o migración selectiva a **React Native + Expo (`@maplibre/maplibre-react-native`)** | Solo si el terreno 3D con malla LiDAR MDT02 (2–5 m) supera el techo de fluidez/batería de WKWebView en dispositivos antiguos. | Sin coste adicional |

---

## 2. Diagnóstico del Estado Actual del Repositorio para Móvil

Antes de comparar arquitecturas, la auditoría del código actual revela **seis condicionantes reales** que impactan directamente el esfuerzo móvil:

1. **Visor GIS ya listo en WebGL (`web/app.js`):** Usa MapLibre GL JS `4.7.1` con 7 fuentes raster/DEM (`local-dem`, `pnoa-ortho`, `esri-sat`, `ign-base`, `opentopo`, `osm-base`, `boletus-overlay`) y 7 fuentes GeoJSON (`study-zones`, `cotos-boundaries`, `elevation-contours`, `focus-mask`, `madrid-landmarks`, `improving-spots`, `user-findings`).
2. **Dependencias externas bloqueantes offline (`web/index.html:10-12`):** `maplibre-gl.js`, `maplibre-gl.css` se cargan desde `unpkg.com` y las fuentes `Inter`/`Newsreader` desde `fonts.googleapis.com`. Sin empaquetar localmente esos assets, el mapa muestra error en el monte.
3. **Layout móvil incompleto en Studio (`web/index.html:1799-1820`):** Existen `@media (max-width: 1050px)` y `@media (max-width: 720px)`, pero `#controlsPanel` (265 px) e `#inspectorPanel` (265 px) nacen **abiertos simultáneamente** a izquierda y derecha; en un móvil de 390 px de ancho se solapan y tapan el mapa entero.
4. **GPS básico y sin modo offline (`web/app.js:1798-1815`):** Solo existe una llamada puntual `navigator.geolocation.getCurrentPosition()` sin punto azul continuo (`watchPosition`), sin brújula/orientación y sin caché de escritura si falla `POST /api/findings`.
5. **Persistencia single-tenant en el servidor (`src/boletus_madrid/account/store.py` y `model/findings.py`):** Actualmente `data/user_account.json` y `data/findings.db` guardan una sola cuenta local sin tokens JWT. Esto sirve perfectamente para la beta personal del fundador, pero requiere capa de autenticación JWT + sincronización por usuario antes de abrir la beta a terceros.
6. **Modelo de visión aún sin endpoint móvil y con puerta de seguridad estricta (`data/models/boletaculo_vision_v1.0.pt`):** El checkpoint de 106 MiB es un delta `dual-l2sp` (`stages.3` + `IberianAdapterHead`) que requiere el backbone base `BVRA/convnext_base.in1k_ft_fungitastic_224` para inferencia completa (88,0M parámetros totales). Además, en test ciego (`boletaculo_vision_v1_report.json`) presenta 2 falsos comestibles sobre 178 muestras peligrosas (`safety_gate_passed: false`), lo que obliga a aplicar umbral de abstención y aviso legal en toda salida móvil.

---

## 3. Comparativa Rigurosa de 4 Arquitecturas Móviles para Boletaria

### 3.1 Matriz de evaluación técnica y de negocio

| Criterio (peso micológico) | 1. PWA Instalable (Web + SW) | 2. Capacitor (Web + Plugins Nativos) | 3. React Native + Expo (MapLibre RN) | 4. Flutter (`maplibre_gl` / `flutter_map`) |
| :--- | :--- | :--- | :--- | :--- |
| **Reutilización de `web/` actual (`app.js`, `index.html`, `cuenta.html`)** | **~95 %** (cambios solo CSS responsive + SW + manifest) | **~85–90 %** (envuelve el mismo bundle web; solo se sustituyen APIs de GPS/FS/SQLite/Cámara por plugins) | **~10 %** (reescritura total de UI y lógica de mapa en React/TSX) | **0 %** (reescritura total en Dart + widgets) |
| **Tiempo hasta primera Beta en teléfono** | **1–2 días** | **1–2 semanas** | **6–10 semanas** | **8–12 semanas** |
| **Tiempo hasta v1.0 producción (offline + CV + push)** | No apta para v1.0 offline duro en iOS | **6–8 semanas** | **14–20 semanas** | **16–24 semanas** |
| **Offline real en montaña (paquetes 40–250 MB)** | **Muy frágil en iOS.** Safari impone evicción automática tras ~7 días sin abrir la PWA y cuotas estrictas de Cache/IndexedDB; sin descargas en segundo plano. | **Excelente.** `@capacitor/filesystem` escribe archivos PMTiles/MBTiles en `Directory.Data` (excluido de limpieza del SO) con descargas reanudables. | **Excelente.** Filesystem nativo + soporte offline integrado en MapLibre Native (`OfflineManager`). | **Bueno/Excelente.** Filesystem nativo + `dio` con reanudación; soporte 3D DEM en MapLibre Flutter menos maduro que en JS/RN. |
| **Mapa 3D (DEM Terrain-RGB + PNOA + Overlays Boletáculo)** | Idéntico a desktop (MapLibre GL JS WebGL). En móviles gama media consume algo más de batería en WebGL. | Idéntico a desktop (MapLibre GL JS dentro de WKWebView/WebView con aceleración Metal/ANGLE). **Paridad 100 %** con el estilo actual de `web/app.js`. | MapLibre Native (C++ Metal/Vulkan): **mejor fluidez 60 fps y ~20–30 % menos batería**, pero exige reescribir todo el estilo/capas/interacciones y el soporte 3D terrain en `@maplibre/maplibre-react-native` v10/v11 requiere configuración nativa delicada. | `flutter_map` es solo 2D (pierde el relieve 3D insignia de Boletaria). `maplibre_gl` comunitario tiene menor tracción en terreno 3D DEM personalizado que MapLibre JS/RN. |
| **GPS en campo y segundo plano** | Solo en primer plano; iOS pausa `watchPosition` al bloquear pantalla. | **Nativo completo** (`@capacitor/geolocation` + `@capacitor-community/background-geolocation` para track/geovalla de coto). | **Nativo completo** (`expo-location` + TaskManager). | **Nativo completo** (`geolocator` / `flutter_background_geolocation`). |
| **SQLite cifrado (setales privados *zero-leak*)** | Limitado (IndexedDB sin cifrado hardware nativo; WebCrypto manual). | **Nativo con SQLCipher + Keychain/Keystore** (`@capacitor-community/sqlite` o `@capawesome-team/capacitor-sqlite`). | **Nativo** (`op-sqlite` / `expo-sqlite` + SQLCipher + `expo-secure-store`). | **Nativo** (`sqflite_sqlcipher` + `flutter_secure_storage`). |
| **Boletáculo Vision on-device (CoreML / ONNX / LiteRT)** | Inviable para 88M params en iOS Safari (WebGPU/WASM limitado en memoria WebView; cuelga pestañas >300 MB RAM). | **Viable vía plugin nativo ligero** (Swift CoreML + Kotlin ONNX Runtime / LiteRT invocado desde JS en ~150 líneas de puente). | **Muy bueno** (`react-native-fast-tflite`, `onnxruntime-react-native`, `react-native-vision-camera`). | **Bueno** (`tflite_flutter`, `onnxruntime`), pero requiere escribir canales nativos igualmente para CoreML ANE óptimo. |
| **Notificaciones Push (alertas de florada)** | Web Push en Android OK; en iOS 16.4+ **solo si el usuario añade manualmente a pantalla de inicio** (alta fricción). | **APNs + FCM nativos** (`@capacitor/push-notifications`), fiabilidad total y deep-link directo a comarca. | **APNs + FCM nativos** (`expo-notifications`). | **APNs + FCM nativos** (`firebase_messaging`). |
| **Presencia en App Store & Google Play** | **No** (salvo TWA en Android; Apple rechaza wrappers vacíos sin valor nativo). | **Sí** (siempre que aporte funcionalidades nativas reales: offline, GPS, cámara, SQLite, push, biometría — Boletaria cumple sobradamente la Guideline 4.2 de Apple). | **Sí** (aprobación sin fricción). | **Sí** (aprobación sin fricción). |
| **Coste de mantenimiento (equipo pequeño 1–2 devs)** | **Muy bajo** (1 codebase web). | **Bajo** (1 codebase web + capa fina Swift/Kotlin en `mobile/`). | **Medio-Alto** (2 codebases: web Flask/JS + móvil RN/TS). | **Alto** (2 codebases y 2 lenguajes: JS/Python + Dart). |

### 3.2 Veredicto detallado por opción

1. **PWA Instalable:** Es la **mejor herramienta táctica para el Día 1–2**, pero **insuficiente como producto definitivo de montaña**. En iOS, la política de evicción de almacenamiento tras 7 días de inactividad (ITP/WebKit) es letal para un setero que descarga una comarca el jueves y vuelve al monte dos fines de semana después: podría encontrarse sin mapas al llegar a Rascafría sin cobertura.
2. **Capacitor (Ganadora para Fase 1 y v1.0):** Maximiza la velocidad y reduce el riesgo. Boletaria ya tiene un mapa 3D complejo y validado en MapLibre GL JS (`web/app.js`, 2.756 líneas). Con Capacitor 8/9 (soportado hoy en Node 22 ya instalado en el Mac), **todo el visor 3D, las curvas de nivel, los cotos, el slider +10 días y la cartera de permisos se reutilizan**, mientras que todo lo crítico de montaña (almacenamiento offline permanente en disco, SQLite cifrado, cámara nativa, GPS preciso, push y ejecución CoreML/ONNX) corre en código nativo Swift/Kotlin.
   - *Riesgo clave a mitigar (Apple Guideline 4.2 — Minimum Functionality):* Apple rechaza apps que "solo cargan una web remota". La solución estándar y robusta es **empaquetar los assets web dentro del binario** (`webDir`, nunca apuntar a una URL remota en producción) e integrar prestaciones inequívocamente nativas (descarga offline de mapas por comarca, cámara con visión computacional, GPS + brújula, Apple Pay / IAP, cartera QR offline, push de floradas).
3. **React Native + Expo:** Es la alternativa más sólida **si y solo si** en Fase 2 se decide construir un equipo móvil dedicado y sustituir MapLibre GL JS por MapLibre Native C++ para exprimir terreno 3D de altísima densidad (MDT02 2 m) o realidad aumentada en cámara. Hoy retrasaría la salida al mercado 2–3 meses sin validar primero retención y disposición a pagar.
4. **Flutter:** Descartada para Boletaria. Introduce un tercer lenguaje (Dart, sumado a Python y JS), ofrece **0 % de reutilización** del visor 3D existente y el ecosistema de terreno 3D DEM personalizado en MapLibre Flutter está por detrás de MapLibre GL JS y MapLibre Native.

---

## 4. Evaluación Específica para el Caso de Uso Micológico en Montaña

### 4.1 Offline total en el monte (3D + Ortofoto + Capas Boletáculo®)

Un recolector típico en la Sierra de Guadarrama entra al pinar a las 07:30 h sin datos móviles durante 4–5 horas. El sistema offline debe cubrir **cuatro capas independientes** empaquetadas por comarca y descargables previamente por Wi-Fi:

| Capa | Formato recomendado | Zooms | Peso real comarca tipo (`guadarrama_lozoya`, 314,8 km²) | Frecuencia de actualización |
| :--- | :--- | :--- | :--- | :--- |
| **Ortofoto IGN PNOA** | **PMTiles v3 (WebP q78)** | `z12–16` (~1,8 m/px) | **~31,6 MB** (2.109 tiles) *(Modo ligero `z12–15`: 8,7 MB)* | Anual (estático) |
| **Relieve 3D (DEM Terrain-RGB)** | **PMTiles v3 (PNG-L9 o WebP *lossless*)** | `z10–13` (50 m nativo; MapLibre overzoom GPU) | **~2,6–3,5 MB** (51 tiles) *(Futuro MDT05 `z10–14`: ~10–12 MB)* | Anual (estático) |
| **Capas Boletáculo® (idoneidad + hábitat)** | **PMTiles v3 (WebP q80/PNG-8)** + **Rejilla `uint8` gzip** para *tap-to-inspect* offline | `z10–13` (51 tiles/especie) | **~0,8 MB / especie / día** (~3,2 MB las 4 especies hoy; ~8,8 MB evolución +10d para 1 especie) + **0,45 MB** rejilla inspección | Cada 24–72 h antes de salir (delta ligero) |
| **Vectoriales (cotos, curvas de nivel, zonas, hitos)** | **GeoJSON gzip / PMTiles vectorial** | Todos | **~0,12 MB** (toda la Comunidad de Madrid) | Mensual / inicio temporada |
| **TOTAL comarca estándar (`z12–16`, 4 especies, hoy)** | — | — | **~38–42 MB** *(~48 MB con evolución +10 días)* | **Delta pre-salida: solo 1–4 MB** |

*(El cálculo matemático exacto por zoom para las 4 comarcas de Madrid y el diseño de `pmtiles://` local se detallan en [`OFFLINE_AND_CV_SPEC.md`](OFFLINE_AND_CV_SPEC.md)).*

**Arquitectura de lectura offline dentro de Capacitor:**
```mermaid
flowchart LR
    UI["MapLibre GL JS (WKWebView / Android WebView)"]
    P["Protocolo custom pmtiles:// (JS)"]
    FS["Capacitor Filesystem / Plugin HTTP Loopback"]
    DISK["Almacenamiento persistente App<br/>(Documents/offline_packs/*.pmtiles)"]
    NET["CDN S3/R2 (solo Wi-Fi pre-salida)"]

    UI -->|"Tile z/x/y"| P
    P -->|"Byte-range read"| FS
    FS --> DISK
    NET -.->|"Descarga previa por comarca<br/>con SHA-256 + resume"| DISK
```
*Nota clave de ingeniería:* En lugar de meter miles de archivos sueltos en el sistema de ficheros (lento y pesado en copias de seguridad iCloud), cada comarca se guarda como **2 archivos PMTiles contiguos** (`{zone}_base_z12_16.pmtiles` estático con PNOA+DEM y `{zone}_boletaculo_YYYYMMDD.pmtiles` dinámico de 1–4 MB), marcados en iOS con `NSURLIsExcludedFromBackupKey = true` para cumplir las políticas de almacenamiento de Apple.

---

### 4.2 GPS preciso, privacidad *Zero-Leak* y batería en montaña

#### Precisión GNSS bajo bosque cerrado
- Bajo dosel denso de *Pinus sylvestris* o *Fagus sylvatica* con pendientes fuertes, la señal L1 tradicional sufre multitrayecto (error 8–15 m). Los iPhone 14 Pro/15/16 y Android recientes con **GNSS multibanda (L1 + L5, GPS + Galileo + GLONASS)** logran **2–5 m de precisión horizontal** si se solicita `enableHighAccuracy: true` vía API nativa (`CLLocationManager` / `FusedLocationProviderClient`).
- Para guardar un **setal privado**, la app debe capturar un **promedio ponderado de 3–5 lecturas consecutivas (o 3 segundos)** descartando muestras con `accuracy > 15 m` y almacenando la incertidumbre real (`hdop / accuracy_m`) junto a la altitud barométrica/DEM.

#### Gestión de batería para jornadas de 5 horas
Un mapa 3D WebGL activo a 60 fps + GPS continuo agota una batería móvil en 2,5–3 horas si no se diseña para montaña. Medidas obligatorias en la app:
1. **Modo "Bolsillo / Ruta":** Al bloquear la pantalla o activar ahorro de batería, detener el render WebGL y reducir la frecuencia GNSS a `distanceFilter = 25 m` (solo para geovalla de entrada en Parque Nacional / coto prohibido).
2. **Modo 2D por defecto en campo con botón rápido "3D":** Aunque el 3D es el gran diferenciador visual en planificación (casa/sofá), en mitad del pinar activar 2D + sombreado de relieve (*hillshade*) reduce el consumo de GPU ~45 % y mejora la legibilidad a pleno sol.
3. **Cálculo de geovalla local:** Comprobar si el usuario entra en zona prohibida (Parque Nacional de Guadarrama, Hayedo de Montejo) en el propio teléfono mediante el polígono GeoJSON en caché (`point-in-polygon` < 0,2 ms), sin consumir radio celular.

#### Setales privados en SQLite cifrado + sincronización diferida (*Offline-First*)
Los setales privados son el mayor activo de retención (efecto *lock-in* benigno año tras año) y el mayor riesgo de confianza si hubiera una filtración.
- **Almacenamiento local:** Base de datos SQLite cifrada con **SQLCipher (AES-256)** mediante `@capacitor-community/sqlite` (open-source) o `@capawesome-team/capacitor-sqlite` (soporte comercial). La clave maestra de 256 bits se genera aleatoriamente en el dispositivo y se guarda exclusivamente en **iOS Keychain** (`kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly`) / **Android Keystore (StrongBox/TEE)**.
- **Esquema local sincronizable (evolución de `src/boletus_madrid/model/findings.py`):**
  - Tabla `findings_local`: `local_uuid (TEXT PK)`, `server_id (INT NULL)`, `species`, `found`, `lon`, `lat`, `accuracy_m`, `elev_m`, `date`, `kg`, `notes`, `photo_local_uri`, `sync_status ('pending'|'synced'|'deleted')`, `updated_at`.
  - Tabla `permits_wallet`: permisos municipales + imagen/datos del **código QR offline** (disponible incluso en Modo Avión).
  - Tabla `cv_queue`: fotos de setas tomadas sin cobertura pendientes de verificación cloud (o ya clasificadas on-device pendientes de enriquecimiento con *Recolector+*).
- **Sincronización diferida + *Zero-Leak*:** Cuando el teléfono recupera señal 4G/Wi-Fi al bajar del puerto, una cola `outbox` idempotente (por `local_uuid`) sincroniza con `POST /api/findings` (cifrado E2E en la cuenta privada del usuario) y jamás comparte coordenadas en abierto.

---

### 4.3 Cámara + Boletáculo Vision: Cloud con cola offline vs On-Device

#### Realidad técnica del modelo actual (`boletaculo_vision_v1.0.pt`)
La inspección directa del checkpoint `data/models/boletaculo_vision_v1.0.pt` y de `src/boletus_madrid/vision/boletaculo_vision.py` muestra una arquitectura **modular**:
- **Backbone:** `BVRA/convnext_base.in1k_ft_fungitastic_224` (`224×224 RGB` → embedding `1024-D`), **87.566.464 parámetros** (350,3 MB en FP32), de los cuales `stages.3` (**27.443.200 parámetros**, 109,8 MB en FP32) fueron ajustados con `dual-l2sp` y están guardados en `boletaculo_vision_v1.0.pt`.
- **Cabeza adaptadora (`IberianAdapterHead`):** **411.159 parámetros** (1,64 MB en FP32) con `LayerNorm(1024)` → `Linear(1024,384)` → `GELU` → `Dropout(0.30)` → `Linear(384,11)` + `0.35 * skip(1024→11)` y temperatura calibrada `T = 0.9138`.
- **Modelo fusionado total (11 clases ibéricas, descartando `head.fc` de 2.829 clases):** **87.977.623 parámetros (~88,0M)**.

> **Hallazgo clave para móvil:** El `Dropout(0.30)` de los 20 pases Monte Carlo (`mc_passes = 20`) **solo existe dentro de la cabeza de 411K parámetros**, NO en el backbone de 87,6M. Esto permite ejecutar el backbone pesado **1 sola vez** en el acelerador neural (ANE/NNAPI) y correr los 20 pases MC-Dropout sobre el vector `1024-D` en **< 2 ms**, preservando intacta la incertidumbre epistémica y la abstención (`abstain_threshold = 0.55`).

#### Comparativa Cloud vs On-Device

| Dimensión | Opción A — Inferencia Cloud + Cola Offline (Beta / Fase 1A) | Opción B — On-Device Directo v1.0 (`ConvNeXt-Base` cuantizado) | Opción C — On-Device Destilado v1.1 (`ConvNeXt-Nano` / `MobileNetV4`) |
| :--- | :--- | :--- | :--- |
| **Disponibilidad sin cobertura en el monte** | **No inmediata** (captura foto + GPS + hora en cola y diagnostica al recuperar señal). | **Sí, 100 % offline en el monte.** | **Sí, 100 % offline en el monte.** |
| **Peso descargado en el móvil** | **0 MB** | **~90 MB (INT8)** o **~176 MB (FP16)** *(descarga opcional bajo demanda por Wi-Fi, nunca dentro del binario inicial de la tienda)*. | **~15–30 MB (FP16/INT8)** *(cabe incluso embebido o en descarga instantánea de 3 s)*. |
| **Latencia inferencia (1 foto + 20 MC head)** | 450–1.500 ms (con 4G bueno) / imposible sin señal. | **iPhone 14–16 (CoreML ANE):** 35–75 ms<br>**Android gama alta (ONNX/LiteRT):** 70–140 ms<br>**Android gama media (CPU XNNPACK):** 250–450 ms | **iPhone (ANE):** 10–22 ms<br>**Android gama media:** 35–80 ms |
| **Coste servidor por 10.000 identificaciones/mes** | ~15–40 €/mes (GPU serverless / CPU ONNX dedicado). | **0 €** (cómputo en el teléfono del usuario). | **0 €** (cómputo en el teléfono del usuario). |
| **Seguridad y actualización del modelo** | Actualización instantánea en servidor sin pasar por revisión de tiendas. | Actualización OTA del archivo `.mlpackage`/`.onnx` con firma SHA-256 (sin resubir binario). | Actualización OTA de 15–30 MB; requiere fase de destilación + validación estricta de puerta de seguridad (`0` tóxicas como comestibles). |

**Estrategia híbrida recomendada para Boletaria:**
1. **Beta (Semanas 1–4):** Inferencia **Cloud** (`POST /api/vision/identify` corriendo ONNX Runtime en servidor) con **cola offline local** en SQLite (si no hay señal, guarda la foto con GPS/altitud/hábitat y notifica el resultado al volver al coche).
2. **v1.0 Producción (Semanas 5–8):** Añadir **descarga opcional por Wi-Fi del paquete "Boletáculo Vision Offline"** (~90 MB INT8 CoreML en iOS / ONNX Runtime Mobile en Android) para diagnóstico inmediato en mitad del monte sin señal, manteniendo **cloud como segunda opinión + Recolector+ LLM** cuando haya cobertura.
3. **v1.1 / v2.0:** Destilar `ConvNeXt-Base` → `ConvNeXt-Nano` (15M params, ~15 MB INT8) o `MobileNetV4-Conv-M` (8,4M params, ~8,5 MB INT8) únicamente cuando la destilación iguale o mejore el rechazo toxicológico (`toxic_false_edible_count == 0`).

> **Nota crítica de seguridad (`boletaculo_vision_v1_report.json`):** En v1.0, `safety_gate_passed` es `false` porque 2 muestras peligrosas de 178 fueron clasificadas como comestibles (1 *Caloboletus calopus* → *B. edulis* y 1 *C. calopus* → *Imleria badia*). Por tanto, **en cualquier beta móvil** es obligatorio: (a) elevar el umbral de abstención efectivo si la probabilidad de cualquier clase peligrosa (`satanas`, `calopus`, `felleus`, `luridus`) supera el **8 %**, (b) mostrar siempre la probabilidad de riesgo tóxico/amargo y (c) mantener el disclaimer de que el diagnóstico visual nunca sustituye la validación presencial experta.

---

### 4.4 Notificaciones Push (Alertas de Brote / Florada)

Las alertas de florada son la principal palanca de **retención entre temporadas** y de conversión a *Pro Recolector* (evitan que el usuario "se olvide" de la app entre lluvias).

- **Disparador en backend:** Un cron diario (06:30 CET tras ingesta AEMET + Open-Meteo) ejecuta `MultiZoneEngine.forecast_evolution()` sobre cada comarca y especie (`edulis`, `pinophilus`, `aereus`, `reticulatus`). Si una comarca cruza **idoneidad máxima recolectable ≥ 70 %** con tendencia positiva a `+5/+10 días` y no se ha enviado alerta en los últimos 7 días, dispara notificación segmentada por `topic` (`bloom_{zone_id}_{species}`).
- **Infraestructura de entrega:**
  - **Android:** **Firebase Cloud Messaging (FCM v1 HTTP API)** — gratuito, sin límite práctico de envíos.
  - **iOS:** **APNs** vía FCM (unifica el backend con un solo SDK `firebase-admin` en Python) o APNs HTTP/2 directo con clave `.p8`.
  - **Web / PWA (Fase 0):** Estándar **Web Push (VAPID)** vía `pywebpush`. Funciona bien en Android Chrome; en iOS 16.4+ **solo funciona si el usuario instaló la PWA en su pantalla de inicio** y aceptó permisos tras un gesto explícito.
- **Deep-link directo:** Tocar la notificación abre la app directamente en `/studio?zone={zone_id}&species={species}&date={peak_date}&scenario=live` (ya soportado por `web/app.js:139-182`!).

---

### 4.5 Pagos en Tiendas (App Store / Google Play vs Web Checkout)

Según `web/negocio.html`, Boletaria monetiza por **cuatro vías** con distinto tratamiento regulatorio en tiendas móviles:

| Producto / Flujo | Precio previsto (`web/negocio.html`) | Categoría Store | Comisión Apple IAP (UE, Small Business Program < $1M/año) | Comisión Apple EU Link-Out (Oct 2026+) | Comisión Google Play (< $1M/año) | Web Checkout Directo (Stripe UE) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Pro Recolector** (suscripción digital) | 7,99 €/mes o 39 €/año | Contenido digital | **15 %** (~5,85 €/año en pase 39 €) | **10 %** Apple + ~1,5–2,9 % Stripe (**~12–13 %** total) | **15 %** | **~1,5 % + 0,25 €** (tarjetas EEE) ≈ **~2,1 %** (~0,84 € en pase 39 €) |
| **Pro+ IA & Guía** (suscripción digital) | 14,99 €/mes o 89 €/año | Contenido digital | **15 %** (~13,35 €/año) | **~12–13 %** total | **15 %** | **~1,8 %** (~1,59 €/año) |
| **Licencia municipal QR** (coto físico) | ~5,00 €/día | **Servicio/permiso en el mundo físico** (Exento de IAP) | **0 % Apple** (se cobra con Apple Pay / Stripe) | N/A | **0 % Google** (Google Pay / Stripe) | **~1,5 % + 0,25 €** |
| **Marketplace B2B/B2C setas** | 59 €/mes + 9 % comisión pedidos | **Bienes físicos** (Exento de IAP) | **0 % Apple** (Stripe Connect / escrow) | N/A | **0 % Google** | **~1,5 % + 0,25 €** |

#### Recomendación estratégica de monetización móvil
1. **Inscribirse desde el Día 1 en Apple Small Business Program y Google Play 15 % Tier:** Reduce la comisión estándar (30 % / 26 % UE) al **15 %** hasta superar 1 millón de dólares anuales de ingresos netos en cada tienda.
2. **Estrategia Dual (Web-First + IAP Nativo gestionado con RevenueCat):**
   - **Captación en Web (`boletaria.es`):** Quien se suscribe por web paga vía **Stripe** (~2 % comisión) y simplemente inicia sesión en la app móvil (modelo *cross-platform* permitido globalmente por Apple y Google). Esto maximiza el margen en campañas SEO/redes sociales y en el pase anual de 39 €/año.
   - **Conversión dentro de la App:** Ofrecer **Apple IAP y Google Play Billing** (gestionados con **RevenueCat**, gratis hasta 2.500 $/mes de MTR) porque la conversión con Face ID / Touch ID en 1 toque suele ser **25–40 % superior** al desvío a navegador externo (link-out UE con pantalla de advertencia), compensando con creces los ~3 puntos de diferencia entre 15 % IAP y ~12–13 % EU Link-Out + Stripe.
   - **Licencias municipales y Marketplace:** Cobrar siempre mediante **Stripe + Apple Pay / Google Pay** (0 % comisión de tienda al ser permisos/bienes del mundo físico).

---

## 5. Arquitectura Objetivo Recomendada (Diagrama Integral)

```mermaid
flowchart TB
    subgraph PHONE["Teléfono del Recolector (Capacitor iOS / Android)"]
        WEB["Bundle Web Local (web/)<br/>MapLibre GL JS 4.7.1 + UI Responsive Móvil"]
        BR["Puente Nativo Capacitor"]
        FS["Filesystem Nativo<br/>PMTiles Comarcas (PNOA+DEM+Boletáculo)"]
        SQL["SQLite Cifrado (SQLCipher)<br/>Setales Privados + Permisos QR + Outbox"]
        GPS["GNSS Multibanda + Brújula<br/>+ Geovalla Cotos Local"]
        CV_DEV["Plugin Nativo CV (Fase 1B)<br/>CoreML ANE (iOS) / ONNX RT (Android)"]
        PUSH["APNs / FCM Push"]
    end

    subgraph CLOUD["Backend Boletaria (Python FastAPI/Flask + Workers)"]
        API["API REST + JWT Auth<br/>/api/findings, /api/account, /api/vision"]
        ENG["Boletáculo® Engine<br/>AEMET + Open-Meteo + Cron 06:30"]
        PACK["Generador Paquetes Offline<br/>PMTiles + Rejilla uint8"]
        CDN["Object Storage + CDN (Cloudflare R2 / S3)<br/>Descargas Wi-Fi sin coste egress"]
        LLM["Recolector+ LLM + CV Cloud Fallback"]
    end

    WEB <--> BR
    BR <--> FS
    BR <--> SQL
    BR <--> GPS
    BR <--> CV_DEV
    BR <--> PUSH

    FS <-. "Wi-Fi pre-salida (HTTP Range / SHA-256)" .-> CDN
    PACK --> CDN
    SQL <-. "Sync diferida al recuperar señal" .-> API
    ENG --> PACK
    ENG -->|"Alerta florada >70%"| PUSH
    WEB -. "Con cobertura" .-> LLM
    API --> ENG
```

---

## 6. Riesgos Técnicos Principales y Mitigaciones

| Riesgo | Probabilidad | Impacto | Mitigación concreta |
| :--- | :--- | :--- | :--- |
| **Rechazo en App Store (Guideline 4.2 "wrapper web")** | Media | Alto | Empaquetar el frontend dentro del binario (`webDir`), ofrecer navegación offline real, cámara nativa, SQLite cifrado, Apple Pay para licencias y experiencia táctil nativa (bottom sheets, barra inferior de 4 pestañas como en `web/images/mockups/boletaria_app_renders.png`). |
| **Rendimiento / calentamiento WebGL 3D en móviles antiguos** | Media | Medio | Arrancar en modo 2D + hillshade en montaña con toggle 3D, limitar `maxPixelRatio` a `Math.min(window.devicePixelRatio, 2)` en MapLibre y pausar animación cuando la app pase a segundo plano. |
| **Pérdida de setales si el usuario desinstala o cambia de móvil** | Alta | Crítico | Sincronización automática cifrada en cuenta Boletaria + botón "Exportar copia cifrada / GPX" en Espacio Personal. |
| **Bloqueo de tiles IGN PNOA por descarga masiva directa desde móviles** | Alta | Alto | **Nunca** hacer que cada móvil descargue 2.100 tiles en ráfaga contra `www.ign.es/wmts/pnoa-ma`. Generar el paquete PMTiles de cada comarca **una sola vez** en el backend respetando la licencia abierta IGN (CC-BY 4.0) y distribuirlo desde **Cloudflare R2** (0 € de tráfico egress). |
| **Falso comestible en Boletáculo Vision v1.0** | Media | Crítico | Mantener puerta de abstención agresiva ante cualquier probabilidad >8 % en especies peligrosas, mostrar banner de seguridad obligatorio y priorizar la mejora v1.1 para lograr `0` falsos comestibles en test ciego. |

---

## 7. Siguiente Paso Inmediato

Para pasar de arquitectura a un icono real instalado en el móvil **esta misma semana**, seguir paso a paso [`BETA_ON_PHONE_PLAYBOOK.md`](BETA_ON_PHONE_PLAYBOOK.md):
1. **Día 1–2:** Ruta Ultra-Rápida PWA (responsive + `manifest.webmanifest` + HTTPS con Cloudflare Tunnel o Tailscale) para usar Boletaria en el teléfono en minutos.
2. **Semana 1–2:** Ruta Nativa Capacitor (`mobile/`) compilando a iPhone por cable/TestFlight y APK Android, preparando el terreno para los paquetes offline y CV descritos en [`OFFLINE_AND_CV_SPEC.md`](OFFLINE_AND_CV_SPEC.md).
