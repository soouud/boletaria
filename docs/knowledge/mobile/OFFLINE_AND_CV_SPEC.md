# Especificación Técnica: Paquetes Offline por Comarca y Pipeline Móvil de Boletáculo Vision

> **Versión:** 1.0 · **Complementa a:** [`INFRASTRUCTURE_STUDY.md`](INFRASTRUCTURE_STUDY.md) y [`BETA_ON_PHONE_PLAYBOOK.md`](BETA_ON_PHONE_PLAYBOOK.md)  
> **Datos verificados empíricamente** contra `config/madrid_zones.yaml`, `MultiZoneEngine` (`src/boletus_madrid/model/engine.py`), `data/models/boletaculo_vision_v1.0.pt`, `src/boletus_madrid/vision/boletaculo_vision.py` y `data/validation/boletaculo_vision_v1_report.json`.

---

## PARTE 1 — Arquitectura y Cálculo de Paquetes Offline por Comarca

### 1.1 Inventario geométrico y conteo exacto de tiles WebMercator (4 comarcas de Madrid)

A latitud ~40,8° N (Sierra de Guadarrama), la resolución en suelo de los tiles WebMercator (`256×256 px`, EPSG:3857) es:
- `z12`: ~28,9 m/px · `z13`: ~14,5 m/px · `z14`: ~7,2 m/px · `z15`: ~3,6 m/px · **`z16`: ~1,81 m/px**.

Dado que la malla actual de Boletáculo® es de **50 m/px** (`config/madrid_zones.yaml`) y el GNSS multibanda de un smartphone bajo bosque tiene una precisión de **2–5 m**, el **punto óptimo micológico** es:
- **Ortofoto IGN PNOA:** `z12–16` (~1,8 m/px; distingue pistas forestales, claros, arroyos y rodales sin disparar el tamaño como haría `z17`, que multiplica ×4 el peso).
- **DEM Terrain-RGB 3D y capas Boletáculo®:** `z10–13` (~14,5 m/px; cubre sobradamente la resolución nativa de 50 m y MapLibre hace *overzoom* fluido por GPU hasta `z18` sin descargar tiles redundantes).

Conteo **exacto** de tiles calculado sobre las bounding boxes de `config/madrid_zones.yaml`:

| Comarca (`zone_id`) | Dimensiones y Área | `z10` | `z11` | `z12` | `z13` | `z14` | `z15` | `z16` | **Total `z10–13`** (DEM / IA) | **Total `z12–15`** (PNOA Ligero) | **Total `z12–16`** (PNOA Montaña) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`guadarrama_lozoya`** (Lozoya – Morcuera – Canencia) | 20,2 × 15,6 km (**314,8 km²**) | 2 | 4 | 9 | 36 | 120 | 414 | 1.530 | **51** | **579** | **2.109** |
| **`alto_guadarrama`** (Navacerrada – Fuenfría) | 15,2 × 10,0 km (**152,0 km²**) | 1 | 2 | 6 | 20 | 63 | 216 | 782 | **29** | **305** | **1.087** |
| **`sierra_rincon`** (Montejo – Puebla) | 16,8 × 15,6 km (**261,6 km²**) | 2 | 4 | 9 | 30 | 100 | 342 | 1.295 | **45** | **481** | **1.776** |
| **`sierra_oeste`** (Cenicientos – Cadalso – Rozas) | 21,2 × 15,6 km (**330,8 km²**) | 1 | 2 | 12 | 35 | 108 | 408 | 1.598 | **52** | **563** | **2.161** |
| **TOTAL 4 Comarcas Madrid** | **1.059,3 km²** | **6** | **12** | **36** | **121** | **391** | **1.380** | **5.205** | **177** | **1.928** | **7.133** |

---

### 1.2 Mediciones empíricas de peso por tile y optimización de codecs

Mediciones directas sobre `MultiZoneEngine` en `guadarrama_lozoya` (`z11–z13`) y sobre tiles WMTS IGN PNOA típicos de masa forestal:

| Capa | Formato actual en `server.py` | Peso medido por tile (`256×256`) | Formato offline recomendado en PMTiles | Peso optimizado por tile | Ahorro y nota técnica crítica |
| :--- | :--- | :---: | :--- | :---: | :--- |
| **Ortofoto IGN PNOA** | JPEG WMTS (`image/jpeg`) | ~20–26 KB (media **22 KB**) | **WebP lossy `q=78`** (`method=4`) | **~14–16 KB** (media **15 KB**) | **-32 %** sin pérdida perceptible de detalle en pistas/copas. |
| **DEM 3D Terrain-RGB** | PNG-L1 (`compress_level=1`) | 77–97 KB (PNG-L9: **58–85 KB**, media **68 KB**) | **PNG-L9 optimizado** o **WebP *lossless*** | **~50–68 KB** (media **55 KB** en WebP-LL) | **PROHIBIDO usar compresión con pérdidas** (JPEG / WebP lossy) en Terrain-RGB: un error de ±1 en el canal rojo `R` induce picos falsos de **±6.553 m** en el relieve 3D. |
| **Capa Boletáculo® (`suitability`, `static_habitat`, etc.)** | PNG-L1 RGBA 32-bit | 85–117 KB (PNG-L9: **74–111 KB**) | **WebP `q=80` con alfa** o **PNG-8 paletizado (64 colores)** | **~12–18 KB** (media **15 KB**) | **-83 %** porque la rampa de color (`_SUITABILITY_STOPS` en `engine.py:147`) es suave y usa 6 paradas continuas. |
| **Vectoriales (`zones`, `cotos`, `contours_100`, `contours_50`)** | GeoJSON plano | `zones`: 2,5 KB · `cotos`: 40,8 KB · `contours_100`: 155,4 KB · `contours_50`: 303,4 KB | **GeoJSON gzip** (o PMTiles vectorial MVT) | `zones`: **0,8 KB** · `cotos`: **11,3 KB** · `contours_100`: **31,7 KB** · `contours_50`: **61,1 KB** | **< 110 KB** totales para las 4 comarcas juntas. |
| **Rejilla binaria de inspección offline (`/api/inspect` sin red)** | No existe aún | N/A | **Binario compacto `uint8` + zstd/gzip** sobre malla nativa (`408×308` = 125.664 celdas) | **~450 KB / comarca** (total) | 8 canales cuantizados (`dem`, `host_id`, `legal_zone`, `fcc`, `twi`, `soil_temp`, `soil_moisture`, `suitability`) permiten pulsar cualquier punto en Modo Avión y ver altitud, bosque, coto y factor limitante al instante. |

---

### 1.3 Tamaño total de paquetes descargables por comarca (3 perfiles)

#### A) Separación en Paquete Estático (anual) vs Paquete Dinámico (pre-salida)
Para que el recolector **no descargue 40 MB cada vez que llueve**, cada comarca se divide en dos archivos **PMTiles v3**:
1. **`{zone_id}_static_v{N}.pmtiles`** (Ortofoto PNOA + DEM Terrain-RGB + Hábitat Estático + Vectoriales) → se descarga **1 vez por temporada** en casa por Wi-Fi.
2. **`{zone_id}_forecast_{YYYYMMDD}.pmtiles` + `{zone_id}_inspect_{YYYYMMDD}.bin.gz`** (Idoneidad del día + proyección +10 días + rejilla de inspección) → **delta ultrarrápido de 1–4 MB** que se actualiza en 2 segundos antes de salir de casa (TTL 72 h).

#### B) Tabla de pesos reales por comarca (en MB)

| Comarca | Paquete Estático **Ligero** (`PNOA z12–15 WebP` + `DEM z10–13` + Vect.) | Paquete Estático **Montaña Estándar** (`PNOA z12–16 WebP` + `DEM z10–13` + Vect.) | Delta Dinámico **Fin de Semana** (4 especies × hoy + `inspect.bin.gz`) | Delta Dinámico **+10 días** (1 especie × 11 días + `inspect.bin.gz`) | **TOTAL Montaña Estándar + Fin de Semana** | **TOTAL Futuro Pro+ MDT02 (`DEM z10–14` + `IA z10–14`)** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`guadarrama_lozoya`** (314,8 km²) | **12,1 MB** | **35,2 MB** | **3,6 MB** | **8,9 MB** | **38,8 MB** | ~54 MB |
| **`alto_guadarrama`** (152,0 km²) | **6,5 MB** | **18,3 MB** | **2,1 MB** | **5,2 MB** | **20,4 MB** | ~29 MB |
| **`sierra_rincon`** (261,6 km²) | **10,2 MB** | **29,6 MB** | **3,2 MB** | **7,9 MB** | **32,8 MB** | ~46 MB |
| **`sierra_oeste`** (330,8 km²) | **11,9 MB** | **36,1 MB** | **3,7 MB** | **9,1 MB** | **39,8 MB** | ~56 MB |
| **LAS 4 COMARCAS DE MADRID** | **40,7 MB** | **119,2 MB** | **12,6 MB** | **31,1 MB** | **131,8 MB** | **~185 MB** |

> **Conclusión de dimensionamiento:** Descargar **toda la sierra micológica de Madrid completa** en calidad montaña (`z12–16`, ~1,8 m/px, 3D + 4 especies) ocupa apenas **~132 MB** (menos que un episodio de podcast en vídeo o 40 fotos del móvil). Una sola comarca para el sábado ocupa **20–40 MB** y sus actualizaciones meteorológicas semanales solo **2–4 MB**.

---

### 1.4 Formato de empaquetado (`PMTiles v3`), distribución CDN y consumo en Capacitor

#### ¿Por qué `PMTiles v3` en lugar de `MBTiles`?
- **Un único archivo inmutable y secuencial** con índice espacial Hilbert integrado: se aloja directamente en **Cloudflare R2** (0 € de tráfico egress) o S3 sin servidor de tiles intermedio.
- **Descarga con reanudación (`Range: bytes=...`)** y verificación de integridad `SHA-256` antes de activar el paquete en el móvil.
- **Compatibilidad nativa con MapLibre GL JS** mediante la librería oficial `pmtiles` (`maplibregl.addProtocol("pmtiles", protocol.tile)`), sin necesidad de abrir un segundo motor SQLite solo para leer imágenes de tiles.
- **Respeto a la infraestructura pública del IGN:** El backend de Boletaria construye el paquete PNOA de cada comarca **una sola vez al año** respetando los términos de reutilización y atribución obligatoria (`© Instituto Geográfico Nacional de España — CC-BY 4.0`) y sirve el `.pmtiles` a los usuarios desde CDN propia, evitando saturar los servidores WMTS del IGN.

#### Manifiesto de paquetes (`GET /api/offline/catalog`)
```json
{
  "catalog_version": "2026-10-18T06:30:00Z",
  "zones": [
    {
      "zone_id": "guadarrama_lozoya",
      "name": "Valle del Lozoya - Morcuera - Canencia",
      "bbox": [-3.94, 40.81, -3.70, 40.95],
      "static_packs": {
        "standard_z12_16": {
          "url": "https://cdn.boletaria.es/packs/guadarrama_lozoya_pnoa_z12_16_v1.pmtiles",
          "dem_url": "https://cdn.boletaria.es/packs/guadarrama_lozoya_dem_z10_13_v1.pmtiles",
          "vectors_url": "https://cdn.boletaria.es/packs/guadarrama_lozoya_vectors_v1.json.gz",
          "total_bytes": 36909875,
          "sha256": "<hex>"
        },
        "lite_z12_15": {
          "url": "https://cdn.boletaria.es/packs/guadarrama_lozoya_pnoa_z12_15_v1.pmtiles",
          "dem_url": "https://cdn.boletaria.es/packs/guadarrama_lozoya_dem_z10_13_v1.pmtiles",
          "vectors_url": "https://cdn.boletaria.es/packs/guadarrama_lozoya_vectors_v1.json.gz",
          "total_bytes": 12687769,
          "sha256": "<hex>"
        }
      },
      "dynamic_pack": {
        "generated_at": "2026-10-18T06:30:00Z",
        "expires_at": "2026-10-21T06:30:00Z",
        "suitability_pmtiles_url": "https://cdn.boletaria.es/daily/20261018/guadarrama_lozoya_boletaculo.pmtiles",
        "inspect_grid_url": "https://cdn.boletaria.es/daily/20261018/guadarrama_lozoya_inspect.bin.gz",
        "total_bytes": 3774873,
        "sha256": "<hex>"
      }
    }
  ]
}
```

#### Lectura offline eficiente en Capacitor (sin cargar 35 MB en RAM de WebView)
En iOS/Android, leer un `.pmtiles` de 35 MB como `ArrayBuffer` completo saturaría el puente JS de Capacitor. Se implementa un `Source` de `pmtiles` backed por **HTTP Range local** (un micro-servidor HTTP embebido en loopback `127.0.0.1:<puerto>` en Swift/Kotlin o plugin nativo `readRange(path, offset, length)` que devuelve solo los 15 KB del tile solicitado):
- Consumo de RAM en el móvil para servir una comarca de 35 MB: **< 4 MB** (solo cabecera + directorio PMTiles en caché).
- Caducidad UX: Si `now > expires_at` (72 h sin cobertura), el mapa **sigue funcionando 100 %**, mostrando una insignia ámbar *"Previsión del 18 oct (conecta a Wi-Fi para actualizar lluvias)"* y dejando siempre operativa la capa fija de **Hábitat Estático** + **Cotos** + **Setales privados**.

---

## PARTE 2 — Pipeline de Conversión y Cuantización Móvil de `boletaculo_vision_v1.0.pt`

### 2.1 Anatomía real verificada del modelo actual

Inspección binaria directa de `data/models/boletaculo_vision_v1.0.pt` (106 MiB en disco) y `src/boletus_madrid/vision/boletaculo_vision.py`:

| Componente | Origen | Parámetros | Peso FP32 | Rol en inferencia móvil |
| :--- | :--- | :---: | :---: | :--- |
| **Backbone Stages 0–2 + Stem** | `BVRA/convnext_base.in1k_ft_fungitastic_224` (congelado en `dual-l2sp`) | 60.123.264 | 240,49 MB | Extractor visual base (entrada `1×3×224×224` RGB). |
| **Backbone Stage 3 (`stage3_state_dict`)** | `boletaculo_vision_v1.0.pt` (31 tensores fine-tuned L2-SP + KD) | 27.443.200 | 109,77 MB | Adaptación fina a morfología de *Boletus* ibéricos. |
| **Cabeza FungiTastic original (`head.fc`)** | Base repo (2.829 clases) | 2.899.725 | 11,60 MB | **Se descarta** en el paquete móvil (ahorra 11,6 MB FP32). |
| **Cabeza Ibérica (`adapter_state_dict`)** | `boletaculo_vision_v1.0.pt` (`IberianAdapterHead`, 9 tensores) | 411.159 | 1,64 MB | `LayerNorm(1024)` → `Linear(1024→384)` → `GELU` → `Dropout(0.30)` → `Linear(384→11)` + `0.35*skip(1024→11)` + temperatura `T = 0.9138`. |
| **TOTAL MODELO MÓVIL FUSIONADO** | **ConvNeXt-Base (0–3) + `IberianAdapterHead`** | **87.977.623** | **351,91 MB** | Entrada `224×224 RGB` → Salida 11 probabilidades calibradas + desviación epistémica MC. |

**Línea base oficial en test ciego (`n = 586` imágenes, `data/validation/boletaculo_vision_v1_report.json`):**
- **Top-1 Accuracy:** `84,47 %`
- **Macro-F1:** `84,21 %`
- **Recall *Boletus aereus*:** `91,14 %`
- **Rechazo de peligrosas (`n = 178`):** `98,88 %` (`2` falsos comestibles: 1 *C. calopus* → *B. edulis* y 1 *C. calopus* → *I. badia*; `safety_gate_passed: false`)
- **Temperatura aprendida:** `T = 0.9138` · **MC passes:** `20` · **Incertidumbre epistémica media (`mean_mc_std_pred`):** `0,0847` · **Tasa de abstención (`< 0,55`):** `14,85 %`.

---

### 2.2 Optimización arquitectónica clave para móvil: Split Backbone + MC-Head

En el entrenamiento (`train_boletaculo_vision_v1.py:456`), la incertidumbre epistémica se calcula con **20 pases Monte Carlo Dropout** (`mc_passes = 20`). Si se exportara un grafo monolítico con Dropout activo de extremo a extremo, el teléfono ejecutaría los 87,6M parámetros 20 veces (~1,5 segundos y sobrecalentamiento).

**Solución Split (idéntica matemáticamente a `train_boletaculo_vision_v1.py`, 20× más rápida):**
1. **Artefacto 1 — `boletaculo_backbone.{mlpackage|ort}` (87,57M params, determinista, cuantizado):**
   - Entrada: `image [1, 3, 224, 224]` (o `ct.ImageType` uint8 RGB con normalización ImageNet/timm `data_cfg["mean"]` / `data_cfg["std"]` fusionada en el primer nodo).
   - Salida: `embedding [1, 1024]` (`float32`/`float16`).
   - Se ejecuta **1 sola vez** en el acelerador neural (ANE en iOS / NNAPI-GPU-XNNPACK en Android).
2. **Artefacto 2 — `boletaculo_adapter_mc.json` / `.onnx` (411K params, **0,82 MB en FP16**):**
   - Se ejecuta **20 veces en paralelo** (tensor `[20, 1024]` con máscara Bernoulli `p = 0.30` generada en Swift/Kotlin/JS + división por `T = 0.9138` + `softmax`).
   - Coste total de los 20 pases MC-Dropout: **< 1,8 ms en CPU móvil**.
   - Devuelve exactamente `(mean_probs[11], std_probs[11])` para aplicar la puerta de abstención y la alerta toxicológica.

---

### 2.3 Tamaño, RAM y latencia estimada por formato y plataforma

| Variante de exportación | Plataforma objetivo | Tamaño en disco (descarga Wi-Fi) | RAM pico inferencia | Latencia estimada iPhone 14–16 (ANE) | Latencia estimada Android Gama Alta (SD 8 Gen 2/3) | Latencia estimada Android Gama Media (CPU XNNPACK) | Recomendación |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **FP32 (Referencia PyTorch)** | Servidor / referencia | 352 MB | ~900 MB | N/A | N/A | N/A | Solo referencia de paridad |
| **CoreML FP16 (`.mlpackage`)** | iOS 16+ (ANE / GPU) | **~176 MB** | ~380 MB | **35–55 ms** | — | — | Paridad casi exacta (Δ < 0,05 pp); respaldo si INT8 degradara |
| **CoreML W8A16 Linear / Palettized INT8** | **iOS 16+ (ANE)** | **~89–92 MB** | **~240 MB** | **30–50 ms** | — | — | **Óptimo iOS v1.0** (mitad de peso, Δ < 0,25 pp esperado) |
| **CoreML W4A16 Palettized INT4 (LUT 4-bit)** | iOS 17+ (A15/A16/A17/A18) | **~46–48 MB** | **~180 MB** | **28–45 ms** | — | — | Evaluar en validación; adoptar solo si pasa Δ < 0,5 pp y 0 tóxicas extra |
| **ONNX Runtime Mobile FP16 (`.ort`)** | Android (GPU / NNAPI) | **~176 MB** | ~390 MB | — | 85–140 ms | 450–700 ms | Demasiado pesado en gama media CPU |
| **ONNX Runtime Mobile QDQ INT8 (`.ort`)** | **Android (XNNPACK / NNAPI)** | **~90–94 MB** | **~230 MB** | — | **65–115 ms** | **220–390 ms** | **Óptimo Android v1.0** |
| **LiteRT (TFLite) INT8 (vía `ai-edge-torch`)** | Android alternativa | ~90–94 MB | ~220 MB | — | 60–110 ms | 210–360 ms | Alternativa si se integra Google Play AI Delivery |
| **Destilado v1.1 (`ConvNeXt-Nano` INT8, 15,0M)** | **iOS + Android v1.1+** | **~16 MB** | **~85 MB** | **12–20 ms** | **25–45 ms** | **70–120 ms** | **Meta v1.1** (cabe casi instantáneo y multiplica ×3 autonomía) |
| **Destilado v1.1 (`MobileNetV4-Conv-M` INT8, 8,4M)** | iOS + Android gama baja | **~9 MB** | **~55 MB** | **8–14 ms** | **18–32 ms** | **45–80 ms** | Candidato B para destilación |

---

### 2.4 Pipeline reproducible de exportación y cuantización (5 pasos)

> **Dependencias del entorno `.venv-cv`:** `torch`, `timm`, `onnx>=1.16`, `onnxslim`, `onnxruntime>=1.19`, `coremltools>=8.0` (ejecutable en macOS Apple Silicon).

#### Paso 1 — Fusión del checkpoint delta (`boletaculo_vision_v1.0.pt`) en módulo limpio exportable
```python
import torch
import torch.nn as nn
import timm
from boletus_madrid.vision import build_torch_components

def load_merged_boletaculo_vision(ckpt_path: str):
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    base = timm.create_model(f"hf-hub:{ckpt['base_repo']}", pretrained=True)
    if "stage3_state_dict" in ckpt:
        base.stages[-1].load_state_dict(ckpt["stage3_state_dict"], strict=True)
    base.eval()

    data_cfg = timm.data.resolve_model_data_config(base)
    comps = build_torch_components()
    head = comps["IberianAdapterHead"](embed_dim=1024, num_classes=len(ckpt["iberian_classes"]))
    head.load_state_dict(ckpt["adapter_state_dict"], strict=True)
    head.eval()

    class BackboneExtractor(nn.Module):
        def __init__(self, m):
            super().__init__()
            self.m = m
        def forward(self, x: torch.Tensor) -> torch.Tensor:
            # x: [1, 3, 224, 224] normalizado con data_cfg['mean'] y data_cfg['std']
            return self.m.forward_head(self.m.forward_features(x), pre_logits=True)

    return BackboneExtractor(base).eval(), head, data_cfg, ckpt
```

#### Paso 2 — Exportación a CoreML `.mlpackage` (iOS ANE: FP16 → W8A16 INT8 → prueba W4A16)
```python
import coremltools as ct
import coremltools.optimize.coreml as cto

backbone, head, data_cfg, ckpt = load_merged_boletaculo_vision("data/models/boletaculo_vision_v1.0.pt")
dummy = torch.randn(1, 3, 224, 224)
traced = torch.jit.trace(backbone, dummy)

mean = data_cfg["mean"]   # típicamente (0.485, 0.456, 0.406)
std = data_cfg["std"]     # típicamente (0.229, 0.224, 0.225)
# Fusión de normalización en ct.ImageType (evita errores de preprocesado en Swift):
# Nota: si std difiere por canal, usar scale=1/(255*mean_std) o normalizar explícitamente en grafo wrapper.

mlmodel_fp16 = ct.convert(
    traced,
    inputs=[ct.TensorType(name="pixel_values", shape=(1, 3, 224, 224))],
    outputs=[ct.TensorType(name="embedding_1024")],
    compute_precision=ct.precision.FLOAT16,
    minimum_deployment_target=ct.target.iOS16,
    compute_units=ct.ComputeUnit.ALL,  # CPU + GPU + Apple Neural Engine
)
mlmodel_fp16.save("artifacts/boletaculo_backbone_fp16.mlpackage")

# Cuantización W8A16 (pesos INT8 simétricos por canal, activaciones FP16 -> máxima preservación de accuracy)
op_cfg_w8 = cto.OpLinearQuantizerConfig(mode="linear_symmetric", dtype="int8", granularity="per_channel")
mlmodel_int8 = cto.linear_quantize_weights(mlmodel_fp16, config=cto.OptimizationConfig(global_config=op_cfg_w8))
mlmodel_int8.save("artifacts/boletaculo_backbone_w8a16.mlpackage")
```
*Por qué `W8A16` (pesos INT8 + activaciones FP16) en iOS:* En ConvNeXt, las capas `LayerNorm` + `GELU` + convoluciones `7×7` depthwise sufren mucho más con activaciones INT8 que con pesos INT8. Mantener activaciones en FP16 en el Apple Neural Engine reduce el tamaño **~50 % (~90 MB)** con degradación típica **< 0,15 pp** y sin necesitar calibración compleja.

#### Paso 3 — Exportación a ONNX + Cuantización Estática QDQ INT8 para Android (`ONNX Runtime Mobile`)
```python
import onnx
from onnxruntime.quantization import (
    CalibrationDataReader, CalibrationMethod, QuantFormat, QuantType, quantize_static
)
from onnxruntime.quantization.preprocess import quant_pre_process

# 3.1 Exportar ONNX FP32 limpio (opset 17)
torch.onnx.export(
    backbone, dummy, "artifacts/boletaculo_backbone_fp32.onnx",
    opset_version=17,
    input_names=["pixel_values"],
    output_names=["embedding_1024"],
    do_constant_folding=True,
)

# 3.2 Preprocesado obligatorio para QDQ (shape inference + optimización de grafo)
quant_pre_process(
    "artifacts/boletaculo_backbone_fp32.onnx",
    "artifacts/boletaculo_backbone_prep.onnx",
    skip_symbolic_shape=False,
)

# 3.3 Calibración estratificada (220 imágenes del split 'val': 20 por cada una de las 11 clases)
# Importante: excluir capas LayerNorm y la primera conv stem de cuantización INT8 agresiva
# para mantener la pérdida de accuracy < 0,5 pp en ConvNeXt.
quantize_static(
    model_input="artifacts/boletaculo_backbone_prep.onnx",
    model_output="artifacts/boletaculo_backbone_int8_qdq.onnx",
    calibration_data_reader=IberianValCalibrationReader("data/raw/iberian_boletus_cv", n_per_class=20),
    quant_format=QuantFormat.QDQ,
    activation_type=QuantType.QUInt8,
    weight_type=QuantType.QInt8,
    per_channel=True,
    calibrate_method=CalibrationMethod.Percentile,  # Percentile 99.99% evita outliers en ConvNeXt GELU
    extra_options={"ActivationSymmetric": False, "WeightSymmetric": True},
)
```

#### Paso 4 — Compilación a formato móvil `.ort` (reduce overhead y tamaño del runtime Android)
```bash
python3 -m onnxruntime.tools.convert_onnx_models_to_ort \
  artifacts/boletaculo_backbone_int8_qdq.onnx \
  --optimization_style Fixed \
  --enable_type_reduction
```
Esto genera `boletaculo_backbone_int8_qdq.ort` + un archivo `required_operators.config` para compilar/usar un binario de ONNX Runtime Mobile ligero en Android (~6–8 MB de librería `.so` en lugar de ~25 MB).

#### Paso 5 — Exportación de la cabeza `IberianAdapterHead` (411K params, < 0,9 MB)
Guardar `adapter_weights_fp16.bin` + `adapter_meta.json` con:
- `learned_temperature: 0.9138`
- `dropout_p: 0.30`, `mc_passes: 20`
- `abstain_threshold: 0.55`
- `danger_override_threshold: 0.08` (si $\sum_{c \in \text{peligrosas}} p_c \ge 0.08$, bloquear etiqueta verde "Comestible" y mostrar alerta roja/ámbar de precaución obligatoria).
- Tabla de las 11 clases ibéricas (`IBERIAN_CLASSES`) con nombre científico, nombre común, categoría y bandera `is_dangerous`.

---

### 2.5 Protocolo obligatorio de validación de paridad (Δ Accuracy < 0,5 % y Puerta de Seguridad)

Ningún modelo cuantizado puede subirse a TestFlight o producción sin superar automáticamente este **harness de validación sobre las 586 imágenes del split `test` ciego** (`data/raw/iberian_boletus_cv/manifest.json`), usando exactamente `evaluate_iberian_metrics()` de `src/boletus_madrid/vision/boletaculo_vision.py`:

| Métrica de control | Referencia FP32 (`boletaculo_vision_v1_report.json`) | Umbral mínimo de aceptación móvil | Regla de rechazo automático |
| :--- | :---: | :---: | :--- |
| **Top-1 Accuracy (586 imgs)** | `84,47 %` | **≥ 83,97 %** ($\Delta < 0,50\text{ pp}$) | Rechazar si $\Delta \ge 0,50\text{ pp}$; activar cuantización mixta (dejar `stages.3` en FP16). |
| **Macro-F1 (11 clases)** | `84,21 %` | **≥ 83,71 %** ($\Delta < 0,50\text{ pp}$) | Rechazar si $\Delta \ge 0,50\text{ pp}$. |
| **Recall *Boletus aereus* (`n=79`)** | `91,14 %` | **≥ 90,64 %** ($\Delta < 0,50\text{ pp}$) | Rechazar si pierde precisión en especie diferencial ibérica. |
| **Falsos comestibles sobre peligrosas (`n=178`)** | `2` (`98,88 %` rechazo) | **Beta:** ≤ `2` (0 degradación adicional)<br>**Prod v1.0:** **`0`** (`100,0 %` rechazo con `danger_override_threshold` / v1.1) | **Criterio duro (bloqueante):** cualquier aumento en falsos comestibles descarta inmediatamente el artefacto cuantizado. |
| **Paridad de embeddings (coseno medio)** | `1,0000` | **≥ 0,995** (`FP16`: ≥ 0,9995; `W8A16`: ≥ 0,997) | Detecta desajustes silenciosos en normalización RGB o `LayerNorm`. |
| **Desviación máxima de probabilidad calibrada** | `0,000` | $\text{MAE}(p_{\text{quant}}, p_{\text{fp32}}) < 0,015$ | Si supera 0,015, re-ajustar `learned_temperature` sobre el split `val` con el modelo ya cuantizado (*Post-Quantization Temperature Scaling*). |
| **Latencia P95 + Memoria pico en dispositivo real** | — | iOS < 100 ms / < 300 MB RAM<br>Android gama media < 450 ms / < 300 MB RAM | Evita `OOM Kill` por parte de iOS Jetsam al coexistir con MapLibre GL WebGL. |

#### Plan de contingencia si INT8 estático (Android QDQ) supera 0,5 pp de pérdida
En arquitecturas `ConvNeXt`, la cuantización W8A8 completa suele concentrar el error en las convoluciones `depthwise 7×7` de `stages.3` y en las capas `LayerNorm`. Si `boletaculo_backbone_int8_qdq.onnx` pierde > 0,5 pp:
1. **Cuantización selectiva (Mixed Precision):** mantener `stages.3` (o solo los nodos sensibles detectados por sensibilidad capa-a-capa con `onnxruntime.quantization.qdq_loss_debug`) en FP16 y cuantizar `stages.0–2` en INT8 → peso ~118 MB y Δ típico < 0,15 pp.
2. **Post-Quantization Calibration:** re-ejecutar `fit_temperature_scaling()` sobre las embeddings extraídas del modelo INT8 en `val` (`n = 608`) para recalibrar `T` y recuperar la exactitud de las probabilidades.

---

### 2.6 Hoja de ruta CV Móvil v1.1 — Destilación a < 20 MB

Una vez que Boletaria esté en manos de los primeros recolectores beta y se corrijan los 2 errores de *Caloboletus calopus* del modelo maestro (`ConvNeXt-Base`), la siguiente iteración de arquitectura móvil aplicará **Knowledge Distillation (KD)** del maestro v1.1 hacia un estudiante compacto nativo móvil:

| Candidato estudiante (`timm`) | Parámetros | Peso FP16 | Peso INT8 | Ventaja principal |
| :--- | :---: | :---: | :---: | :--- |
| **`convnext_nano`** | 15,0M | 30,0 MB | **15,0 MB** | Misma familia inductiva que el maestro; transferencia de embeddings `640-D` muy estable. |
| **`mobilenetv4_conv_medium`** | 8,4M | 16,9 MB | **8,5 MB** | Diseñado específicamente para latencia mínima en ANE/NNAPI (< 20 ms) con bloques *Universal Inverted Bottleneck*. |

- **Función de pérdida de destilación:** $\mathcal{L} = 0{,}5 \cdot \mathcal{L}_{\text{AsymmetricSafetyCE}}(5\times) + 0{,}5 \cdot T_{\text{kd}}^2 \cdot \text{KL}(\sigma(z_s/T_{\text{kd}}) \,\|\, \sigma(z_t/T_{\text{kd}}))$ enriquecida con **fusión de metadatos offline del móvil** (altitud DEM local + mes del año + árbol huésped del rodal en `inspect.bin.gz`), lo que aporta señal ecológica gratuita sin cobertura y compensa la reducción de parámetros visuales.
