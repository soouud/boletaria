# Boletaria Mobile — Guía de EAS Build, TestFlight y Producción

Esta guía describe los pasos completos para pasar la aplicación móvil de **Boletaria** (`mobile/`) desde desarrollo en Expo Go hasta un **EAS Development Build**, pruebas internas en **TestFlight / APK** y publicación en **App Store / Google Play**.

---

## 1. Requisitos previos

- **Node.js 20+** y `npm` instalados en tu Mac.
- Cuenta gratuita o de equipo en **Expo (EAS)**: [https://expo.dev](https://expo.dev).
- Cuenta de **Apple Developer Program** (para compilaciones iOS, certificados, Push Notifications y TestFlight).
- Cuenta de **Google Play Console** (opcional, para distribución Android).
- Backend de Boletaria desplegado y accesible por HTTPS (por defecto configurado en `https://api.boletaria.es` dentro de `mobile/eas.json`).

---

## 2. Instalar EAS CLI e inicializar el proyecto

Desde la carpeta `mobile/`:

```bash
npm install -g eas-cli
eas login
cd /Users/acorrochanon/.gemini/antigravity/scratch/boletus-madrid/mobile
eas init
```

`eas init` vinculará el proyecto a tu cuenta de Expo y añadirá `extra.eas.projectId` automáticamente en `mobile/app.json`.

> **Nota sobre notificaciones push:** Una vez ejecutado `eas init`, puedes exportar el identificador en `eas.json` como `EXPO_PUBLIC_EAS_PROJECT_ID` para que `getExpoPushTokenAsync({ projectId })` obtenga el token push de Expo en compilaciones nativas.

---

## 3. Instalar paquetes nativos opcionales (Push y Google Sign-In)

Para mantener compatibilidad inmediata con **Expo Go** durante el desarrollo local, los módulos nativos opcionales no se han pre-registrado en `app.json` antes de instalarlos. Cuando vayas a generar tu **EAS Development Build** o **TestFlight**, instálalos desde `mobile/`:

```bash
cd /Users/acorrochanon/.gemini/antigravity/scratch/boletus-madrid/mobile

# 1. Notificaciones Push nativas (APNs / FCM)
npx expo install expo-notifications

# 2. Inicio de sesión nativo con Google OAuth
npx expo install @react-native-google-signin/google-signin
```

Después de instalarlos, añade sus plugins en el array `"plugins"` de `mobile/app.json`:

```json
"plugins": [
  "expo-audio",
  "expo-notifications",
  [
    "@react-native-google-signin/google-signin",
    {
      "iosUrlScheme": "com.googleusercontent.apps.TU_IOS_CLIENT_ID_REVERSO"
    }
  ]
]
```

> El helper `mobile/src/utils/notifications.ts` detecta automáticamente `expo-notifications` en tiempo de ejecución: en Expo Go sincroniza las preferencias de forma segura sin fallar, y en EAS Build solicita permisos nativos y registra el `ExponentPushToken` en `POST /api/notifications/register`.

---

## 4. Perfiles de compilación en `mobile/eas.json`

`mobile/eas.json` incluye tres perfiles preparados:

- **`development`**: genera un *Development Client* (`developmentClient: true`, distribución interna) para probar módulos nativos en tu iPhone/Android conectado al servidor local.
- **`preview`**: genera una compilación interna lista para pruebas en dispositivo físico (TestFlight interno / APK de Android) apuntando a `EXPO_PUBLIC_API_URL=https://api.boletaria.es`.
- **`production`**: genera el binario de tienda con `autoIncrement: true` y `EXPO_PUBLIC_API_URL=https://api.boletaria.es`.

### Comandos de compilación

```bash
cd /Users/acorrochanon/.gemini/antigravity/scratch/boletus-madrid/mobile

# Compilación de desarrollo con Dev Client (iOS)
eas build --platform ios --profile development

# Compilación de pruebas internas (Preview / Ad-hoc / APK)
eas build --platform ios --profile preview
eas build --platform android --profile preview

# Compilación de producción (App Store / Google Play)
eas build --platform ios --profile production
eas build --platform android --profile production
```

---

## 5. Envío a TestFlight y revisión de App Store

1. Edita el bloque `submit.production.ios` en `mobile/eas.json` con tus credenciales reales de App Store Connect:
   - `appleId`: correo de tu Apple ID.
   - `ascAppId`: identificador numérico de la app en App Store Connect.
   - `appleTeamId`: Team ID de 10 caracteres (visible en Apple Developer Portal -> Membership).
2. Sube la compilación más reciente a TestFlight:

```bash
eas submit --platform ios --profile production
```

### Checklist obligatorio de Apple App Store Review (ya cubierto en código)

- **Eliminación de cuenta (Guideline 5.1.1(v)):** Implementada en **Cuenta -> Eliminar cuenta permanentemente** con doble confirmación y llamada a `DELETE /api/auth/account` (borra usuario, setales privados, zonas favoritas, permisos, tokens push y avisos).
- **Textos de permisos en español (`mobile/app.json`):** Incluidos `NSLocationWhenInUseUsageDescription`, `NSCameraUsageDescription`, `NSPhotoLibraryUsageDescription` y `NSUserNotificationsUsageDescription`.
- **Autenticación real con JWT:** Todas las llamadas a la API, Vision y el WebView 3D adjuntan `Authorization: Bearer <token>`, aislando estrictamente los setales privados por usuario.

---

## 6. Configuración de Google OAuth

1. En **Google Cloud Console -> APIs y servicios -> Credenciales**:
   - Crea un **ID de cliente OAuth para iOS** con Bundle ID `es.boletaria.app`.
   - Crea un **ID de cliente OAuth para Android** con paquete `es.boletaria.app` y la huella SHA-1 obtenida con `eas credentials --platform android`.
   - Crea un **ID de cliente OAuth para aplicación web** (`Web Client ID`) para verificar el `id_token` en el backend (`POST /api/auth/google`).
2. Configura la variable de entorno del backend si restringes audiencias de Google OAuth y asegúrate de activar `BOLETARIA_ENV=production` y un `BOLETARIA_JWT_SECRET` seguro en el servidor.

---

## 7. Verificación de Universal Links (iOS) y App Links (Android)

Al compartir un punto desde Studio 3D (por ejemplo por WhatsApp), Boletaria genera enlaces HTTPS clicables del formato:

```text
https://boletaria.es/studio?lat=40.88000&lon=-3.82000&species=edulis&date=2026-10-15&zone=guadarrama_lozoya
```

### Configuración ya incluida en la app

- **iOS (`mobile/app.json`):** `ios.associatedDomains: ["applinks:boletaria.es", "applinks:www.boletaria.es"]`.
- **Android (`mobile/app.json`):** `android.intentFilters` con `autoVerify: true` para `https://boletaria.es/studio` y `https://www.boletaria.es/studio`, más el esquema `boletaria://studio`.

### Verificación en el servidor `boletaria.es`

Asegúrate de que tu dominio público sirva con HTTPS válido (sin redirecciones 301/302 en las rutas `.well-known` y con `Content-Type: application/json`):

1. **iOS AASA:**
   ```bash
   curl -i https://boletaria.es/.well-known/apple-app-site-association
   ```
   Debe incluir `TEAM_ID.es.boletaria.app` (configura `BOLETARIA_APPLE_TEAM_ID` en el backend) y las rutas `["/studio*", "/mapa*"]`.

2. **Android Digital Asset Links:**
   ```bash
   curl -i https://boletaria.es/.well-known/assetlinks.json
   ```
   Debe devolver `package_name: "es.boletaria.app"` con la huella SHA-256 de la clave de firma de EAS/Google Play (`BOLETARIA_ANDROID_SHA256` en el backend).

3. **Prueba real en dispositivo (iPhone / Android con EAS Build instalado):**
   - Comparte un punto desde el inspector del mapa por WhatsApp o pégalo en Apple Notes.
   - Al pulsar el enlace `https://boletaria.es/studio?...`, la app de Boletaria se abrirá directamente en la pestaña **Studio**, volará a las coordenadas y abrirá el inspector microclimático del enclave.
