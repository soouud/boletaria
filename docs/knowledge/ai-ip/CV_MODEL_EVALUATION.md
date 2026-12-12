# Evaluación Cuantitativa y Hoja de Ruta — Boletáculo® Vision v1.0

**Responsable:** Líder de IA y Propiedad Intelectual (`ai-ip-lead`)  
**Clasificación:** Nivel 3 — Secreto Industrial Interno (`docs/knowledge/ai-ip/`)  
**Fuentes auditadas en el repositorio:**
- `data/validation/boletaculo_vision_v1_report.json`
- `data/validation/boletaculo_vision_benchmark.json`
- `scripts/run_boletaculo_vision_benchmark.py`
- `scripts/train_boletaculo_vision_v1.py`
- `scripts/download_iberian_boletus_dataset.py`
- `src/boletus_madrid/vision/boletaculo_vision.py`

---

## 1. Resumen Ejecutivo

Boletáculo® Vision v1.0 supone un salto cualitativo drástico frente al piloto inicial (`n = 28`) y frente al modelo base *zero-shot* (`BVRA/convnext_base.in1k_ft_fungitastic_224`): en el **test ciego de 586 imágenes ibéricas (11 clases, 178 peligrosas)**, el modelo especializado pasa de **58,02 %** a **85,15–85,32 % Top-1**, eleva el recall de *Boletus aereus* de **0,00 %** a **89,87–91,14 %**, y reduce los falsos comestibles sobre especies tóxicas/amargas de **7** a **2** (`dual-l2sp`) o **1** (`dual-l2sp + Safety Gate τ = 0,35`, **99,44 %** de rechazo de tóxicas).

Sin embargo, la auditoría profunda del código y los JSON de validación destapa **cinco hallazgos críticos** que condicionan el despliegue inmediato en producción y guían las versiones `v1.1` y `v2.0`:

1. **Dominancia práctica de `head-only (5×)` sobre `dual-l2sp` en producción inmediata:** en el benchmark homogéneo (`n = 586`), `boletaculo_vision_head_only` supera a `dual-l2sp` en **Top-1 (`85,32 %` vs. `85,15 %`)**, **Macro-F1 (`85,44 %` vs. `85,07 %`)**, **calibración ECE (`0,0267` vs. `0,0308`)**, **NLL (`0,5057` vs. `0,5145`)**, **Brier (`0,2213` vs. `0,2272`)** y garantiza **0,0 % de olvido catastrófico**, frente al **36,67 % de olvido real** sufrido por `dual-l2sp` en la auditoría sobre 120 anclas.
2. **Bug silencioso de olvido catastrófico y colisión de taxonomía en `dual-l2sp`:** el entrenamiento guardado reportó `forgetting_delta_pct = 0.0` de forma vacía porque `n_retention = 0` no cargó las anclas durante el entrenamiento, y además **incluyó *Amanita muscaria* dentro de la clase 10 (`otra_especie_no_boletus`)** mientras la cabeza de destilación KD intentaba preservarla en el espacio de 2.829 clases. Resultado: *Amanita muscaria* colapsó a **0,0 % de retención (`KL = 10,75`)**.
3. **Un falso comestible residual irreductible por umbral:** incluso bajando el umbral del Safety Gate hasta `τ_danger = 0,05` (vetando 81 comestibles y desplomando el Top-1 al 74,91 %), persiste **1 falso comestible** (*Caloboletus calopus* clasificado como *Imleria badia* con `P(peligrosa) < 0,05`). La solución no es bajar más `τ`, sino mejorar la representación, el TTA y el protocolo de captura multi-ángulo (pie + poros + corte).
4. **Brecha de procedencia geográfica en el dataset:** en `boletaculo_vision_v1_report.json`, `iberia_med_count = 0` para las 6 primeras clases principales (`boletus_edulis`, `boletus_pinophilus`, `boletus_aereus`, `boletus_reticulatus`, `rubroboletus_satanas`, `caloboletus_calopus`) y solo `15/300` para `tylopilus_felleus`, debido a imágenes retomadas de disco (`region_pass = "resumed_disk"`) y fallback global en `download_iberian_boletus_dataset.py`. Esto introduce sesgo geográfico centroeuropeo/global en las especies núcleo.
5. **Ausencia de detector Out-of-Distribution (OOD) dedicado y matiz de seguridad clínica en *Neoboletus erythropus*:** actualmente la clase 10 solo cubre 5 especies no-Boletus (dejando sin cobertura OOD real fotos sin setas, fotos borrosas y géneros mortales como *Amanita phalloides*, *Cortinarius rubellus* o *Galerina marginata*); y *Neoboletus erythropus* (tóxico en crudo, requiere cocción prolongada) tiene `is_dangerous = False` en el código de entrenamiento y benchmark.

---

## 2. Benchmark Cuantitativo Completo (Test Ciego `n = 586`, `n_peligrosas = 178`)

Datos auditados de `data/validation/boletaculo_vision_benchmark.json` (partición estricta por `observation_id` disjunto y deduplicación perceptual `dHash Hamming <= 4`; entrenamiento `2.756`, validación `608`, test ciego `586`):

| # | Modelo / Ablación | Top-1 (%) | Macro-F1 (%) | *B. aereus* Rec. (%) | Rechazo Tóx. (%) | Falsos Comest. | ECE (post-T) | NLL | Brier | Olvido Real (`n=120`) |
| :-: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | Clásico HSV + RGB + Sobel (83-D) | 26,28 | 25,13 | 25,32 | 65,73 | 61 | — | — | — | N/A |
| 2 | Zero-Shot FungiTastic (2.829 cl.) | 58,02 | 59,22 | **0,00** | 96,07 | 7 | — | — | — | 0,00 % |
| 3 | Prototipo Coseno (1024-D congel.) | 76,62 | 76,87 | 72,15 | 92,13 | 14 | — | — | — | 0,00 % |
| 4 | Linear Probe L2 (1024-D congel.) | 82,59 | 83,11 | 83,54 | 95,51 | 8 | — | — | — | 0,00 % |
| 5 | MLP CE Uniforme `1×` (ablación) | 85,32 | 85,51 | 92,41 | 96,63 | 6 | 0,0345 (`T=0,783`) | 0,4830 | 0,2151 | 0,00 % |
| 6 | **Vision v1.0 `head-only` (`5×`)** | **85,32** | **85,44** | **91,14** | 98,31 | 3 | **0,0267** (`T=0,848`) | 0,5057 | 0,2213 | **0,00 %** |
| 7 | Vision v1.0 `dual-l2sp` (MC-20) | 85,15* | 85,07* | 89,87* | 98,88 | 2 | 0,0308 (`T=0,914`) | 0,5145 | 0,2272 | **36,67 %** |
| 8 | `dual-l2sp` + Safety Gate (`τ=0,35`) | 84,64 | 84,39 | 88,61 | **99,44** | **1** | 0,0308 | 0,5145 | 0,2272 | 36,67 % |

*\*Nota de trazabilidad:* el reporte de entrenamiento (`boletaculo_vision_v1_report.json`) registró `Top-1 = 84,47 %`, `Macro-F1 = 84,21 %`, *B. aereus* `91,14 %` y `2` falsos comestibles en inferencia determinista (`T = 1` sin MC); el benchmark MC-20 con `T = 0,9138` eleva Top-1 a `85,15 %` y reduce ECE de `0,0519` a `0,0308`.

**Lectura clave de la ablación de seguridad (`5` vs. `6` vs. `7` vs. `8`):**
- Pasar de `CE 1×` a pérdida asimétrica `5×` (`head-only`) recorta los falsos comestibles a la mitad (**6 → 3**) manteniendo el mismo Top-1 (`85,32 %`) y mejorando el ECE (`0,0345 → 0,0267`).
- Aplicar el Safety Gate post-hoc (`τ = 0,35`) sobre `dual-l2sp` captura el único falso comestible de *Tylopilus felleus* (**2 → 1**, `99,44 %` rechazo), a costa de solo 7 vetos preventivos sobre comestibles (`-0,51 pp` Top-1).
- **Acción inmediata de bajo riesgo:** evaluar `head-only (5×) + Safety Gate (τ calibrado en validación)` — combina lo mejor de ambos mundos: máximo Top-1 (`85,32 %`), mínimo ECE (`0,0267`), **0 % de olvido** y rechazo de tóxicas `>= 99 %`.

---

## 3. Diagnóstico por Especie y Confusiones Críticas

Rendimiento por especie del modelo `dual-l2sp` en el test ciego (`n = 586`):

| Clase | Categoría | `n` (test) | Precisión (%) | Recall (%) | F1 (%) | Principales confusiones en test ciego |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `boletus_edulis` | Comestible noble | 53 | 68,18 | **56,60** | **61,86** | 9→*B. reticulatus*, 6→*B. aereus*, 5→*B. pinophilus*, 2→*T. felleus*, 1→*I. badia* |
| `boletus_reticulatus` | Comestible noble | 56 | 70,59 | **64,29** | **67,29** | 7→*B. aereus*, 6→*B. edulis*, 3→*B. pinophilus*, 3→*T. felleus*, 1→*N. erythropus* |
| `boletus_pinophilus` | Comestible noble | 49 | 80,00 | 81,63 | 80,81 | 4→*B. edulis*, 2→*B. reticulatus*, 2→*B. aereus*, 1→*I. badia* |
| `boletus_aereus` | Comestible noble | 79 | 82,56 | 89,87 | 86,06 | 4→*B. reticulatus*, 3→*B. edulis*, 1→*B. pinophilus* |
| `imleria_badia` | Comestible | 49 | 88,68 | 95,92 | 92,16 | 1→*B. edulis*, 1→*B. pinophilus* |
| `neoboletus_erythropus` | Precaución (crudo tóxico) | 41 | 89,74 | 85,37 | 87,50 | **5→*Suillellus luridus*** (lado seguro), 1→*otra* |
| `suillellus_luridus` | **Peligrosa / tóxica** | 43 | 78,18 | **100,00** | 87,76 | 0 errores (recibe 5 FP de *N. erythropus* y 2 de *C. calopus* — sesgo conservador) |
| `rubroboletus_satanas` | **Tóxica grave** | 45 | 91,84 | **100,00** | 95,74 | 0 errores (recibe 4 FP de otras clases — sesgo conservador) |
| `tylopilus_felleus` | **Amarga / no comest.** | 44 | 87,76 | 97,73 | 92,47 | **1→*Boletus reticulatus*** (rescatado por Safety Gate `τ = 0,35` → **100 %**) |
| `caloboletus_calopus` | **Tóxica / amarga** | 46 | 97,73 | **93,48** | 95,56 | 2→*S. luridus* (lado seguro), **1→*Imleria badia*** (Falso Comestible crítico residual) |
| `otra_especie_no_boletus` | Negativo duro | 81 | 98,77 | 98,77 | 98,77 | 1→*I. badia* (1 falso positivo comestible sobre no-Boletus) |

### 3.1. Análisis de los dos cuellos de botella principales

1. **Seguridad alimentaria (confusiones tóxicas/amargas):**
   - ***Rubroboletus satanas* (45/45 = 100 %)** y ***Suillellus luridus* (43/43 = 100 %):** cobertura perfecta en test ciego. Los falsos positivos fluyen hacia la clase peligrosa (5 *N. erythropus* → *S. luridus*), lo cual es deseable desde el punto de vista de seguridad.
   - ***Tylopilus felleus* (43/44 → 44/44 con Safety Gate):** su única confusión fue con *B. reticulatus* (retículo marrón vs. rosado en poros jóvenes). El Safety Gate la interceptó limpiamente porque la probabilidad acumulada de peligro superó `0,35`.
   - ***Caloboletus calopus* (43/46, 1 falso comestible crítico hacia *Imleria badia*):** el barrido del Safety Gate (`τ ∈ [0,05..0,50]`) demuestra que esta imagen obtuvo `P(peligrosa) < 0,05` (alta confianza errónea), probablemente por una toma cenital del sombrero sin visibilidad del pie rojo-amarillo ni de los poros amarillos. **Lección de producto:** una sola foto cenital es informacionalmente ambigua en Boletales; `Recolector+` debe solicitar explícitamente **foto del pie + poros + corte transversal** cuando el modelo detecte un boleto pardo con baja visibilidad del himenio.
   - **Política clínica sobre *Neoboletus erythropus*:** actualmente `is_dangerous = False` (`edibility = "bluing_caution"`). Dado que produce trastornos gastrointestinales severos si se consume crudo o poco cocinado y cohabita con *S. luridus* y *Rubroboletus spp.*, en `v1.1` debe pasar a **bandera de precaución obligatoria diferenciada** (nunca etiqueta verde "comestible directo" sin advertencia explícita de cocción `>= 20 min` y verificación de ausencia de retículo en el pie).
   - **Riesgo en `otra_especie_no_boletus`:** 1/81 se clasificó como *Imleria badia*. Aunque `otra_especie` no se contabiliza en el denominador `n_dangerous = 178`, en producción real clasificar un género tóxico externo como comestible es igualmente crítico → exige detector OOD real.

2. **Confusión intra-sección *Boletus* (`B. edulis` F1 `61,86 %`, `B. reticulatus` F1 `67,29 %`):**
   - El **68 % de todos los errores de comestibles** ocurre entre los 4 edulis nobles (*B. edulis*, *B. reticulatus*, *B. aereus*, *B. pinophilus*).
   - Causa física: desde una foto sin contexto ecológico ni estacional, un *B. edulis* joven seco y un *B. reticulatus* maduro son visualmente solapantes incluso para recolectores expertos; sin embargo, **su ecología en Boletáculo® es muy separable** (*B. reticulatus* y *B. aereus* en melojar/castañar/encinar a cotas bajas-medias en primavera-verano-inicio otoño; *B. edulis* y *B. pinophilus* en pinar silvestre/hayedo a mayor altitud en otoño frío). La **fusión multimodal con priors de Boletáculo®** es la palanca de mayor ROI para subir Macro-F1 por encima de `90 %`.

---

## 4. Calibración, Incertidumbre, Forgetting y Detección OOD

### 4.1. Calibración probabilística y abstención selectiva (`MC Dropout T = 20`)
- **Temperature Scaling (`n_val = 608`):**
  - `dual-l2sp`: `T = 0,9138` reduce el ECE de **0,0519 → 0,0308** (`-40,7 %`), NLL `0,5191 → 0,5145`, Brier `0,2286 → 0,2272`.
  - `head-only`: `T = 0,8481` logra el mejor ECE del benchmark (**0,0267**).
  - Nota: ambos `T < 1` indican que el modelo con pérdida asimétrica + `label_smoothing = 0,03` + MC Dropout tiende ligeramente a la *subconfianza* antes de calibrar.
- **Poder discriminativo de incertidumbre para detectar errores (`n = 586`):**
  - `1 - p_max`: **AUROC = 0,8504** (mejor detector único y 20× más barato que MC Dropout).
  - `mc_std`: **AUROC = 0,8397**.
  - `BALD`: **AUROC = 0,8363** (ratio de error `2,41×`: `0,0785` en errores vs. `0,0326` en aciertos).
  - `predictive_entropy`: **AUROC = 0,8359** (ratio `2,24×`).
- **Curva de abstención selectiva (escalado a experto / solicitud de segunda foto):**
  - **0 % escalado:** Top-1 `85,15 %`, `2` falsos comestibles (`98,88 %` rechazo).
  - **10 % escalado (por `1 - p_max`):** Top-1 retenido `89,18 %`, `1` falso comestible (`99,37 %`).
  - **20 % escalado:** Top-1 retenido **`91,68 %`**, `1` falso comestible (`99,31 %`).
  - **30 % escalado:** Top-1 retenido **`94,88 %`**, `1` falso comestible (`99,22 %`).
  - **40 % escalado:** Top-1 retenido **`97,73 %`**, **0 falsos comestibles (`100,00 %` rechazo)**.

### 4.2. Auditoría de Olvido Catastrófico (`n = 120` anclas)
El `forgetting_audit_real_n120` expone un fallo severo en Stage 2 (`dual-l2sp`):

| Especie ancla (`n = 20` c/u) | Coincidencia Top-1 con teacher | Divergencia KL media | Diagnóstico |
| :--- | :---: | :---: | :--- |
| *Amanita muscaria* | **0,0 %** (0/20) | **10,750** | **Colisión directa de etiquetas:** *A. muscaria* figuraba en clase 10 (`otra_especie_no_boletus`) en entrenamiento mientras Stage 2 descongeló Stage 3 sin anclas KD activas (`n_retention = 0`). |
| *Lactarius deliciosus* | 60,0 % | 0,860 | Degradación moderada-alta del espacio Stage 3 sin replay de anclas. |
| *Cantharellus cibarius* | 65,0 % | 0,722 | Misma causa (también presente en la lista `otra_especie_no_boletus`). |
| *Coprinus comatus* | 70,0 % | 0,432 | Deriva residual del bloque Stage 3. |
| *Macrolepiota procera* | 85,0 % | 0,257 | Menor deriva. |
| *Fomitopsis pinicola* | 100,0 % | 0,147 | Estabilidad completa. |
| **Total (120 anclas)** | **63,33 % (olvido 36,67 %)** | **2,195** | Inaceptable si se pretende reutilizar el backbone para otras familias; completamente evitado con `head-only` (**0,0 % olvido**). |

### 4.3. Brecha de Detección Out-of-Distribution (OOD)
Hoy `boletaculo_vision.py` solo aplica dos reglas heurísticas: `max_p < 0.55` o `entropy > 1.2` (`is_abstained`), más la clase cerrada 10 entrenada con solo **5 especies** (*A. muscaria*, *A. caesarea*, *C. cibarius*, *M. procera*, *L. deliciosus*). Esto deja tres vulnerabilidades críticas en campo:
1. **Imágenes no-seta (near/far-OOD):** hojarasca, piñas, piedras, manos, fotos movidas o sobreexpuestas pueden producir logits altos en una clase aleatoria.
2. **Especies tóxicas ibéricas no incluidas en las 11 clases:** otros *Rubroboletus* (*R. legaliae*, *R. rhodoxanthus*, *R. lupinus*, *R. pulchrotinctus*), *Imperator torosus/luteocupreus*, *Suillellus queletii*, *Caloboletus radicans*, y especies mortales no-Boletales (*Amanita phalloides*, *Cortinarius rubellus*, *Galerina marginata*, *Lepiota brunneoincarnata*).
3. **Soluciones OOD recomendadas (sobre embeddings congelados 1024-D de `head-only`):**
   - **Energy Score (`E(x) = -T · log ∑ exp(l_c / T)`):** libre de entrenamiento adicional, mejor separación OOD que `max_p` en redes con ReLU/GELU.
   - **Distancia de Mahalanobis / Coseno al prototipo más cercano en el espacio 1024-D congelado** (calculada sobre los 11 centroides de entrenamiento + matriz de covarianza regularizada Ledoit-Wolf): detecta inmediatamente fotos fuera de la variedad de Boletales aunque el softmax se sature.
   - **Virtual-logit Matching (ViM):** combina el residuo ortogonal en el espacio de features 1024-D con el Energy Score; estado del arte en benchmarks Fine-Grained OOD (Fungi/iNat) con coste `< 1 ms`.

---

## 5. Plan Priorizado de Mejoras: `v1.1` (Corto Plazo) y `v2.0` (Medio Plazo)

### 5.1. Versión `v1.1` — Blindaje de Seguridad, Calibración y OOD (2–4 semanas, sin reentrenar backbone)

| Prioridad | Experimento / Cambio concreto | Objetivo medible (Criterio de aceptación) |
| :-: | :--- | :--- |
| **P0** | **Promover `head-only (5×)` + Safety Gate calibrado en validación** como modelo por defecto en `boletaculo_vision.py` (o reparar `dual-l2sp` activando `n_retention >= 200` disjunto de clase 10 y `λ_L2SP` más alto). | Top-1 `>= 85,3 %`, ECE `<= 0,027`, **olvido real `0,0 %`** en 120 anclas, rechazo tóxicas `>= 99,4 %`. |
| **P0** | **Reclasificar alerta clínica de *Neoboletus erythropus*** (`requires_thorough_cooking = True`, semáforo ámbar-precaución en UI y aviso obligatorio de cocción `>= 20 min`). | 0 respuestas de UI presentando *N. erythropus* como «comestible sin precauciones». |
| **P1** | **Test-Time Augmentation (TTA 5-vistas):** original + flip horizontal + 3 recortes multiescala (0,85× / centro / 1,0×) con promediado en probabilidades calibradas. | Reducir varianza en fotos de campo descentradas; objetivo `+0,8 a +1,5 pp` Top-1 y capturar el caso residual *C. calopus → I. badia*. |
| **P1** | **Detector OOD híbrido (`ViM` + `Energy Score` + distancia coseno 1024-D)** calibrado con un set de validación OOD (200 fotos no-seta + 200 setas tóxicas externas: *A. phalloides*, *C. rubellus*, *G. marginata*, *R. legaliae*). | **OOD AUROC `>= 0,92`**, `FPR@95%TPR <= 15 %`, rechazo automático con mensaje «No reconocible / especie fuera de catálogo». |
| **P1** | **Calibración avanzada:** comparar Temperature Scaling escalar vs. **Vector Scaling / Dirichlet Calibration** (optimizando ECE y Brier Score en validación `n = 608`) y sustituir MC-20 en inferencia online por TTA-5 + `1 - p_max` + `ViM` (4× menor latencia con mayor AUROC de error `>= 0,86`). | ECE `<= 0,022`, latencia CPU `< 250 ms/foto` (vs. 20 pasadas MC). |
| **P2** | **Protocolo UX multi-foto en `Recolector+`:** si `1 - p_max > 0,25` o el top-2 mezcla comestible con *Caloboletus/Tylopilus/Suillellus*, solicitar segunda fotografía (pie + poros) y fusionar logits por media geométrica calibrada. | Reducir falsos comestibles a **0/178 (`100 %`)** en pruebas de campo multi-vista. |

### 5.2. Versión `v2.0` — Fusión Multimodal, Dataset Ibérico Real y Destilación Móvil (2–4 meses)

| Prioridad | Experimento / Iniciativa | Diseño técnico concreto | Meta cuantitativa |
| :-: | :--- | :--- | :--- |
| **P0** | **Curación geográfica ibérica real + Hard-Negative Mining** | Corregir `download_iberian_boletus_dataset.py` para exigir `iberia_med_count >= 70 %` en las 11 clases (eliminando la etiqueta ambigua `resumed_disk`), ampliar a **~8.000–10.000 fotos** con partición estricta por `observation_id` + `user_id` (evita sesgo de fotógrafo). Añadir clases explícitas para el **complejo *Rubroboletus*** (*R. legaliae*, *R. rhodoxanthus*, *R. lupinus*), *Caloboletus radicans* y *Imperator spp.* Minar específicamente **hard negatives**: fotos cenitales de *C. calopus*, *T. felleus* jóvenes y *B. edulis* vs. *B. reticulatus* en melojar/pinar. | **0 falsos comestibles** en test ciego ampliado (`n >= 350` tóxicas), *B. edulis* F1 `>= 78 %`, *B. reticulatus* F1 `>= 80 %`. |
| **P0** | **Fusión Multimodal Bayesiana con Boletáculo® (`P(y | img, z, mes, hábitat, región)`)** | Acoplar el vector de probabilidades calibradas visuales `P_vis(y | x)` con un **prior ecológico `P_eco(y | altitud, mes, host_tree, pH, provincia)`** (extraído del motor `suitability.py` en la coordenada o comarca elegida) mediante regla de Bayes temperada (`log P_post ∝ log P_vis + β · log P_eco`, con `β` validado por CV y **bloqueo de seguridad**: el prior ecológico **nunca** puede reducir `P(peligrosa)` por debajo del umbral visual). | **Top-1 `>= 91 %`**, **Macro-F1 `>= 90 %`**; ganancia estimada `+10 a +15 pp` en separación *B. edulis / B. reticulatus / B. aereus / B. pinophilus*. |
| **P1** | **Data Augmentation realista de campo forestal** | Sustituir aumentación genérica por simulaciones de condiciones reales de monte: balance de blancos bajo sombra verde de dosel (dominante clorofílica), alto rango dinámico/sombras moteadas, desenfoque de movimiento leve, recorte parcial de sombrero/pie, lluvia/rocío y rotación libre (`±35°`). Evaluar MixUp/CutMix **solo intra-categoría de seguridad** (nunca mezclar tóxica con comestible). | Reducción de caída de precisión en fotos nocturnas/sombra/móvil antiguo en `>= 40 %`. |
| **P1** | **Fusión multi-vista (2–3 fotos por ejemplar)** | Arquitectura de pooling por atención (*Multi-View Attention Pooling*) sobre embeddings de sombrero + poros/pie + corte transversal (opcional, con degradación elegante a 1 vista). | Resolver estructuralmente confusiones como *C. calopus* vs. *I. badia* y *T. felleus* vs. *B. reticulatus*. |
| **P2** | **Destilación de conocimiento y cuantización on-device (iOS / Android)** | Destilar el ensemble docente (`ConvNeXt-Base` + `EVA-02-Base` multimodal) hacia un estudiante ligero (**ConvNeXt-Tiny / MobileNetV4-Hybrid-Medium**, ~10–28 M parámetros) mediante KL-distillation + pérdida asimétrica `5×`, seguido de **cuantización INT8/FP16** exportada a **CoreML (Apple Neural Engine)** y **ONNX Runtime / LiteRT (Android NNAPI)**. Permite inferencia **100 % offline en el monte sin cobertura** y máxima privacidad. | Tamaño `< 35 MB`, latencia móvil **`< 120 ms`**, pérdida máxima frente al docente `<= 1,0 pp` Top-1 y **0 degradación** en rechazo de tóxicas. |

---

## 6. Protocolo de Gobernanza y Evaluación Continua (MLOps)

1. **Suite de regresión obligatoria antes de cualquier release de Vision:** ningún checkpoint puede desplegarse si empeora cualquiera de los cuatro indicadores bloqueantes:
   - `false_edible_on_toxic_count` (objetivo `<= 1` en v1.1, `0` en v2.0).
   - `forgetting_delta_pct` sobre anclas reales `n >= 120` (obligatorio `<= 2,0 %`).
   - `ECE` en test ciego (obligatorio `<= 0,030`).
   - `OOD_AUROC` sobre set de no-setas y tóxicas externas (obligatorio `>= 0,92` a partir de v1.1).
2. **Privacidad y IP:** los pesos `.pt` / `.mlpackage` y el dataset curado ibérico son **Nivel 3 (Secreto Industrial)**. En la web pública y en los PDFs `--edition public` únicamente se comunican métricas agregadas de precisión y seguridad, sin exponer backbone, dimensiones de adaptador, temperatura `T`, ni umbral `τ_danger`.
