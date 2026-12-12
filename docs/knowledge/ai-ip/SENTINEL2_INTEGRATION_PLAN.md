# Plan de Incorporación de Sentinel-2 en Boletáculo®

**Responsable:** Líder de IA y Propiedad Intelectual (`ai-ip-lead`)  
**Clasificación:** Nivel 3 — Secreto Industrial Interno (`docs/knowledge/ai-ip/`)  
**Contexto base en el repositorio:** `src/boletus_madrid/model/suitability.py` (malla 50 m `EPSG:25830`, 7 variables estáticas + 4 dinámicas), `scripts/run_ablation_study.py`, `data/validation/ablation_study.json` y `data/validation/boletaculo_v04_studies.json` (`sentinel2_transfer_learning`).

---

## 1. Motivación Biofísica y Empírica

El estudio de ablación actual de Boletáculo® (`data/validation/ablation_study.json`, `n = 91` citas verificadas 2011–2026 en las 4 zonas piloto de Madrid) fija la línea base en:

- `spatial_150m_auc = 0.711`
- `temp_year_auc = 0.793`
- `temp_aut_auc = 0.630`
- `coupled_auc = 0.687`
- `fn_rate_pct = 22.0 %`

Un hallazgo clave de esa ablación es que **eliminar la cobertura de copas (`fcc`, peso 0,16) produce la mayor caída en `coupled_auc` entre todas las variables estáticas (`-0.012`)**, y su poder discriminativo aislado alcanza `AUC = 0.631` (solo detrás de `host` `0.684`, `slope` `0.658` y `aspect` `0.652`). Sin embargo, hoy `host` (MFE25-IFN4) y `fcc` (PNOA-LiDAR) son **fotografías estáticas plurianuales**:

1. **Obsolescencia por perturbaciones forestales:** incendios forestales, cortas a hecho, entresacas severas, vendavales o mortalidad por escolítidos/sequía en pinares y melojares ibéricos destruyen el micelio ectomicorrícico o alteran radicalmente el microclima del mantillo durante años, mientras el mapa forestal estático sigue puntuando `H_est > 0.80`.
2. **Falta de señal directa de estrés hídrico del dosel:** el reanálisis climático (~9 km) y la interpolación pluviométrica no observan si un rodal concreto de 50 m ha entrado en estrés evaporativo agudo tras una ola de calor o si conserva humedad foliar en vaguadas frescas.
3. **Fenología diferencial caducifolias vs. coníferas:** distinguir con precisión a escala de 10–20 m la caída de hoja en *Quercus pyrenaica*, *Castanea sativa* o *Fagus sylvatica* frente a pinares perennifolios (*Pinus sylvestris*, *P. pinaster*) y matorral (*Cistus ladanifer*) mejora la estimación de radiación que llega al suelo en octubre–noviembre y corrige errores de polígono del mapa forestal.

> **Principio arquitectónico crítico (coherente con `boletaculo_v04_studies.json`):** Sentinel-2 **no sustituye** a los pluviómetros de montaña (verdad terreno diaria del choque térmico 8–22 días), ni al MDT/LiDAR (vaguadas TWI y sombras a 5–50 m), ni a la litología 1:50k. Sentinel-2 actúa como **capa de vigilancia fenológica, estado hídrico del dosel y detección de perturbaciones** que mantiene vivo y libre de obsolescencia el hábitat `H_est` y modula la demanda evaporativa en `F_din`.

---

## 2. Bandas Útiles e Índices Biofísicos (Sentinel-2 L2A)

Se ingiere exclusivamente producto **Level-2A (Bottom-of-Atmosphere, BOA, reflectancia corregida atmosféricamente con Sen2Cor)** para garantizar comparabilidad multitemporal entre fechas y sierras.

### 2.1. Selección de bandas espectrales

| Banda | Región espectral | λ central (nm) | Resolución nativa | Función específica en Boletáculo® |
| :--- | :--- | :---: | :---: | :--- |
| **B02** | Azul (Blue) | 490 | 10 m | Control de aerosoles, bruma de montaña y visualización RGB de QA. |
| **B03** | Verde (Green) | 560 | 10 m | Cálculo de `NDWI` (McFeeters), vigor fotosintético y máscaras de agua/humedales. |
| **B04** | Rojo (Red) | 665 | 10 m | Absorción clorofílica; base de `NDVI` y detección de suelo desnudo / cortas. |
| **B08** | Infrarrojo cercano ancho (NIR) | 842 | 10 m | Estructura celular foliar; `NDVI` a 10 m y textura intracelda (desviación estándar dentro del píxel de 50 m). |
| **B8A** | Infrarrojo cercano estrecho (Narrow NIR) | 865 | 20 m | Emparejado a 20 m con `B11`/`B12` sin mezcla de vapor de agua; óptimo para `NDMI`, `MSI` y `NBR`. |
| **B11** | Infrarrojo onda corta 1 (SWIR-1) | 1610 | 20 m | Máxima sensibilidad al **contenido de agua foliar y del mantillo superficial** (`NDMI`, `MSI`). |
| **B12** | Infrarrojo onda corta 2 (SWIR-2) | 2190 | 20 m | Sensible a lignina/celulosa seca, suelo mineral expuesto y **cicatrices de incendio** (`NBR`/`dNBR`). |
| **SCL** | Scene Classification Layer | — | 20 m | Clasificación pixel-a-pixel de nubes, cirros, sombras de nube, nieve/hielo y agua (base del enmascaramiento). |

*(Opcional en Fase 3: `B05`/`B06`/`B07` Red-Edge a 20 m para separación fina de frondosas estresadas y estimación de LAI/clorofila).*

### 2.2. Índices biofísicos y su acoplamiento a Boletáculo®

| Índice | Fórmula (BOA) | Resolución | Qué mide | Uso en Boletáculo® |
| :--- | :--- | :---: | :--- | :--- |
| **NDVI** | `(B08 - B04) / (B08 + B04)` | 10 m | Vigor fotosintético y continuidad del dosel | Detección de claros/cortas (`ΔNDVI`), textura intracelda (heterogeneidad de rodal) y fenología anual. |
| **NDMI** | `(B8A - B11) / (B8A + B11)` | 20 m | **Humedad interna del dosel** (contenido de agua foliar) | **Variable dinámica prioritaria:** anomalía estacional `z-NDMI` (frente a la climatología 2018–2025 del mismo píxel y quincena) como proxy espacial de estrés hídrico a 20–50 m. |
| **NDWI** | `(B03 - B08) / (B03 + B08)` | 10 m | Agua libre superficial / encharcamiento | Enmascaramiento de láminas de agua, embalses y turberas anegadas (`H_est = 0`). |
| **MSI** | `B11 / B8A` | 20 m | Índice de estrés hídrico (inverso a la humedad) | Diagnóstico complementario de desecación estival prolongada antes de las lluvias otoñales (valores altos en agosto–septiembre anticipan retraso del micelio). |
| **NBR / dNBR** | `NBR = (B8A - B12) / (B8A + B12)`; `dNBR = NBR_pre - NBR_post` | 20 m | Severidad de incendio forestal | **Compuerta de perturbación:** `dNBR > 0.27` (severidad moderada-alta) activa una máscara de degradación sobre `H_est` con recuperación gradual controlada a 5–10 años. |
| **Índice de Fenología Caducifolia (DCI)** | `NDVI_verano(jul-ago) - NDVI_invierno(ene-feb)` | 10 m | Amplitud estacional foliar | Separa **caducifolias** (`DCI > 0.30`: roble melojo, castaño, haya) de **coníferas perennes** (`DCI < 0.12`: pino silvestre/negral) y matorral mediterráneo. Permite ajustar la transmisión solar otoñal a medida que cae la hoja y auditar polígonos desactualizados del mapa forestal. |
| **Detección de cortas / talas (`ΔNDVI` + `ΔNDMI`)** | Comparación estival año `t` vs. mediana de referencia `t-3..t-1` | 10–20 m | Pérdida abrupta de cobertura arbórea sin señal térmica de fuego (`dNBR` moderado) | Detecta entresacas fuertes y cortas a hecho en pinares gestionados (`ΔNDVI < -0.18` y `ΔNDMI < -0.15` persistente > 60 días), recalculando la fracción de cabida efectiva (`fcc_eff`) sin esperar al siguiente vuelo LiDAR nacional (ciclos de 5–8 años). |

---

## 3. Análisis de APIs, Proveedores, Costes y Restricciones

### 3.1. Comparativa de proveedores de Sentinel-2 L2A

| Proveedor / API | Modelo de acceso | Costes estimados | Límites / Cuotas | Pros | Contras / Riesgos |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Copernicus Data Space Ecosystem (CDSE) — STAC + OpenEO** | Oficial UE/ESA. Catálogo STAC + S3 directo + procesamiento server-side OpenEO. | **Gratuito** (OpenEO: 10.000 créditos/mes en tier libre; descarga STAC/S3 gratuita para uso comercial y científico). | Concurrencia limitada (4 sesiones simultáneas en descarga HTTP; cuotas de CPU en OpenEO free tier; ampliable en tiers de pago). | Fuente primaria canónica, acceso inmediato a **Sentinel-2C** (revisita efectiva combinada ~3–4 días), sin recargos por egress si se procesa vía OpenEO. | Estabilidad variable en picos de demanda europea; procesamiento OpenEO complejo requiere vigilar consumo de créditos al escalar a toda España. |
| **Microsoft Planetary Computer (STAC + COG)** | STAC abierto sobre Azure Blob Storage con tokens SAS firmados gratuitos. | **Gratuito** (lectura de COGs por rangos HTTP). | Rate-limiting en firma SAS y ancho de banda; sin SLA comercial garantizado para producción crítica. | Excelente ergonomía (`pystac-client` + `odc-stac`/`stackstac`), COGs muy bien optimizados, catálogo completo desde 2015. | Dependencia de política gratuita de Microsoft sin SLA contractual; latencia ligeramente superior desde regiones AWS europeas. |
| **AWS Earth Search (Element 84 — `sentinel-2-l2a` COG)** | STAC público + bucket S3 `sentinel-cogs` (COGs nativos). | **Gratuito** (sin *requester-pays* en `sentinel-cogs` en `us-west-2`; egress negligible si se leen solo ventanas espaciales de comarcas o se corre worker en AWS). | Sin cuotas agresivas en lectura S3 directa; API STAC pública con límites razonables de paginación. | Máxima fiabilidad industrial, lectura parcial de ventanas por HTTP Range Requests (ideales para recortar solo las 4 zonas o áreas forestales). | `us-west-2` añade latencia si el worker está en Europa; pequeñas diferencias históricas en versión de baseline Sen2Cor en escenas antiguas (requiere armonización de offset `+1000` de Processing Baseline 04.00 desde ene-2022). |
| **Sentinel Hub (Sinergise / Planet — Comercial + CDSE)** | Statistical API, Process API, Batch Processing API. | Desde ~25–83 €/mes (Enterprise ~250–400 €/mes según Processing Units). | Cuotas estrictas por PU/min y PU/mes; Batch API muy barata por km². | SLA comercial, composites en la nube sin mantener infraestructura de descarga, `s2cloudless` integrado. | Coste recurrente y *vendor lock-in* si se depende en tiempo real; innecesario para composites batch quincenales propios. |

**Recomendación arquitectónica de proveedor:**
- **Primario (Ingesta Batch):** **CDSE STAC / S3** (fuente oficial europea con Sentinel-2C y baja latencia en UE) con **AWS Earth Search (`sentinel-2-l2a` COG)** como **fallback automático** mediante la misma interfaz `pystac-client` + `odc-stac`.
- **Armonización obligatoria de radiometría:** aplicar el desplazamiento `BOA_ADD_OFFSET = -1000` en escenas de *Processing Baseline >= 04.00* (desde el 25 de enero de 2022) para que la serie 2018–2026 sea radiométricamente continua y libre de saltos artificiales en `NDMI`/`NDVI`.

### 3.2. Resolución espacial (10–20 m vs. malla actual 50 m) y revisita

- **Malla actual de Boletáculo®:** `50 m × 50 m` en `EPSG:25830` (cada celda cubre `2.500 m²`).
- **Aprovechamiento sub-píxel de 10 m y 20 m:** en lugar de degradar ciegamente Sentinel-2 a 50 m por vecino más cercano, cada celda de `50 m` contiene **25 píxeles nativos de 10 m** (y **6,25 píxeles de 20 m**). Al agregar al grid de `50 m` (remuestreo `average` para valores medios + `std` y percentil `p25` de `NDVI_10m` / `NDMI_20m`), capturamos **micro-claros, bordes de pista y heterogeneidad de copas** sin multiplicar por 25× el coste de cómputo ni de memoria del motor `suitability.py`.
- **Resolución 10 m reservada:** mantener las máscaras de perturbación (incendios/cortas) en COG nativo a **10 m** para la auditoría visual y el futuro salto a malla de 10–20 m en `v1.0`.
- **Revisita:** constelación **Sentinel-2A + 2B + 2C** (2C operativo desde 2025/2026 en sustitución gradual de 2A): revisita nominal de **5 días** en latitudes ibéricas (40°–43° N), bajando a **2–3 días** en zonas de solape de órbitas relativas (gran parte del Sistema Central e Ibérico).

### 3.3. Enmascaramiento de nubes, sombras y nieve en montaña

En sistemas montañosos ibéricos (Guadarrama, Pirineos, Cordillera Cantábrica, Sistema Ibérico), la máscara `SCL` estándar de Sen2Cor comete **dos errores sistemáticos críticos**: (i) confunde **sombras topográficas** de laderas norte invernales con sombras de nubes o agua, y (ii) deja pasar **cirros finos y bordes de niebla orográfica** que contaminan el `NDMI`.

**Pipeline de enmascaramiento recomendado (en 4 capas):**
1. **Filtro base `SCL`:** descartar clases `0` (No Data), `1` (Saturado/defectuoso), `3` (Sombra de nube), `8` (Nube prob. media), `9` (Nube prob. alta), `10` (Cirro fino) y `11` (Nieve/hielo). Conservar `4` (Vegetación), `5` (Suelo desnudo), `6` (Agua para `NDWI`) y `7` (Sin clasificar, sujeto a capa 2).
2. **Detector ML de nubes (`OmniCloudMask` o `s2cloudless`):** ejecutar inferencia ligera sobre `B02/B04/B08/B11` con umbral conservador (`P_cloud > 0.35`) y dilatación morfológica de **2 píxeles (40 m)** para eliminar halos de borde nuboso y sombras proyectadas adyacentes.
3. **Desambiguación de sombra topográfica con el MDT propio:** cruzar los píxeles marcados como `SCL == 3` o `SCL == 2` (cast shadows) con la máscara de sombra orográfica exacta calculada a la hora del paso satelital (~11:00 UTC) usando el *ray-marching* solar 3D ya existente en `boletus_madrid` (`MDT05`). Si la sombra es puramente topográfica y `P_cloud < 0.15`, **no se descarta** la observación (rescatando hasta un 20–30 % de observaciones válidas en umbrías otoñales, precisamente donde brotan *B. edulis* y *B. pinophilus*).
4. **Control de nieve en cumbres (`NDSI`):** calcular `NDSI = (B03 - B11) / (B03 + B11)`. Cualquier píxel con `NDSI > 0.40` y `B08 > 0.11` se marca como cobertura nival activa (bloqueando falsas anomalías de humedad y señalando límite térmico real en cota alta).

---

## 4. Arquitectura de Composites Libres de Nubes (COG / Zarr)

### 4.1. Estrategia de composición temporal
- **Ventana móvil (operación dinámica):** composite libre de nubes de **15 días** (ampliable automáticamente a **30 días** si la fracción válida de píxeles en la comarca es `< 85 %` durante temporales otoñales).
- **Agregador robusto:** **Medoide geométrico** sobre el vector `(B04, B08, B8A, B11, B12)` (selecciona una observación real sin mezclar fechas distintas por banda, evitando artefactos espectrales en `NDMI`), o mediana por índice cuando `n_valid >= 3`.
- **Climatología base estacional (2018–2025):** mediana y desviación robusta (`MAD`) por píxel y quincena del año (`24` quincenas) de `NDVI` y `NDMI`, permitiendo calcular en tiempo real la anomalía estandarizada:
  $$z_{\mathrm{NDMI}}(x, y, t) = \frac{\mathrm{NDMI}(x, y, t) - \mathrm{median}_{2018\text{-}2025}(\mathrm{NDMI}_{q(t)})}{\max(\mathrm{MAD}_{2018\text{-}2025}(\mathrm{NDMI}_{q(t)}),\, 0.03)}$$
- **Composite anual de perturbaciones:** ventana estival limpia (15 julio – 31 agosto) cada año para calcular `dNBR`, `ΔNDVI_estival` y `ΔNDMI_estival` con geometría solar homogénea y sin nieve ni nubes.

### 4.2. Almacenamiento dual: Zarr (cómputo) + COG (servicio/visualización)

```
CDSE STAC / AWS Earth Search (S2-L2A, 10–20 m)
        │  [Worker Batch: cada 5 días · pystac + odc-stac + OmniCloudMask + MDT shadow]
        ▼
┌─────────────────────────────────────────────────────────────┐
│  1. Cubo Analítico Zarr (EPSG:25830 · chunks 512×512×12)   │
│     • Resolución 50 m alineada 1:1 con raster_stack actual  │
│     • Variables: ndvi_mean, ndvi_std, ndmi_mean, z_ndmi,    │
│       msi_mean, dnbr_max3y, disturb_mask, valid_days_age    │
│     • Uso: entrenamiento, LOYO ablation, motor suitability  │
└──────────────────────────┬──────────────────────────────────┘
                           │  [Exportación ligera por zona/quincena]
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  2. Capas Cloud-Optimized GeoTIFF (COG, int16 + ZSTD)      │
│     • 10 m: disturb_mask (incendios/cortas) + DCI fenología │
│     • 50 m: z_ndmi quincenal para Boletáculo® en producción │
│     • Uso: inferencia rápida (read-only mmap) y Boletaria   │
└─────────────────────────────────────────────────────────────┘
```

### 4.3. Estimación de almacenamiento y cómputo (int16 escalado `×10000`, compresión `ZSTD`)
- **4 zonas piloto de Madrid (~1.200 km²):**
  - Malla 50 m (`~480.000` píxeles): 8 bandas × 24 quincenas/año ≈ **180 MB/año** (~1,5 GB para todo el archivo histórico 2018–2026).
  - Máscaras estáticas/anuales a 10 m (`~12 M` píxeles): **~75 MB/año**.
  - Cómputo de actualización quincenal en CPU estándar (4 vCPU): **< 4 minutos** por ejecución.
- **Despliegue España forestal (~185.000 km² útiles en `v1.0`):**
  - Malla 50 m (`~74 M` píxeles forestales, descartando zonas agrícolas/urbanas con máscara forestal): **~18–25 GB/año** en Zarr (`int16 + Blosc-ZSTD`).
  - Coste de almacenamiento en S3 Standard/IA: **< 1 €/mes** por año histórico; cómputo batch quincenal en instancias Spot: **~15–25 €/mes**.

---

## 5. Diseño Experimental de Validación LOYO (`ablation_study`)

Antes de introducir cualquier índice Sentinel-2 en producción (`src/boletus_madrid/model/suitability.py`), debe superar una **prueba empírica estricta fuera de muestra** acoplada al protocolo existente en `scripts/run_ablation_study.py`.

### 5.1. Reglas anti-fuga temporal y espacial
1. **Corte causal estricto:** para cada cita histórica en fecha `t_obs` (y cada punto de pseudo-ausencia en fecha `t_bg`), el composite dinámico de Sentinel-2 solo puede usar escenas con fecha `t_scene <= t_obs - 1 día` (ventana `[t_obs - 21 d, t_obs - 1 d]`). Jamás usar escenas posteriores a la cita.
2. **Ventana histórica de evaluación:** dado que Sentinel-2A comenzó operaciones regulares en junio de 2015 (y L2A homogéneo 2A+2B desde 2017–2018), el experimento LOYO se ejecutará sobre el subconjunto **2017–2026** (comparando en **estricta igualdad de muestra** el modelo base actual vs. el modelo + Sentinel-2; reportando aparte el subconjunto 2011–2016 con fallback neutro `z_ndmi = 0`).
3. **Integración en `scripts/run_ablation_study.py`:** añadir `run_sentinel2_ablation()` que evalúe exactamente las mismas métricas actuales más calibración probabilística:
   - `spatial_150m_auc`
   - `temp_year_auc`
   - `temp_aut_auc` (métrica crítica intra-otoño)
   - `coupled_auc` (métrica principal combinada)
   - `fn_rate_pct` (tasa de falsos negativos)
   - **Nuevas métricas obligatorias:** **Brier Score**, **ECE (10 bins)** y **Top-15 % Recall** (consistente con el paper técnico).
4. **Significación estadística:** **Bootstrap pareado estratificado por año (2.000 remuestras)** y **test de DeLong** sobre `coupled_auc` y `temp_aut_auc`, exigiendo intervalo de confianza al 95 % estrictamente positivo (`ΔAUC_95%_low > 0`).

### 5.2. Matriz de experimentos de ablación

| Experimento | Configuración | Hipótesis que evalúa |
| :--- | :--- | :--- |
| **E0 (Baseline)** | Boletáculo® actual (`7` estáticas + `4` dinámicas, sin S2) sobre citas 2017–2026 | Referencia estricta en la misma muestra temporal. |
| **E1 (Disturbance Gate)** | `E0` + compuerta `M_disturb` (`dNBR > 0.27` o `ΔNDVI < -0.18` persistente penaliza `H_est`) | Elimina falsos positivos en montes quemados o talados recientemente. |
| **E2 (Dynamic `fcc` + Phenology)** | Sustituir/actualizar `fcc` estático con `NDVI/DCI` estacional de S2 | Comprueba si S2 supera o complementa a PNOA-LiDAR en `spatial_150m_auc` y `coupled_auc`. |
| **E3 (Canopy Moisture `z_NDMI`)** | Añadir `z_NDMI` (ventana 21 d causal) modulando el término de humedad edáfica en `F_din` | Mide ganancia real en **`temp_aut_auc`**, **`coupled_auc`** y **Brier Score** al captar desecación de ladera no vista por el reanálisis a 9 km. |
| **E4 (Full S2 Coupled)** | `E1 + E2 + E3` con búsqueda de peso acotada dentro de cada fold LOYO (nested CV) | Cuantifica ganancia total libre de sobreajuste de hiperparámetros. |
| **E5 (Ablación sin LiDAR)** | `E4` eliminando `fcc` de PNOA-LiDAR | Evalúa degradación en comarcas españolas donde el vuelo LiDAR tenga > 6 años de antigüedad. |

### 5.3. Criterios objetivos de paso a producción (Go / No-Go)
- **Módulo de perturbaciones (`E1`):** paso a producción si reduce falsos positivos sobre perímetros de incendios/cortas oficiales en `>= 80 %` con `0 %` de falsos descartes sobre citas verificadas activas.
- **Módulo dinámico `z_NDMI` (`E3/E4`):** paso a producción **solo si** logra `Δcoupled_auc >= +0.015` (o `Δtemp_aut_auc >= +0.025`) con `p < 0.05` en test pareado LOYO **y** mejora o mantiene el **Brier Score** (`ΔBrier <= -0.005`) sin incrementar `fn_rate_pct`. Si no supera el umbral, se mantiene únicamente `E1` (vigilancia de incendios/cortas) evitando añadir complejidad innecesaria al núcleo biofísico.

---

## 6. Hoja de Ruta en 3 Fases

### Fase 1 — PoC Histórico y Validación LOYO en 4 Zonas Piloto (Semanas 1–4)
- **Entregables técnicos:**
  - Script `scripts/ingest_sentinel2_pilots.py` sobre CDSE STAC + fallback AWS Earth Search (`odc-stac`), descargando serie 2017–2026 para las 4 zonas de Madrid (`EPSG:25830`).
  - Pipeline de enmascaramiento (`SCL` + `OmniCloudMask` + corrección de sombra topográfica con `MDT05` + armonización offset Baseline 04.00).
  - Generación del cubo Zarr `data/processed/sentinel2_pilots_50m.zarr` + climatología quincenal 2018–2025.
  - Ejecución de la matriz `E0–E5` en `scripts/run_ablation_study.py` y reporte `data/validation/sentinel2_ablation_report.json`.
- **Hito de decisión:** comité técnico evalúa métricas LOYO (AUC, Brier, FN) para aprobar pesos y compuerta `M_disturb`.

### Fase 2 — Pipeline Operacional Quincenal y Alertas de Obsolescencia Forestal (Semanas 5–10)
- **Entregables técnicos:**
  - Job automatizado cada 5 días (conforme pasan Sentinel-2A/2B/2C) que actualiza el composite móvil de 15 días en COG/Zarr y calcula `z_NDMI` y `MSI`.
  - Detector automático de incendios y cortas recientes (`dNBR` + `ΔNDVI`/`ΔNDMI`) que emite alertas internas de invalidación de parcelas en `H_est` y registra polígonos afectados.
  - Integración desacoplada en `src/boletus_madrid/model/engine.py` con **fallback seguro** (si una comarca lleva > 30 días cubierta de nubes en invierno, el término S2 decae suavemente a peso neutro sin romper el cálculo diario).
  - Monitorización de frescura (`valid_days_age`), cobertura libre de nubes y latencia de ingesta.

### Fase 3 — Escalado Nacional (España `v1.0`) y Fusión Multimodal (Meses 3–6)
- **Entregables técnicos:**
  - Extensión del cubo Zarr/COG a los ~185.000 km² de masa forestal ectomicorrícica española (Sistema Central, Sistema Ibérico, Pirineos, Cordillera Cantábrica, Montes de Toledo, Sierra Morena y sistemas béticos) particionado por teselas MGRS / comarcas.
  - Refinamiento fenológico (`DCI` + bandas Red-Edge `B05–B07`) para corregir desfases entre mapas forestales autonómicos heterogéneos y calibrar caducifolias vs. pinares en tiempo real.
  - Exploración de **embeddings espectrales ligeros** (p. ej. parches `[6×64×64]` o features multitemporales) únicamente como capa auxiliar sobre parcelas inventariadas de productividad real (p. ej. redes científicas de parcelas permanentes) una vez consolidado el volumen de citas nacionales.
