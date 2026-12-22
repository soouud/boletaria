#!/usr/bin/env bash
# Despliega Boletáculo Vision como servicio aparte en Cloud Run. Se apaga solo cuando nadie manda fotos.
#
#   ./deploy/deploy_vision.sh --project boletaria-prod --checkpoint data/models/boletaculo_vision_v2.0.pt
#
# Antes, una sola vez, crea la clave que comparten los dos servicios:
#   openssl rand -hex 32 | tr -d '\n' | gcloud secrets create boletaria-vision-key --data-file=-
set -euo pipefail

PROJECT_ID="" CHECKPOINT="" REGION="europe-southwest1" SERVICE="boletaria-vision"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --project) PROJECT_ID="$2"; shift 2 ;;
    --checkpoint) CHECKPOINT="$2"; shift 2 ;;
    --region) REGION="$2"; shift 2 ;;
    *) echo "Opción desconocida: $1" >&2; exit 1 ;;
  esac
done
[[ -n "${PROJECT_ID}" && -f "${CHECKPOINT}" ]] || { echo "Faltan --project o un --checkpoint que exista." >&2; exit 1; }
case "$(basename "${CHECKPOINT}")" in
  *v2.0*) ;;
  *) echo "El nombre del fichero debe contener «v2.0»: es lo único que distingue las versiones." >&2; exit 1 ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/boletaria/${SERVICE}:$(date +%Y%m%d-%H%M%S)"

# Carpeta limpia: solo el código, el Dockerfile y el modelo
BUILD="$(mktemp -d)"
trap 'rm -rf "${BUILD}"' EXIT
mkdir -p "${BUILD}/checkpoint" "${BUILD}/src/boletus_madrid"
cp "${ROOT}/Dockerfile.vision" "${BUILD}/Dockerfile"
cp "${ROOT}/src/boletus_madrid/__init__.py" "${BUILD}/src/boletus_madrid/"
cp -R "${ROOT}/src/boletus_madrid/vision" "${BUILD}/src/boletus_madrid/"
cp "${CHECKPOINT}" "${BUILD}/checkpoint/boletaculo_vision_v2.0.pt"

gcloud builds submit "${BUILD}" --project="${PROJECT_ID}" --tag="${IMAGE}" --timeout=1800
gcloud run deploy "${SERVICE}" \
  --project="${PROJECT_ID}" --region="${REGION}" --image="${IMAGE}" \
  --cpu=2 --memory=4Gi --concurrency=4 --min-instances=0 --max-instances=2 --timeout=120 \
  --cpu-boost --cpu-throttling --allow-unauthenticated \
  --set-secrets="BOLETARIA_VISION_KEY=boletaria-vision-key:latest"

URL="$(gcloud run services describe "${SERVICE}" --project="${PROJECT_ID}" --region="${REGION}" --format='value(status.url)')"
echo "Vision desplegado. Conéctalo con la app:"
echo "gcloud run services update boletaria-api --project=${PROJECT_ID} --region=${REGION} \\"
echo "  --update-env-vars=BOLETARIA_VISION_URL=${URL} --update-secrets=BOLETARIA_VISION_KEY=boletaria-vision-key:latest"
