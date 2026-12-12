# Playbook Ejecutable: Primera Beta de Boletaria en tu Teléfono (iOS & Android)

> **Objetivo:** Instalar y probar una beta real de **Boletaria** con icono en la pantalla de inicio de tu **iPhone** y/o **Android** en dos etapas claras:
> - **Ruta A — Ultra-Rápida (Día 1–2, 0 €):** PWA Instalable sobre el servidor actual (`scripts/run_server.py`) con HTTPS real, GPS, cámara y layout móvil usable.
> - **Ruta B — Nativa Beta (Semana 1–2, 0 € por cable / 99 $/año TestFlight):** Proyecto independiente `mobile/` con **Capacitor**, compilado a iPhone (cable USB o TestFlight) y Android (APK directo), listo para mapas offline, SQLite cifrado y pruebas reales en el monte.

---

## 0. Inventario del Entorno Local Detectado (tu Mac)

Verificación realizada sobre el equipo de desarrollo actual:

| Componente | Estado actual detectado | ¿Listo para Ruta A (PWA)? | ¿Listo para Ruta B (Nativa)? |
| :--- | :--- | :---: | :---: |
| **Sistema Operativo** | `macOS 14.5` (Sonoma) | Sí | Sí |
| **Node.js / npm** | `Node v22.18.0` / `npm 10.9.3` | Sí (opcional) | **Sí** (compatible con Capacitor 7/8/9) |
| **Python / Backend** | `scripts/run_server.py` (puerto `8050`) + `.venv-cv` | **Sí** | **Sí** |
| **Xcode** | Solo `/Library/Developer/CommandLineTools` activo | No necesario | **Pendiente:** instalar Xcode completo desde Mac App Store (~12 GB) |
| **Android Studio / SDK** | Por verificar (solo necesario para compilar APK Android) | No necesario | Opcional (solo si compilas para Android) |

---

## 1. Ruta Ultra-Rápida (Día 1–2): PWA Beta Instalable sin Pagar Tiendas

### 1.1 ¿Por qué no basta abrir `http://192.168.1.X:8050` en el móvil?

Tanto **Safari en iOS** como **Chrome en Android** bloquean por seguridad (*Secure Context*) tres capacidades críticas cuando se accede por HTTP sin cifrar a una IP de red local:
1. `navigator.geolocation` (**GPS** del botón `#useGpsBtn` en `web/app.js:1798`) → falla con error de permisos.
2. `navigator.mediaDevices.getUserMedia` (**Cámara** para fotos de setas / Boletáculo Vision) → bloqueada.
3. **Service Worker y "Añadir a pantalla de inicio" como app standalone** → deshabilitados sin HTTPS válido.

Además, la auditoría de `web/index.html` y `web/app.js` muestra **5 ajustes mínimos** imprescindibles antes de abrir Studio en una pantalla de 390 px:

### 1.2 Checklist exacto de cambios a añadir a Boletaria para PWA Beta

> **Nota:** Esta sección es la especificación exacta de los cambios a aplicar en el siguiente sprint de código (este playbook es documentación; no altera todavía `web/` ni `src/`).

- [ ] **1. Crear `web/manifest.webmanifest`** (y servirlo con `Content-Type: application/manifest+json` en `src/boletus_madrid/api/server.py` o `/static/manifest.webmanifest`):
  ```json
  {
    "name": "Boletaria Studio — Mapa 3D Micológico",
    "short_name": "Boletaria",
    "description": "Cartografía micológica 3D, predicción Boletáculo® y cuaderno privado de setales.",
    "start_url": "/studio?source=pwa",
    "scope": "/",
    "display": "standalone",
    "orientation": "portrait",
    "background_color": "#0f172a",
    "theme_color": "#0f172a",
    "lang": "es-ES",
    "icons": [
      { "src": "/static/images/icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any" },
      { "src": "/static/images/icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable" }
    ]
  }
  ```
- [ ] **2. Generar iconos PNG reales desde `web/images/favicon.svg`** en `web/images/icons/`:
  - `apple-touch-icon-180.png` (`180×180`, fondo sólido `#FAF9F5`, **sin transparencia**, requisito de iOS).
  - `icon-192.png` (`192×192`) e `icon-512.png` (`512×512`, con margen seguro del 20 % para icono *maskable* en Android).
- [ ] **3. Añadir metadatos PWA en `<head>` de `web/index.html` (y `web/landing.html`, `web/cuenta.html`):**
  ```html
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <meta name="theme-color" content="#0f172a" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
  <meta name="apple-mobile-web-app-title" content="Boletaria" />
  <link rel="manifest" href="/static/manifest.webmanifest" />
  <link rel="apple-touch-icon" sizes="180x180" href="/static/images/icons/apple-touch-icon-180.png" />
  ```
- [ ] **4. Arreglar el responsive táctil en `web/index.html` y `web/app.js` (crítico para 360–430 px):**
  - En `web/index.html` (`@media (max-width: 720px)`):
    - Convertir `#controlsPanel` e `#inspectorPanel` en **bottom sheets** (`left: 0; right: 0; bottom: 0; top: auto; width: 100%; max-height: 62vh; border-radius: 18px 18px 0 0; padding-bottom: calc(16px + env(safe-area-inset-bottom));`).
    - Respetar el *notch* / Dynamic Island superior: `padding-top: env(safe-area-inset-top);` en `header.site-header` y ajustar `var(--nav-h)`.
    - Aumentar dianas táctiles de botones de mapa y selector de especie a mínimo **44×44 px** (Apple HIG).
  - En `web/app.js` al inicializar:
    - Si `window.innerWidth <= 768`, añadir de inicio `panel-collapsed` e `inspector-collapsed` a `#mapShell` para que el mapa 3D se vea a pantalla completa al abrir (y al pulsar en el mapa abrir solo el inspector, cerrando controles si estaban abiertos).
    - Añadir botón flotante de **GPS continuo** (`navigator.geolocation.watchPosition`) pintando el punto azul del usuario en tiempo real sobre MapLibre + botón rápido `2D / 3D`.
    - Añadir un `<input type="file" accept="image/*" capture="environment">` en el futuro panel de cámara para probar captura directa en PWA sin librerías extra.
- [ ] **5. Añadir Service Worker mínimo (`web/sw.js`, servido desde la raíz `/sw.js` con header `Service-Worker-Allowed: /`) y vendorear MapLibre localmente:**
  - Descargar `maplibre-gl.js` y `maplibre-gl.css` (`4.7.1`) a `web/vendor/maplibre/` para no depender de `unpkg.com`.
  - Estrategia de caché en `web/sw.js`:
    - **App Shell** (`/studio`, `/cuenta`, `app.js`, `vendor/maplibre/*`, iconos): *Cache-First con actualización en segundo plano*.
    - **Tiles (`/tiles/terrain/*`, `/tiles/layer/*`) y GeoJSON (`/api/zones`, `/api/cotos`, `/api/contours`)**: *Stale-While-Revalidate* con caché LRU acotada (~150 MB máx. en Android / ~40 MB conservadores en iOS) para soportar cortes breves de 3G/4G en ruta.
    - **API dinámica (`/api/findings`, `/api/account`)**: *Network-First* con cola en `IndexedDB` si falla la red.

---

### 1.3 Cómo exponer Boletaria por HTTPS al móvil (3 opciones ordenadas de más rápida a producción)

#### Opción 1 — Cloudflare Tunnel (La más rápida: 2 minutos, 0 €, sin abrir puertos en el router)
Ideal para probar hoy mismo desde tu iPhone/Android conectado por 4G/5G o Wi-Fi mientras el Mac está encendido.

```bash
# 1. Instalar cloudflared en macOS (si no está instalado)
brew install cloudflared

# 2. Terminal 1: arrancar Boletaria en local
cd /Users/acorrochanon/.gemini/antigravity/scratch/boletus-madrid
PYTHONPATH=src python3 scripts/run_server.py --host 127.0.0.1 --port 8050

# 3. Terminal 2: abrir túnel HTTPS público temporal con certificado TLS real
cloudflared tunnel --url http://127.0.0.1:8050
```
Cloudflared imprimirá una URL tipo:
`https://random-words-here.trycloudflare.com`

- **Ventaja:** Certificado HTTPS válido al instante (Safari iOS y Chrome Android habilitan GPS, Cámara y PWA sin avisos).
- **Limitación:** La URL cambia al reiniciar `cloudflared` (si tienes dominio propio como `beta.boletaria.es` en Cloudflare DNS, puedes crear un **Named Tunnel** permanente gratuito con `cloudflared tunnel create boletaria-beta`).
- **Seguridad:** Si la URL es pública, activa al menos Cloudflare Access (OTP por email gratis hasta 50 usuarios) para que solo tú y tus betatesters podáis acceder a tu instancia con `data/findings.db`.

#### Opción 2 — Tailscale + `tailscale serve` (Privada 100 %, URL HTTPS fija, solo tus dispositivos)
Ideal si quieres usar la beta **solo en tu teléfono** sin exponer el servidor a internet público.

```bash
# 1. Instalar Tailscale en macOS (App Store o brew) y en tu iPhone/Android (App Store / Play Store)
# 2. Iniciar sesión con la misma cuenta y habilitar "MagicDNS" + "HTTPS Certificates" en el panel de Tailscale
# 3. Arrancar Boletaria en 127.0.0.1:8050 y exponerlo con HTTPS válido solo dentro de tu red privada:
tailscale serve --bg https / http://127.0.0.1:8050
tailscale serve status
```
Abrirás en tu móvil `https://<tu-mac>.<tu-tailnet>.ts.net/studio` con **HTTPS Let's Encrypt real**, GPS funcionando y **cero exposición a internet**.

#### Opción 3 — Despliegue Cloud 24/7 (Fly.io o Render — para salir al monte sin dejar el Mac encendido)
Cuando vayas a la Sierra de Guadarrama el fin de semana, tu Mac puede estar cerrado. Desplegar el contenedor Flask en **Fly.io** (región `mad` — Madrid, latencia <15 ms) o **Render** cuesta ~5–7 €/mes (o 0 €/mes en tier gratuito de prueba con arranque en frío):

```dockerfile
# Dockerfile mínimo de referencia para Fly.io / Render (región mad)
FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY config ./config
COPY web ./web
COPY data/zones ./data/zones
RUN pip install --no-cache-dir gunicorn .
EXPOSE 8050
CMD ["gunicorn", "-w", "2", "--threads", "4", "-b", "0.0.0.0:8050", "boletus_madrid.api.server:create_app()"]
```

```bash
# En Fly.io (región Madrid 'mad' + volumen persistente para findings.db y user_account.json)
brew install flyctl
fly auth login
fly launch --region mad --no-deploy
fly volumes create boletaria_data --region mad --size 1
fly deploy
```
> **Nota importante:** Montar el volumen persistente en `/app/data/user_state` (apuntando `findings.db` y `user_account.json` ahí) para que tus setales no se borren en cada redeploy. Configurar también la variable `AEMET_API_KEY` con `fly secrets set AEMET_API_KEY=...`.

---

### 1.4 Instalación en el teléfono (PWA — Día 1–2)

#### En iPhone (iOS 16.4+)
1. Abre **Safari** (obligatorio en iOS para instalar PWA; Chrome en iOS usa WebKit pero el flujo oficial más estable es Safari).
2. Navega a `https://<tu-url>/studio`.
3. Pulsa el botón **Compartir** (cuadrado con flecha hacia arriba en la barra inferior).
4. Desliza y pulsa **"Añadir a pantalla de inicio"** → confirma el nombre **Boletaria** → **Añadir**.
5. Abre **Boletaria** desde el nuevo icono del escritorio (abrirá sin barra de direcciones).
6. Pulsa el botón **GPS** → acepta *"Permitir al usar la app"*.
7. Si activaste alertas, acepta las notificaciones tras pulsar el botón de alerta dentro de la PWA.

#### En Android (Chrome)
1. Abre **Chrome** y navega a `https://<tu-url>/studio`.
2. Aparecerá el banner **"Instalar Boletaria"** (o pulsa menú `⋮` → **"Instalar aplicación"** / **"Añadir a pantalla de inicio"**).
3. Abre **Boletaria** desde el cajón de apps (se comporta como app WebAPK independiente).
4. Concede permisos de **Ubicación precisa** y **Cámara**.

---

## 2. Ruta Nativa Beta (Semana 1–2): Capacitor + Xcode / TestFlight y APK Android

Cuando quieras **offline total en el monte** (sin riesgo de que iOS borre la caché), SQLite cifrado, GPS robusto y distribución real en **TestFlight** (iPhone) o **APK** (Android), envuelve el frontend en una carpeta `mobile/` completamente separada del backend Python.

### 2.1 Comparativa de opciones de firma e instalación (iOS y Android)

| Plataforma y método | Coste | Caducidad en el móvil | Límite testers | Cuándo usarlo |
| :--- | :---: | :---: | :---: | :--- |
| **iPhone — Apple ID gratuito por cable USB (Xcode)** | **0 €** | **7 días** (re-firmar conectando cable cada semana) | 1–3 dispositivos propios | **Semana 1:** validar Capacitor + GPS + offline en tu propio iPhone antes de pagar nada. |
| **iPhone — Apple Developer Program + TestFlight** | **99 $/año** (~92 €/año) | **90 días** por build (actualización inalámbrica OTA) | Hasta **100 internos** (sin revisión) + **10.000 externos** (revisión rápida 24–48 h) | **Semana 2+:** llevar la app todo el otoño en el bolsillo e invitar a los primeros betatesters. |
| **Android — APK Debug / Release por cable o descarga directa** | **0 €** | **Nunca caduca** | Ilimitado | **Semana 1:** instalar en cualquier Android activando *"Instalar apps desconocidas"*. |
| **Android — Google Play Console (Internal Testing)** | **25 $** (pago único de por vida) | **Nunca caduca** (actualización OTA Play Store) | 100 internos (instantáneo) + Closed/Open Beta | **Semana 2+:** imprescindible para publicar v1.0 y probar Google Play Billing. |

---

### 2.2 Prerrequisitos en tu Mac (`macOS 14.5`)

1. **Instalar Xcode completo (para iOS):**
   - Abre la **Mac App Store** → busca **Xcode** → Instalar (~12 GB, requiere ~35 GB libres en disco).
   - Una vez instalado, abre Xcode una vez para aceptar la licencia e instalar el componente **iOS Platform SDK**, y ejecuta en terminal:
     ```bash
     sudo xcode-select -s /Applications/Xcode.app/Contents/Developer
     sudo xcodebuild -license accept
     xcodebuild -version
     ```
   - Instala **CocoaPods** (si algún plugin nativo aún usa CocoaPods en vez de SwiftPM):
     ```bash
     brew install cocoapods
     ```
2. **Instalar Android Studio (solo si quieres compilar APK Android):**
   - Descarga Android Studio desde `developer.android.com/studio` (Apple Silicon arm64), instala **Android SDK Platform 35** y añade `ANDROID_HOME=$HOME/Library/Android/sdk` a `~/.zshrc`.
3. **Node.js 22:** Ya verificado en tu Mac (`v22.18.0` / `npm 10.9.3`). Listo.

---

### 2.3 Montar `mobile/` separado del backend Python (comandos exactos)

La arquitectura mantiene `src/` (Python Flask) y `web/` limpios, y crea una carpeta aislada `mobile/` que copia los assets estáticos de `web/` y añade la capa nativa Capacitor:

```bash
# 1. Crear carpeta independiente del proyecto móvil
cd /Users/acorrochanon/.gemini/antigravity/scratch/boletus-madrid
mkdir -p mobile && cd mobile

# 2. Inicializar paquete Node y Capacitor + plugins esenciales de campo
npm init -y
npm install @capacitor/core @capacitor/cli @capacitor/ios @capacitor/android
npm install @capacitor/geolocation @capacitor/camera @capacitor/filesystem \
            @capacitor/network @capacitor/preferences @capacitor/push-notifications \
            @capacitor/status-bar @capacitor/haptics
# SQLite cifrado (SQLCipher) para setales privados offline:
npm install @capacitor-community/sqlite

# 3. Inicializar Capacitor (App ID reverse-DNS de Boletaria)
npx cap init "Boletaria" "es.boletaria.app" --web-dir www
```

#### Archivo `mobile/capacitor.config.ts`
Configuración clave para distinguir entre **desarrollo rápido** (conectado a tu servidor local) y **beta empaquetada para montaña** (assets locales en `www/` + llamadas API al backend HTTPS):

```typescript
import type { CapacitorConfig } from '@capacitor/cli';

const isLiveReload = process.env.CAP_LIVE_RELOAD === 'true';

const config: CapacitorConfig = {
  appId: 'es.boletaria.app',
  appName: 'Boletaria',
  webDir: 'www',
  server: isLiveReload
    ? {
        // Solo para desarrollo en casa con live-reload sobre tu túnel HTTPS:
        url: 'https://TU-TUNEL-HTTPS/studio',
        cleartext: false,
      }
    : {
        // Modo BETA / PRODUCCIÓN: carga los archivos empaquetados dentro del teléfono (offline-ready)
        androidScheme: 'https',
        iosScheme: 'capacitor',
      },
  plugins: {
    SplashScreen: {
      launchAutoHide: true,
      backgroundColor: '#FAF9F5',
    },
    PushNotifications: {
      presentationOptions: ['badge', 'sound', 'alert'],
    },
  },
};

export default config;
```

> **Detalle crucial de arquitectura (`API_BASE_URL`):** En `web/app.js`, actualmente las llamadas usan rutas relativas como `fetch("/api/summary")` y `${window.location.origin}/tiles/layer/...`. Al empaquetar `web/` dentro de `mobile/www/`, `window.location.origin` pasa a ser `capacitor://localhost` (iOS) o `https://localhost` (Android). Por tanto, al preparar la beta nativa, se introduce un pequeño helper `const API_BASE = window.__BOLETARIA_API_BASE__ || window.location.origin;` (inyectado en build de `mobile/www/`) y se habilita **CORS** en `src/boletus_madrid/api/server.py` para los orígenes `capacitor://localhost` y `https://localhost`.

#### Script de sincronización `web/` → `mobile/www/`
Añadir a `mobile/package.json`:
```json
{
  "scripts": {
    "sync:web": "rm -rf www && mkdir -p www && cp -R ../web/* www/ && cp www/index.html www/studio.html",
    "cap:sync": "npm run sync:web && npx cap sync",
    "ios:open": "npm run cap:sync && npx cap open ios",
    "android:open": "npm run cap:sync && npx cap open android"
  }
}
```

#### Generar proyectos nativos iOS y Android
```bash
cd /Users/acorrochanon/.gemini/antigravity/scratch/boletus-madrid/mobile
npm run sync:web
npx cap add ios
npx cap add android
npx cap sync
```

---

### 2.4 Permisos nativos obligatorios antes de compilar

#### iOS — `mobile/ios/App/App/Info.plist`
Añadir las cadenas de privacidad obligatorias en español (sin ellas, iOS cierra la app al pedir GPS o Cámara):

```xml
<key>NSLocationWhenInUseUsageDescription</key>
<string>Boletaria usa tu ubicación GPS para mostrarte tu posición sobre el mapa 3D, avisarte si entras en una zona prohibida y guardar tus setales privados.</string>
<key>NSLocationAlwaysAndWhenInUseUsageDescription</key>
<string>Boletaria puede avisarte mediante geovalla si entras en un Parque Nacional o coto restringido mientras caminas con la pantalla bloqueada.</string>
<key>NSCameraUsageDescription</key>
<string>Boletaria usa la cámara para fotografiar ejemplares en el monte e identificarlos con Boletáculo Vision.</string>
<key>NSPhotoLibraryAddUsageDescription</key>
<string>Permite guardar una copia de tus fotos de campo y el justificante QR de tus permisos.</string>
<key>UIFileSharingEnabled</key>
<false/>
```

#### Android — `mobile/android/app/src/main/AndroidManifest.xml`
Verificar que estén presentes:
```xml
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
<uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
<uses-permission android:name="android.permission.CAMERA" />
<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
```

---

### 2.5 Instalar la beta en tu iPhone (Cable USB 0 € o TestFlight)

#### Opción A — Instalación directa por cable USB (Apple ID gratuito, 7 días)
1. Conecta tu iPhone al Mac por cable USB-C / Lightning y pulsa **"Confiar"** en el iPhone.
2. En el iPhone, activa **Ajustes → Privacidad y seguridad → Modo de desarrollador → Activar** (reinicia el iPhone).
3. En tu Mac, abre Xcode con el proyecto:
   ```bash
   cd /Users/acorrochanon/.gemini/antigravity/scratch/boletus-madrid/mobile
   npm run ios:open
   ```
4. En Xcode:
   - Selecciona el proyecto **App** (icono azul izquierda) → pestaña **Signing & Capabilities**.
   - Marca **Automatically manage signing**.
   - En **Team**, añade tu Apple ID gratuito (`Personal Team`).
   - Si el Bundle Identifier `es.boletaria.app` da conflicto, usa temporalmente `es.boletaria.beta.<tuusuario>`.
5. En la barra superior de Xcode, selecciona tu **iPhone físico** como destino y pulsa **Run (▶ / `Cmd+R`)**.
6. La primera vez, en el iPhone ve a **Ajustes → General → Gestión de VPN y dispositivos → App de desarrollador → Confiar**.
7. ¡Listo! Ya puedes desconectar el cable y llevar la app al monte durante 7 días.

#### Opción B — Distribución por TestFlight (Apple Developer 99 $/año, 90 días, sin cables)
1. En **App Store Connect** (`appstoreconnect.apple.com`), crea el App Record `es.boletaria.app` ("Boletaria").
2. En Xcode, selecciona tu equipo de pago en **Signing & Capabilities** y selecciona destino **Any iOS Device (arm64)**.
3. Menú superior: **Product → Archive** → cuando termine, pulsa **Distribute App → TestFlight & App Store → Upload**.
4. En 10–15 minutos aparece la build en App Store Connect → pestaña **TestFlight → Pruebas internas** → añádete a ti mismo (disponible inmediatamente **sin revisión de Apple**).
5. Instala la app oficial **TestFlight** en tu iPhone y pulsa **Instalar Boletaria**. Caducidad: **90 días**; cada nueva versión te llega por notificación OTA.

---

### 2.6 Instalar la beta en tu Android (APK directo, 0 €)

```bash
cd /Users/acorrochanon/.gemini/antigravity/scratch/boletus-madrid/mobile
npm run cap:sync
cd android
./gradlew assembleDebug
```
El APK quedará generado en:
`mobile/android/app/build/outputs/apk/debug/app-debug.apk`

- **Instalación por cable (ADB):**
  ```bash
  adb install -r app/build/outputs/apk/debug/app-debug.apk
  ```
- **Instalación sin cable:** Envía `app-debug.apk` a tu Android por AirDrop/Telegram/Drive, ábrelo y acepta *"Instalar apps de origen desconocido"*. No caduca nunca.

---

## 3. Checklist de Prueba Real en el Monte (Protocolo de Validación de Campo)

Antes de invitar a betatesters externos, ejecuta esta validación física en una salida real (recomendado: **Valle del Lozoya — Pto. de la Morcuera / Pinar de Rascafría**, zona `guadarrama_lozoya` donde hay cambios claros de cobertura 4G → 0 barras y límites legales Parque Nacional vs Coto Rascafría).

### Fase previa (En casa con Wi-Fi, 10 min antes de salir)
- [ ] **P1 — Sesión y cuenta:** Abrir la app, verificar sesión iniciada, avatar y permiso de prueba/real cargado con **QR legible** en pantalla.
- [ ] **P2 — Descarga offline (Ruta B):** Descargar el paquete de `guadarrama_lozoya` (`z12–16` PNOA + DEM + capa Boletáculo® del día + vectoriales cotos). Verificar tamaño final (~38–42 MB) y estado *"Disponible sin conexión"*.
- [ ] **P3 — Simulación Modo Avión en casa:** Activar Modo Avión, cerrar completamente la app (swipe up), volver a abrirla y confirmar que el mapa 3D/2D, los cotos, las curvas de nivel y la capa de idoneidad cargan en **< 2 segundos**.

### Fase en campo (En el pinar, con **Modo Avión activado** salvo prueba de cobertura)
- [ ] **M1 — Visibilidad a pleno sol:** Comprobar contraste de la rampa de idoneidad Boletáculo®, líneas amarillas/rojas de cotos y controles táctiles con brillo al 80 % bajo luz de pinar.
- [ ] **M2 — Precisión GPS bajo dosel denso:** Activar punto azul GPS bajo cubierta cerrada de pino silvestre (`FCC > 65 %`). Medir tiempo hasta primer *fix* (< 15 s) y precisión reportada (< 8 m en móvil multibanda).
- [ ] **M3 — Geovalla de legalidad:** Acercarse al borde de zona regulada / Parque Nacional y verificar que el aviso visual de coto/prohibición coincide con la señalización física del monte.
- [ ] **M4 — Registro de setal privado 100 % offline:** Guardar 2 chinchetas (1 positiva con peso `0,8 kg` y nota; 1 negativa *Sin éxito*) en **Modo Avión**. Cerrar y reabrir la app: ambas chinchetas deben seguir visibles en el mapa y marcadas como *"Pendiente de sincronizar"*.
- [ ] **M5 — Consulta del permiso QR sin señal:** Abrir la tarjeta del permiso de Rascafría en Modo Avión y comprobar que el QR se muestra nítido y con brillo suficiente para ser escaneado por un agente forestal.
- [ ] **M6 — Cámara + Boletáculo Vision:** Hacer 3 fotos reales de hongos (o elementos de prueba) desde el móvil:
  - Sin cobertura: comprobar que se encolan correctamente con coordenadas GPS + altitud + timestamp (o devuelven diagnóstico < 150 ms si ya está activado el plugin CoreML/ONNX).
  - Verificar que se muestra siempre el banner de seguridad micológica.
- [ ] **M7 — Consumo de batería en 3 horas:** Anotar `% batería` al iniciar la ruta (ej. 100 %) y tras 3 h de paseo consultando el mapa cada 10–15 min (objetivo: consumo total **< 25–30 %** en 3 h; si supera el 40 %, revisar apagado del render WebGL al bloquear pantalla y forzar modo 2D por defecto en campo).

### Fase post-salida (Al recuperar cobertura 4G en el puerto o Wi-Fi en casa)
- [ ] **S1 — Sincronización automática:** Desactivar Modo Avión. Verificar en < 30 s que las 2 chinchetas offline pasan a estado *"Sincronizado"* y aparecen en `/api/findings` y en el calendario/diario de `/cuenta` sin duplicados.
- [ ] **S2 — Cola CV:** Confirmar que las fotos encoladas se procesan (o actualizan con *Recolector+*) automáticamente al recuperar señal.
- [ ] **S3 — Cero fugas de datos:** Confirmar que ningún archivo temporal sin cifrar deja coordenadas GPS en claro fuera de la BD SQLCipher.

---

## 4. Resumen de Tiempos y Recomendación de Arranque Inmediato

| Hito | Acción concreta | Esfuerzo estimado |
| :--- | :--- | :--- |
| **Hoy / Mañana (Día 1–2)** | Añadir `manifest.webmanifest`, iconos PNG, responsive bottom-sheet en `web/index.html` + `sw.js` básico y lanzar con `cloudflared tunnel --url http://127.0.0.1:8050` (o `tailscale serve`). **Ya tienes Boletaria en tu móvil.** | **4–6 horas** |
| **Próxima semana (Semana 1)** | Instalar Xcode, crear `mobile/` con Capacitor, empaquetar `web/`, añadir `API_BASE_URL` + CORS y compilar por cable USB en tu iPhone (0 €) / APK Android (0 €). | **2–3 días** |
| **Semana 2–3** | Implementar descarga de paquetes `PMTiles` locales por comarca + SQLite cifrado (SQLCipher) según [`OFFLINE_AND_CV_SPEC.md`](OFFLINE_AND_CV_SPEC.md) y subir primera build a **TestFlight**. | **5–8 días** |
