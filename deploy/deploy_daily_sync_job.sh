#!/usr/bin/env bash
set -euo pipefail

# Boletaria — Crea/actualiza el Cloud Run Job diario de sincronización meteorológica
# y evolución del calendario (`scripts/sync_weather_store.py`) + Cloud Scheduler.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

PROJECT_ID="${GCP_PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || true)}"
REGION="${GCP_REGION:-europe-west1}"
SCHEDULER_LOCATION="${GCP_SCHEDULER_LOCATION:-}"
SERVICE_NAME="${CLOUDRUN_SERVICE:-boletaria-api}"
JOB_NAME="${CLOUDRUN_SYNC_JOB:-boletaria-daily-sync}"
SCHEDULER_NAME="${CLOUDRUN_SYNC_SCHEDULER:-boletaria-daily-sync-cron}"
SCHEDULE="${SYNC_CRON_SCHEDULE:-30 6 * * *}"
TIMEZONE="${SYNC_CRON_TIMEZONE:-Europe/Madrid}"
SUPABASE_URL="${SUPABASE_URL:-}"
SERVICE_ACCOUNT="${CLOUDRUN_SERVICE_ACCOUNT:-}"
IMAGE_URI="${IMAGE_URI:-}"
RUN_NOW="false"
DRY_RUN="false"

usage() {
  cat <<EOF
Uso: $(basename "$0") [opciones]

Crea o actualiza el Cloud Run Job '${JOB_NAME}' (ejecutando scripts/sync_weather_store.py)
reutilizando la imagen ya desplegada de '${SERVICE_NAME}', y programa su disparo diario
en Cloud Scheduler (${SCHEDULE} ${TIMEZONE}).

Opciones:
  --project ID            GCP Project ID (por defecto: proyecto activo en gcloud)
  --region REGION         Región Cloud Run (por defecto: europe-west1)
  --scheduler-location L  Región Cloud Scheduler (por defecto: europe-west1 si --region=europe-southwest1)
  --service NAME          Servicio Cloud Run del que heredar la imagen (por defecto: boletaria-api)
  --job NAME              Nombre del Cloud Run Job (por defecto: boletaria-daily-sync)
  --scheduler NAME        Nombre del Cloud Scheduler job (por defecto: boletaria-daily-sync-cron)
  --schedule CRON         Expresión cron (por defecto: "30 6 * * *")
  --timezone TZ           Zona horaria (por defecto: Europe/Madrid)
  --supabase-url URL      URL pública del proyecto Supabase (obligatoria salvo que exista en el servicio)
  --service-account SA    Service Account de ejecución e invocación OAuth
  --image URI             Imagen Docker explícita (si se omite, se lee del servicio Cloud Run)
  --run-now               Ejecutar una sincronización inmediata de verificación (--wait)
  --dry-run               Mostrar comandos sin ejecutarlos
  -h, --help              Mostrar esta ayuda

Ejemplo:
  ./deploy/deploy_daily_sync_job.sh \\
    --project gen-lang-client-0672791012 \\
    --region europe-west1 \\
    --service boletaria-api \\
    --supabase-url https://toxvhyrpeolsisjdnzkx.supabase.co \\
    --service-account 166055848528-compute@developer.gserviceaccount.com \\
    --run-now
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project) PROJECT_ID="$2"; shift 2 ;;
    --region) REGION="$2"; shift 2 ;;
    --scheduler-location) SCHEDULER_LOCATION="$2"; shift 2 ;;
    --service) SERVICE_NAME="$2"; shift 2 ;;
    --job) JOB_NAME="$2"; shift 2 ;;
    --scheduler) SCHEDULER_NAME="$2"; shift 2 ;;
    --schedule) SCHEDULE="$2"; shift 2 ;;
    --timezone) TIMEZONE="$2"; shift 2 ;;
    --supabase-url) SUPABASE_URL="$2"; shift 2 ;;
    --service-account) SERVICE_ACCOUNT="$2"; shift 2 ;;
    --image) IMAGE_URI="$2"; shift 2 ;;
    --run-now) RUN_NOW="true"; shift ;;
    --dry-run) DRY_RUN="true"; shift ;;
    -h|--help) usage; exit 0 ;;
    *)
      echo "Error: opción desconocida '$1'" >&2
      usage
      exit 1
      ;;
  esac
done

if [[ -z "${PROJECT_ID}" || "${PROJECT_ID}" == "(unset)" ]]; then
  echo "Error: especifica --project <GCP_PROJECT_ID> o configura 'gcloud config set project <ID>'." >&2
  exit 1
fi

run_cmd() {
  if [[ "${DRY_RUN}" == "true" ]]; then
    printf '[dry-run]'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

# 1. Resolver imagen desplegada, SUPABASE_URL y Service Account desde el servicio Cloud Run si no se pasaron
if [[ -z "${IMAGE_URI}" ]]; then
  if [[ "${DRY_RUN}" == "true" ]]; then
    IMAGE_URI="europe-west1-docker.pkg.dev/${PROJECT_ID}/boletaria/${SERVICE_NAME}:latest"
  else
    IMAGE_URI="$(gcloud run services describe "${SERVICE_NAME}" \
      --project="${PROJECT_ID}" \
      --region="${REGION}" \
      --format='value(spec.template.spec.containers[0].image)')"
  fi
fi

if [[ -z "${IMAGE_URI}" ]]; then
  echo "Error: no se pudo resolver la imagen del servicio '${SERVICE_NAME}'. Pasa --image." >&2
  exit 1
fi

if [[ -z "${SERVICE_ACCOUNT}" && "${DRY_RUN}" != "true" ]]; then
  SERVICE_ACCOUNT="$(gcloud run services describe "${SERVICE_NAME}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --format='value(spec.template.spec.serviceAccountName)' 2>/dev/null || true)"
fi

if [[ -z "${SUPABASE_URL}" && "${DRY_RUN}" != "true" ]]; then
  SUPABASE_URL="$(gcloud run services describe "${SERVICE_NAME}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --format="value(spec.template.spec.containers[0].env.filter(name:SUPABASE_URL).extract(value))" 2>/dev/null || true)"
fi

if [[ -z "${SUPABASE_URL}" ]]; then
  echo "Error: especifica --supabase-url <https://xxxx.supabase.co>." >&2
  exit 1
fi

if [[ -z "${SERVICE_ACCOUNT}" ]]; then
  echo "Error: especifica --service-account <sa@project.iam.gserviceaccount.com> para OAuth de Cloud Scheduler." >&2
  exit 1
fi

if [[ -z "${SCHEDULER_LOCATION}" ]]; then
  if [[ "${REGION}" == "europe-southwest1" ]]; then
    SCHEDULER_LOCATION="europe-west1"
  else
    SCHEDULER_LOCATION="${REGION}"
  fi
fi

echo "==> Proyecto:        ${PROJECT_ID}"
echo "==> Región:          ${REGION}"
echo "==> Imagen:          ${IMAGE_URI}"
echo "==> Cloud Run Job:   ${JOB_NAME}"
echo "==> Scheduler:       ${SCHEDULER_NAME} (${SCHEDULE} ${TIMEZONE}, location=${SCHEDULER_LOCATION})"
echo "==> Service Account: ${SERVICE_ACCOUNT}"

# 2. Preparar variables de entorno y secretos de Secret Manager
ENV_PAIRS=(
  "BOLETARIA_ENV=production"
  "BOLETARIA_LOG_LEVEL=INFO"
  "MPLCONFIGDIR=/tmp/matplotlib"
  "PYTHONPATH=src"
  "BOLETARIA_STORAGE_BACKEND=supabase"
  "SUPABASE_URL=${SUPABASE_URL}"
  "BOLETARIA_MAP_MEMORY_MB=${MAP_MEMORY_MB:-650}"
)
ENV_STRING="$(IFS=,; echo "${ENV_PAIRS[*]}")"

SECRET_MAP=(
  "SUPABASE_SERVICE_ROLE_KEY:supabase-service-role-key"
  "AEMET_API_KEY:aemet-api-key"
  "GEMINI_API_KEY:gemini-api-key"
)
SECRET_PAIRS=()
for entry in "${SECRET_MAP[@]}"; do
  env_key="${entry%%:*}"
  secret_name="${entry#*:}"
  if [[ "${DRY_RUN}" == "true" ]] || gcloud secrets describe "${secret_name}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    SECRET_PAIRS+=("${env_key}=${secret_name}:latest")
  else
    echo "    [aviso] Secreto '${secret_name}' no encontrado en Secret Manager; se omite ${env_key}."
  fi
done

# 3. Crear o actualizar el Cloud Run Job (idempotente)
JOB_ACTION="create"
if [[ "${DRY_RUN}" != "true" ]] && gcloud run jobs describe "${JOB_NAME}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}" >/dev/null 2>&1; then
  JOB_ACTION="update"
fi

echo "==> Ejecutando gcloud run jobs ${JOB_ACTION} ${JOB_NAME}..."
JOB_CMD=(
  gcloud run jobs "${JOB_ACTION}" "${JOB_NAME}"
  --project="${PROJECT_ID}"
  --region="${REGION}"
  --image="${IMAGE_URI}"
  --service-account="${SERVICE_ACCOUNT}"
  --cpu=2
  --memory="${CLOUDRUN_SYNC_MEMORY:-2Gi}"
  --task-timeout=1200s
  --max-retries=1
  --command=python3
  --args=scripts/sync_weather_store.py
  --set-env-vars="${ENV_STRING}"
)
if [[ ${#SECRET_PAIRS[@]} -gt 0 ]]; then
  SECRET_STRING="$(IFS=,; echo "${SECRET_PAIRS[*]}")"
  JOB_CMD+=(--set-secrets="${SECRET_STRING}")
fi
run_cmd "${JOB_CMD[@]}"

# 4. Habilitar Cloud Scheduler API y otorgar roles/run.invoker al Service Account sobre el Job
echo "==> Verificando API cloudscheduler.googleapis.com y permiso roles/run.invoker..."
run_cmd gcloud services enable cloudscheduler.googleapis.com --project="${PROJECT_ID}"
run_cmd gcloud run jobs add-iam-policy-binding "${JOB_NAME}" \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --member="serviceAccount:${SERVICE_ACCOUNT}" \
  --role="roles/run.invoker"

# 5. Crear o actualizar el trigger diario de Cloud Scheduler (Cloud Run Jobs v2 :run)
JOB_RUN_URI="https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/${JOB_NAME}:run"
SCHED_ACTION="create"
if [[ "${DRY_RUN}" != "true" ]] && gcloud scheduler jobs describe "${SCHEDULER_NAME}" \
    --project="${PROJECT_ID}" \
    --location="${SCHEDULER_LOCATION}" >/dev/null 2>&1; then
  SCHED_ACTION="update"
fi

echo "==> Ejecutando gcloud scheduler jobs ${SCHED_ACTION} http ${SCHEDULER_NAME} (${SCHEDULER_LOCATION})..."
run_cmd gcloud scheduler jobs "${SCHED_ACTION}" http "${SCHEDULER_NAME}" \
  --project="${PROJECT_ID}" \
  --location="${SCHEDULER_LOCATION}" \
  --schedule="${SCHEDULE}" \
  --time-zone="${TIMEZONE}" \
  --uri="${JOB_RUN_URI}" \
  --http-method=POST \
  --oauth-service-account-email="${SERVICE_ACCOUNT}" \
  --oauth-token-scope="https://www.googleapis.com/auth/cloud-platform"

# 6. Ejecución inmediata opcional de verificación
if [[ "${RUN_NOW}" == "true" ]]; then
  echo "==> Lanzando ejecución inmediata de verificación de '${JOB_NAME}'..."
  run_cmd gcloud run jobs execute "${JOB_NAME}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --wait
fi

echo ""
echo "==> Cloud Run Job '${JOB_NAME}' y Cloud Scheduler '${SCHEDULER_NAME}' configurados correctamente."
