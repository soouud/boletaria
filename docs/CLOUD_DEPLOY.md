# Guía de Despliegue en Producción — Boletaria (Cloud Run + Supabase)

Esta guía resume los pasos prácticos para poner en producción el backend geoespacial 3D de **Boletaria** en **Google Cloud Run (`europe-west1`, Bélgica — compatible con Domain Mappings y Cloud Scheduler)** con base de datos y almacenamiento privado en **Supabase**, dominio personalizado **`boletaria.es`** con Universal Links / App Links y alertas diarias vía **Cloud Scheduler**.

---

## 1. Configuración de Supabase (PostgreSQL + RLS + Storage)

1. Crea un proyecto nuevo en [Supabase](https://supabase.com/dashboard) seleccionando la región europea más cercana (por ejemplo, `eu-west-1` o `eu-central-1`).
2. Abre **SQL Editor** en el panel de Supabase y ejecuta íntegro el script idempotente:
   - `deploy/supabase/001_init_schema.sql`
   - Este script crea las tablas multiusuario (`profiles`, `custom_zones`, `permits`, `findings`, `vision_images`, `recolector_usage`, `push_tokens`, `calendar_watches`, `contact_messages`), el trigger de auto-perfil sobre `auth.users` y políticas estrictas de **Row Level Security (`auth.uid() = user_id`)**.
3. Ejecuta después `deploy/supabase/002_app_storage.sql` (también se puede repetir sin daño). **Sin él, la app no puede guardar cuentas.** Crea:
   - la tabla `app_documents` (cuenta, plan, permisos, zonas, colectas, cupos), a la que solo entra el servidor;
   - los números de identificación de setales, avisos y móviles;
   - el bucket privado `boletaria-media`, para fotos, justificantes e informes PDF.
   - Los buckets `vision-images` y `permit-docs` de la 001 no se usan.
4. Ejecuta también `deploy/supabase/003_weather_history.sql` (idempotente). Crea las 4 tablas persistentes de meteorología y evolución del calendario (`daily_weather`, `forecast_snapshots`, `calendar_forecast_history`, `shadow_predictions`) con RLS cerrado solo al `service_role`. Sin este script, la gráfica diaria de evolución de previsión en Cloud Run no persiste entre reinicios de contenedor.
5. Anota las credenciales desde **Project Settings → API**:
   - `SUPABASE_URL` (Project URL)
   - `SUPABASE_JWT_SECRET` (JWT Secret)
   - `SUPABASE_SERVICE_ROLE_KEY` (service_role secret — **solo en servidor**, nunca en la app móvil)
6. Comprueba el proyecto **antes de desplegar**. Escribe y borra un dato de prueba:

```bash
SUPABASE_URL="https://TU_REF.supabase.co" SUPABASE_SERVICE_ROLE_KEY="TU_CLAVE" PYTHONPATH=src python3 scripts/check_supabase.py
```

### Qué se guarda y dónde

El disco de Cloud Run se borra al apagarse cada instancia. Con `BOLETARIA_STORAGE_BACKEND=supabase`:

| Dato | Dónde |
|---|---|
| Setales | tabla `findings` |
| Perfil, plan, permisos, zonas, colectas, listas de fotos e informes | `app_documents`, clave `account:<usuario>` |
| Cupos de Recolector+ y tope diario de Gemini | `app_documents`, claves `usage:<usuario>` y `gemini_budget` |
| Fotos, justificantes y PDF | bucket `boletaria-media`, carpeta `<usuario>/` |
| Móviles y días vigilados | tablas `push_tokens` y `calendar_watches` |
| Mensajes de contacto | tabla `contact_messages` |
| Meteorología diaria, instantáneas de previsión, evolución del calendario y modelo sombra | tablas `daily_weather`, `forecast_snapshots`, `calendar_forecast_history`, `shadow_predictions` (`003_weather_history.sql`) |
| Caché de teselas y mapas calculados | disco del contenedor: se vuelven a generar bajo demanda |

- Si faltan las claves, **la app no arranca**. Es a propósito: arrancar sin ellas perdería datos en silencio.
- Si Supabase no responde, la app contesta con un error 503 y no escribe nada.
- Sin esa variable (en desarrollo), todo sigue en ficheros locales.
- Quien navega sin cuenta sigue en el disco del contenedor.

---

## 2. Despliegue en Google Cloud Run (`europe-west1`, Bélgica)

### 2.1. Prerrequisitos y APIs de GCP

```bash
export PROJECT_ID="boletaria-prod"
export REGION="europe-west1"

gcloud config set project "${PROJECT_ID}"
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  secretmanager.googleapis.com \
  cloudscheduler.googleapis.com
```

### 2.2. Service Account y Secret Manager

Crea una cuenta de servicio dedicada para Cloud Run con acceso de lectura a secretos:

```bash
gcloud iam service-accounts create boletaria-run-sa \
  --display-name="Boletaria Cloud Run Runtime"

gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:boletaria-run-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"
```

Registra los secretos obligatorios en Secret Manager:

```bash
# Genera un secreto JWT fuerte (64 bytes hex)
openssl rand -hex 32 | gcloud secrets create boletaria-jwt-secret --data-file=-

# Credenciales de Supabase, AEMET y Gemini
printf '%s' "TU_SUPABASE_JWT_SECRET"        | gcloud secrets create supabase-jwt-secret --data-file=-
printf '%s' "TU_SUPABASE_SERVICE_ROLE_KEY"  | gcloud secrets create supabase-service-role-key --data-file=-
printf '%s' "TU_AEMET_API_KEY"              | gcloud secrets create aemet-api-key --data-file=-
printf '%s' "TU_GEMINI_API_KEY"             | gcloud secrets create gemini-api-key --data-file=-

# Códigos de invitación de la beta, separados por comas. Sin este secreto nadie puede crear una cuenta
printf '%s' "$(openssl rand -hex 6)"         | gcloud secrets create boletaria-invite-codes --data-file=-
```

### 2.3. Build con Cloud Build y Deploy

Opción A — Script automatizado (`deploy/deploy_cloudrun.sh`):

```bash
./deploy/deploy_cloudrun.sh \
  --project "${PROJECT_ID}" \
  --region europe-west1 \
  --service boletaria-api \
  --service-account "boletaria-run-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
  --supabase-url "https://TU_REF.supabase.co" \
  --apple-team-id "TU_APPLE_TEAM_ID" \
  --android-sha256 "AA:BB:CC:..." \
  --min-instances 0 \
  --max-instances 10
```

> **Consejo:** cambia `--min-instances 1` cuando pases a tráfico real de usuarios para eliminar el arranque en frío (cold start) al cargar las capas geoespaciales.

Opción B — Despliegue declarativo con `deploy/cloudrun.yaml`:

1. Sustituye `REPLACE_SUPABASE_REF`, `REPLACE_APPLE_TEAM_ID` y `REPLACE_ANDROID_SHA256_FINGERPRINT` en `deploy/cloudrun.yaml`.
2. Ejecuta:

```bash
./deploy/deploy_cloudrun.sh --project "${PROJECT_ID}" --use-yaml
```

### 2.4. Verificación de salud

```bash
SERVICE_URL="$(gcloud run services describe boletaria-api --region=europe-west1 --format='value(status.url)')"
curl -fsS "${SERVICE_URL}/api/health"   # debe decir "user_data": "supabase"
```

---

## 3. Dominio personalizado (`boletaria.es`) y Universal Links

### 3.1. Mapear `boletaria.es` y `api.boletaria.es`

1. Verifica la propiedad de `boletaria.es` en Google Search Console / Cloud Domains.
2. Asocia los dominios al servicio Cloud Run (o mediante Cloud Load Balancing + certificado SSL gestionado):

```bash
gcloud beta run domain-mappings create \
  --service boletaria-api \
  --domain api.boletaria.es \
  --region europe-west1

gcloud beta run domain-mappings create \
  --service boletaria-api \
  --domain boletaria.es \
  --region europe-west1
```

3. Crea en tu proveedor DNS los registros `A`/`AAAA` (para el ápice `boletaria.es`) y `CNAME` (`ghs.googlehosted.com.` para `api.boletaria.es` y `www.boletaria.es`) que te devuelva `gcloud beta run domain-mappings describe`.

### 3.2. Verificación de Universal Links (iOS) y App Links (Android)

Una vez activo el certificado TLS sobre `https://boletaria.es`, comprueba que ambos manifiestos responden `200 OK` con `Content-Type: application/json` y sin redirecciones:

```bash
curl -i https://boletaria.es/.well-known/apple-app-site-association
curl -i https://boletaria.es/.well-known/assetlinks.json
```

Verifica que:
- `apple-app-site-association` contiene `<BOLETARIA_APPLE_TEAM_ID>.es.boletaria.app` con las rutas `["/studio*", "/mapa*"]`.
- `assetlinks.json` contiene `package_name: "es.boletaria.app"` y la huella SHA-256 del keystore de producción de EAS / Google Play App Signing.
- Al pulsar un enlace compartido por WhatsApp (`https://boletaria.es/studio?lat=...&lon=...&species=edulis&date=...&zone=...`), iOS y Android abren directamente la app nativa **Boletaria**.

---

## 4. Alertas diarias Push con Cloud Run Jobs + Cloud Scheduler

El worker `scripts/send_daily_alerts.py` evalúa los días vigilados en `calendar_watches` con `MultiZoneEngine` y envía notificaciones push concisas en español vía Expo (`https://exp.host/--/api/v2/push/send`).

### 4.1. Prueba local en modo `--dry-run`

```bash
PYTHONPATH=src python3 scripts/send_daily_alerts.py --dry-run
```

### 4.2. Crear Cloud Run Job diario (`europe-west1`)

Reutiliza la misma imagen Docker ya construida en Artifact Registry:

```bash
export IMAGE_URI="europe-west1-docker.pkg.dev/${PROJECT_ID}/boletaria/boletaria-api:latest"

gcloud run jobs create boletaria-daily-alerts \
  --region europe-west1 \
  --image "${IMAGE_URI}" \
  --service-account "boletaria-run-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
  --cpu 2 \
  --memory 2Gi \
  --task-timeout 300s \
  --max-retries 1 \
  --command python3 \
  --args "scripts/send_daily_alerts.py,--horizon-days,14" \
  --set-env-vars "BOLETARIA_ENV=production,MPLCONFIGDIR=/tmp/matplotlib,BOLETARIA_STORAGE_BACKEND=supabase,SUPABASE_URL=https://TU_REF.supabase.co" \
  --set-secrets "AEMET_API_KEY=aemet-api-key:latest,SUPABASE_SERVICE_ROLE_KEY=supabase-service-role-key:latest"
```

> Las variables de Supabase son imprescindibles: sin ellas, la tarea busca los avisos en su propio disco vacío y no envía nada.
>
> Si usas Expo Access Token en producción, añádelo también como secreto `EXPO_ACCESS_TOKEN=expo-access-token:latest`.

Prueba una ejecución manual del job:

```bash
gcloud run jobs execute boletaria-daily-alerts --region europe-west1 --wait
```

### 4.3. Programar Cloud Scheduler (07:30 hora de Madrid)

```bash
gcloud iam service-accounts create boletaria-scheduler-sa \
  --display-name="Boletaria Cloud Scheduler Invoker"

gcloud run jobs add-iam-policy-binding boletaria-daily-alerts \
  --region europe-west1 \
  --member="serviceAccount:boletaria-scheduler-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
  --role="roles/run.invoker"

gcloud scheduler jobs create http boletaria-daily-alerts-cron \
  --location europe-west1 \
  --schedule "30 7 * * *" \
  --time-zone "Europe/Madrid" \
  --uri "https://europe-west1-run.googleapis.com/apis/run.googleapis.com/v1/namespaces/${PROJECT_ID}/jobs/boletaria-daily-alerts:run" \
  --http-method POST \
  --oauth-service-account-email "boletaria-scheduler-sa@${PROJECT_ID}.iam.gserviceaccount.com"
```

Con esto, todos los días a las **07:30 (Europe/Madrid)** se recalcula la idoneidad de las comarcas vigiladas y se envían las alertas push a los dispositivos registrados.

### 4.4. Sincronización diaria de meteorología y evolución del calendario (`boletaria-daily-sync`)

Para que las observaciones diarias (AEMET + Open-Meteo), las instantáneas de previsión y la gráfica de **evolución diaria del calendario** (`calendar_forecast_history`) se actualicen cada mañana en Supabase antes de las alertas push (y se compartan entre todas las instancias de Cloud Run), despliega el Cloud Run Job **`boletaria-daily-sync`** y su disparo de Cloud Scheduler (**06:30 Europe/Madrid**) con el script idempotente `deploy/deploy_daily_sync_job.sh` (reutiliza la imagen ya desplegada de `boletaria-api` sin recompilar Docker):

```bash
./deploy/deploy_daily_sync_job.sh \
  --project "${PROJECT_ID}" \
  --region europe-west1 \
  --service boletaria-api \
  --supabase-url "https://TU_REF.supabase.co" \
  --service-account "boletaria-run-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
  --run-now
```

- Requiere haber ejecutado previamente `deploy/supabase/003_weather_history.sql` en Supabase.
- Configura `2 vCPU / 4 GiB RAM`, timeout `900s`, `BOLETARIA_STORAGE_BACKEND=supabase` y los secretos de Secret Manager (`supabase-service-role-key`, `aemet-api-key`, `gemini-api-key`).
- Con `--run-now` lanza una primera ejecución inmediata con `--wait` para verificar el llenado de `daily_weather`, `forecast_snapshots` y `calendar_forecast_history`.
