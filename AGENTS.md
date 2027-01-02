# AGENTS.md — Instrucciones Persistentes del Repositorio Boletaria

Este archivo orienta a cualquier agente o sesión futura que trabaje en `boletus-madrid` (Boletaria).

## 1. Memoria Persistente Obligatoria (`docs/knowledge/`)
Antes de investigar o tomar decisiones de producto, diseño, IA, móvil, cotos o negocio, **lee el índice maestro**:
- `docs/knowledge/README.md` — Mapa de los 6 dominios, decisiones transversales y backlog priorizado.
  - Diseño & Figma: `docs/knowledge/design/` (`DESIGN_SYSTEM.md`, `figma_tokens.json`, `FIGMA_HANDOFF.md`, `IMAGE_GENERATION_GUIDE.md`)
  - Licencias & Cotos: `docs/knowledge/cotos/` + `data/cotos_registry/` (`schema.json`, `es_madrid.json`, `es_expansion_roadmap.json`)
  - Recolector+ & Vision: `docs/knowledge/recolector-plus/` (`ARCHITECTURE.md`, `SYSTEM_PROMPTS.md`, `QUOTAS_AND_VISION_TIERING.md`)
  - Versión Móvil: `docs/knowledge/mobile/` (`INFRASTRUCTURE_STUDY.md`, `BETA_ON_PHONE_PLAYBOOK.md`, `OFFLINE_AND_CV_SPEC.md`)
  - IA, IP, Sentinel-2 & CV: `docs/knowledge/ai-ip/` (`IP_AUDIT_AND_PROTECTION.md`, `SENTINEL2_INTEGRATION_PLAN.md`, `CV_MODEL_EVALUATION.md`)
  - Economía & Estacionalidad: `docs/knowledge/economics/` (`MARKET_AND_VIABILITY.md`, `SEASONALITY_AND_UNIT_ECONOMICS.md`, `unit_economics_model.py`, `scenarios_summary.json`)

**Regla de actualización:** Al cerrar cualquier avance significativo en uno de estos dominios, actualiza el documento correspondiente en `docs/knowledge/` y el registro en `docs/knowledge/README.md`.

## 2. Propiedad Intelectual (IP) en Páginas Públicas y Papers
- **Nunca expongas** en páginas públicas (`web/landing.html`, `web/ayuda*.html`, `web/qa.html`) ni en el dosier público (`scripts/generate_dossier.py`) nombres concretos de fuentes/proveedores primarios, ecuaciones exactas, pesos, umbrales calibrados ni detalles replicables de arquitectura ML/CV.
- El detalle matemático y técnico completo solo vive en el código y en la documentación interna (`docs/knowledge/ai-ip/`), bajo NDA.
- **Si cambias un `.js`, un `.css` o una imagen de la web, ejecuta `python3 scripts/bump_static.py`.** El navegador guarda un año lo que lleva `?v=`.
- Consulta `docs/knowledge/ai-ip/IP_AUDIT_AND_PROTECTION.md` y ejecuta `tests/test_api.py` (que contiene aserciones negativas anti-fuga de IP).

## 3. Seguridad Micológica y Privacidad
- Toda respuesta de Recolector+ o Boletáculo® Vision debe incluir el aviso explícito de que la herramienta es orientativa y **no sustituye la verificación presencial de un micólogo experto antes del consumo**.
- Las coordenadas privadas de setales pertenecen exclusivamente a la cuenta del usuario (zero-leak).

## 4. Flujo de Git, Entornos y Verificación
- **Ramas:** trabaja e integra en `dev`; mantén `main` estable hasta release explícito.
- **Binarios pesados:** no commitear pesos `.pt/.pth/.ckpt/.safetensors/.onnx` (ignorados en `.gitignore`).
- **Tests:** `PYTHONPATH=src python3 -m pytest -q` (configurado en `pyproject.toml` con `testpaths = ["tests"]`).
- **Sintaxis JS:** `node --check web/app.js` tras editar el frontend de Studio.
- **Modelo económico:** `python3 docs/knowledge/economics/unit_economics_model.py` regenera `scenarios_summary.json`.
