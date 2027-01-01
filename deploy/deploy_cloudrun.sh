#!/usr/bin/env bash
set -euo pipefail

# Boletaria — Build con Cloud Build y despliegue en Google Cloud Run (europe-west1 / Bélgica)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

PROJECT_ID="${GCP_PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || true)}"
REGION="${GCP_REGION:-europe-west1}"
SERVICE_NAME="${CLOUDRUN_SERVICE:-boletaria-api}"
AR_REPO="${CLOUDRUN_REPO:-boletaria}"
IMAGE_TAG="${IMAGE_TAG:-$(git -C "${PROJECT_ROOT}" rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)}"
MIN_INSTANCES="${MIN_INSTANCES:-0}"
MAX_INSTANCES="${MAX_INSTANCES:-10}"
STORAGE_BACKEND="${BOLETARIA_STORAGE_BACKEND:-supabase}"
SUPABASE_URL="${SUPABASE_URL:-}"
APPLE_TEAM_ID="${BOLETARIA_APPLE_TEAM_ID:-}"
ANDROID_SHA256="${BOLETARIA_ANDROID_SHA256:-}"
SERVICE_ACCOUNT="${CLOUDRUN_SERVICE_ACCOUNT:-}"
USE_YAML="false"
SKIP_BUILD="false"
DRY_RUN="false"

usage() {
  cat <<EOF
Uso: $(basename "$0") [opciones]

Construye la imagen Docker con Google Cloud Build y despliega Boletaria API en Cloud Run
en la región europea (europe-west1, compatible con Domain Mappings y Cloud Scheduler).

Opciones:
  --project ID            GCP Project ID (por defecto: proyecto activo en gcloud)
  --region REGION         Región Cloud Run (por defecto: europe-west1)
  --service NAME          Nombre del servicio Cloud Run (por defecto: boletaria-api)
  --repo NAME             Repositorio Artifact Registry (por defecto: boletaria)
  --tag TAG               Etiqueta de imagen (por defecto: git short SHA o timestamp)
  --min-instances N       Instancias mínimas (por defecto: 0; usar 1 para cero cold starts)
  --max-instances N       Instancias máximas (por defecto: 10)
  --storage-backend MODE  local | gcs | supabase (por defecto: supabase)
  --supabase-url URL      URL pública del proyecto Supabase
  --apple-team-id ID      Apple Developer Team ID (Universal Links)
  --android-sha256 SHA    Huella SHA-256 del keystore Android (App Links)
  --service-account SA    Service Account de ejecución en Cloud Run
  --use-yaml              Desplegar aplicando deploy/cloudrun.yaml (replace)
  --skip-build            Omitir Cloud Build y desplegar la etiqueta indicada
  --dry-run               Mostrar comandos sin ejecutarlos
  -h, --help              Mostrar esta ayuda

Ejemplo:
  ./deploy/deploy_cloudrun.sh \\
    --project boletaria-prod \\
    --region europe-west1 \\
    --supabase-url https://abcdef123456.supabase.co \\
    --min-instances 1
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project) PROJECT_ID="$2"; shift 2 ;;
    --region) REGION="$2"; shift 2 ;;
    --service) SERVICE_NAME="$2"; shift 2 ;;
    --repo) AR_REPO="$2"; shift 2 ;;
    --tag) IMAGE_TAG="$2"; shift 2 ;;
    --min-instances) MIN_INSTANCES="$2"; shift 2 ;;
    --max-instances) MAX_INSTANCES="$2"; shift 2 ;;
    --storage-backend) STORAGE_BACKEND="$2"; shift 2 ;;
    --supabase-url) SUPABASE_URL="$2"; shift 2 ;;
    --apple-team-id) APPLE_TEAM_ID="$2"; shift 2 ;;
    --android-sha256) ANDROID_SHA256="$2"; shift 2 ;;
    --service-account) SERVICE_ACCOUNT="$2"; shift 2 ;;
    --use-yaml) USE_YAML="true"; shift ;;
    --skip-build) SKIP_BUILD="true"; shift ;;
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

IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}/${SERVICE_NAME}:${IMAGE_TAG}"

run_cmd() {
  if [[ "${DRY_RUN}" == "true" ]]; then
    printf '[dry-run]'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

echo "==> Proyecto:  ${PROJECT_ID}"
echo "==> Región:    ${REGION}"
echo "==> Servicio:  ${SERVICE_NAME}"
echo "==> Imagen:    ${IMAGE_URI}"

# 1. Asegurar repositorio en Artifact Registry
if [[ "${DRY_RUN}" == "true" ]]; then
  echo "==> Verificando/creando repositorio Artifact Registry '${AR_REPO}'..."
  run_cmd gcloud artifacts repositories create "${AR_REPO}" \
    --project="${PROJECT_ID}" \
    --repository-format=docker \
    --location="${REGION}" \
    --description="Boletaria Docker images"
else
  if ! gcloud artifacts repositories describe "${AR_REPO}" \
      --project="${PROJECT_ID}" \
      --location="${REGION}" >/dev/null 2>&1; then
    echo "==> Creando repositorio Artifact Registry '${AR_REPO}' en ${REGION}..."
    gcloud artifacts repositories create "${AR_REPO}" \
      --project="${PROJECT_ID}" \
      --repository-format=docker \
      --location="${REGION}" \
      --description="Boletaria Docker images"
  fi
fi

# 2. Construir y subir la imagen con Cloud Build
if [[ "${SKIP_BUILD}" != "true" ]]; then
  echo "==> Construyendo imagen con Cloud Build..."
  run_cmd gcloud builds submit "${PROJECT_ROOT}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --tag="${IMAGE_URI}"
fi

# 3. Desplegar en Cloud Run
if [[ "${USE_YAML}" == "true" ]]; then
  echo "==> Desplegando manifiesto deploy/cloudrun.yaml..."
  TMP_MANIFEST="$(mktemp /tmp/boletaria-cloudrun.XXXXXX.yaml)"
  trap 'rm -f "${TMP_MANIFEST}"' EXIT
  sed \
    -e "s|REPLACE_PROJECT_ID|${PROJECT_ID}|g" \
    -e "s|REPLACE_IMAGE_TAG|${IMAGE_TAG}|g" \
    "${SCRIPT_DIR}/cloudrun.yaml" > "${TMP_MANIFEST}"
  run_cmd gcloud run services replace "${TMP_MANIFEST}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}"
else
  echo "==> Desplegando servicio '${SERVICE_NAME}' en Cloud Run (${REGION})..."

  ENV_PAIRS=(
    "BOLETARIA_ENV=production"
    "BOLETARIA_LOG_LEVEL=INFO"
    "MPLCONFIGDIR=/tmp/matplotlib"
    "BOLETARIA_STORAGE_BACKEND=${STORAGE_BACKEND}"
    "BOLETARIA_LOCK_PLAN_SWITCH=true"
    "BOLETARIA_PRIVILEGED_EMAILS=${PRIVILEGED_EMAILS:-acorrochanon@gmail.com}"
    "RECOLECTOR_GEMINI_MODEL=${GEMINI_MODEL:-gemini-3.5-flash-lite}"
    "RECOLECTOR_GLOBAL_DAILY_GEMINI_CAP=${GEMINI_DAILY_CAP:-300}"
    "RECOLECTOR_DAILY_USER_LIMIT=${DAILY_USER_LIMIT:-5}"
    "BOLETARIA_MAP_MEMORY_MB=${MAP_MEMORY_MB:-650}"
    "GUNICORN_WORKERS=${GUNICORN_WORKERS:-1}"
  )
  [[ -n "${SUPABASE_URL}" ]] && ENV_PAIRS+=("SUPABASE_URL=${SUPABASE_URL}")
  [[ -n "${APPLE_TEAM_ID}" ]] && ENV_PAIRS+=("BOLETARIA_APPLE_TEAM_ID=${APPLE_TEAM_ID}")
  [[ -n "${ANDROID_SHA256}" ]] && ENV_PAIRS+=("BOLETARIA_ANDROID_SHA256=${ANDROID_SHA256}")
  # Vision es otro servicio (deploy/deploy_vision.sh). Sin su dirección, la app dice que no está disponible
  if [[ -z "${VISION_URL:-}" && "${DRY_RUN}" != "true" ]]; then
    VISION_URL="$(gcloud run services describe boletaria-vision --project="${PROJECT_ID}" --region="${REGION}" --format='value(status.url)' 2>/dev/null || true)"
  fi
  [[ -n "${VISION_URL:-}" ]] && ENV_PAIRS+=("BOLETARIA_VISION_URL=${VISION_URL}")
  ENV_STRING="$(IFS=,; echo "${ENV_PAIRS[*]}")"

  # Secretos estándar en Secret Manager (solo se adjuntan si existen, o todos en dry-run)
  SECRET_MAP=(
    "BOLETARIA_JWT_SECRET:boletaria-jwt-secret"
    "SUPABASE_JWT_SECRET:supabase-jwt-secret"
    "SUPABASE_SERVICE_ROLE_KEY:supabase-service-role-key"
    "AEMET_API_KEY:aemet-api-key"
    "GEMINI_API_KEY:gemini-api-key"
    "BOLETARIA_VISION_KEY:boletaria-vision-key"
    "BOLETARIA_INVITE_CODES:boletaria-invite-codes"  # sin él nadie puede crear una cuenta en la beta
  )
  SECRET_PAIRS=()
  for entry in "${SECRET_MAP[@]}"; do
    env_key="${entry%%:*}"
    secret_name="${entry#*:}"
    if [[ "${DRY_RUN}" == "true" ]] || gcloud secrets describe "${secret_name}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
      SECRET_PAIRS+=("${env_key}=${secret_name}:latest")
    elif [[ "${env_key}" == "BOLETARIA_JWT_SECRET" ]]; then
      echo "Error: falta el secreto '${secret_name}', que firma las sesiones. Créalo con:" >&2
      echo "  openssl rand -hex 32 | gcloud secrets create ${secret_name} --project=${PROJECT_ID} --data-file=-" >&2
      exit 1
    else
      echo "    [aviso] Secreto '${secret_name}' no encontrado en Secret Manager; se omite ${env_key}."
    fi
  done

  DEPLOY_CMD=(
    gcloud run deploy "${SERVICE_NAME}"
    --project="${PROJECT_ID}"
    --region="${REGION}"
    --image="${IMAGE_URI}"
    --platform=managed
    --allow-unauthenticated
    --port=8080
    --cpu="${CLOUDRUN_CPU:-1}"
    --memory="${CLOUDRUN_MEMORY:-2Gi}"
    --concurrency=40
    --timeout=120
    --min-instances="${MIN_INSTANCES}"
    --max-instances="${MAX_INSTANCES}"
    --cpu-boost
    --cpu-throttling
    --execution-environment=gen2
    --set-env-vars="${ENV_STRING}"
  )

  if [[ -n "${SERVICE_ACCOUNT}" ]]; then
    DEPLOY_CMD+=(--service-account="${SERVICE_ACCOUNT}")
  fi

  if [[ ${#SECRET_PAIRS[@]} -gt 0 ]]; then
    SECRET_STRING="$(IFS=,; echo "${SECRET_PAIRS[*]}")"
    DEPLOY_CMD+=(--set-secrets="${SECRET_STRING}")
  fi

  run_cmd "${DEPLOY_CMD[@]}"
fi

if [[ "${DRY_RUN}" != "true" ]]; then
  SERVICE_URL="$(gcloud run services describe "${SERVICE_NAME}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --format='value(status.url)')"
  echo ""
  echo "==> Despliegue completado: ${SERVICE_URL}"
  echo "==> Verificación rápida:   curl -fsS ${SERVICE_URL}/api/health"
fi
