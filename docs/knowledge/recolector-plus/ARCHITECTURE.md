# Arquitectura de Recolector+ y Boletáculo Vision

> **Ámbito:** Documento de arquitectura de producción y piloto de **Recolector+**, el asistente conversacional de campo y visión computacional integrado en Boletaria Studio y en la futura app móvil (iOS / Android).
> **Estado:** Piloto operativo v0.1 implementado en `src/boletus_madrid/recolector/` y expuesto vía API REST en Boletaria Studio.

---

## 1. Visión general y principio de diseño

**Recolector+** no es un chatbot genérico conectado a un LLM sin contexto: es un **agente de campo anclado en datos geoespaciales, microclimáticos y normativos reales** del motor propietario **Boletáculo®** (`BoletusEngine` / `MultiZoneEngine`), complementado con **Boletáculo Vision** para identificación visual asistida con control de seguridad micológica.

Sus cinco principios arquitectónicos son:
1. **Grounding determinista obligatorio:** cada cifra de idoneidad, lluvia, temperatura del suelo, cota, sector recomendado o normativa de coto procede del `Context Builder` sobre `BoletusEngine` — el LLM nunca inventa coordenadas, partes meteorológicos ni permisos.
2. **Privacidad zero-leak:** las chinchetas GPS privadas de otros usuarios jamás entran en el contexto; el asistente solo ve datos agregados del motor o el punto/comarca explícitamente consultado por el usuario autenticado.
3. **Seguridad micológica innegociable:** guardrails pre-prompt y post-generación prohíben tajantemente certificar comestibilidad para consumo humano.
4. **Independencia de proveedor LLM:** interfaz desacoplada (`LLMProvider`) con modo piloto determinista sin clave externa (`boletaculo_pilot_engine`) y conectores listos para Gemini, Claude, OpenAI o modelos propios.
5. **Control estricto de costes en picos estacionales:** caché multi-nivel por `(comarca, fecha, especie, escenario)` y separación de cuotas entre inferencia LLM y visión computacional.

---

## 2. Diagrama de arquitectura extremo a extremo

```mermaid
flowchart TD
    UI["Frontend: Boletaria Studio / App Móvil (Chat, Calendario, Foto)"]
    API["API REST Flask (/api/recolector/*)"]
    QUOTA["Gestor de Cuotas y Rate-Limit (Plan + Caché Anti-Doble-Cobro)"]
    CACHE["Caché de Informes (comarca + fecha + especie + escenario)"]
    CTX["Context Builder (src/boletus_madrid/recolector/context_builder.py)"]
    ENG["Motor Boletáculo® (BoletusEngine / MultiZoneEngine)"]
    ACC["AccountStore (comarca favorita, especie, plan, permisos QR)"]
    GUARD_IN["Guardrails de Entrada (seguridad consumo + protección IP)"]
    LLM["Abstracción LLM (Piloto Determinista / Gemini / Claude / OpenAI)"]
    GUARD_OUT["Guardrails de Salida (disclaimer obligatorio + filtro IP)"]
    VIS["Pipeline Boletáculo Vision (v1.0 PyTorch o Worker CV / Piloto)"]
    TEL["Telemetría de Tokens, Latencia y Costes"]

    UI -->|"status / daily-brief / chat"| API
    UI -->|"vision (multipart o base64)"| API
    API --> QUOTA
    QUOTA -->|"hit de caché (0 consumo)"| CACHE
    CACHE --> UI
    QUOTA --> CTX
    CTX --> ENG
    CTX --> ACC
    CTX --> GUARD_IN
    GUARD_IN --> LLM
    LLM --> GUARD_OUT
    GUARD_OUT --> CACHE
    GUARD_OUT --> TEL
    GUARD_OUT --> UI
    API -->|"sin bloqueo de cuota chat"| VIS
    VIS -->|"especie + % fiabilidad + alerta toxicidad"| UI
    VIS -->|"contexto visual (solo planes de pago)"| LLM
```

---

## 3. Componentes detallados

### 3.1. Frontend (Boletaria Studio & App Móvil)
- **Botón `Recolector+` en cabecera de Studio:** abre un cajón lateral armonizado con la interfaz 3D sin ocultar el mapa.
- **Integración con el calendario / selector de fecha:** junto al selector de fecha de Studio (`#targetDate`), el botón **"Generar informe Recolector+"** dispara `POST /api/recolector/daily-brief` ligado a la fecha elegida y a la comarca activa o favorita del usuario.
- **Presets rápidos de campo:** 4 chips predefinidos (*Informe del día*, *Estrategia y mejores sectores*, *Normativa y permisos*, *Identificar foto*).
- **Acciones conectadas al mapa 3D:** los sectores devueltos en el informe diario y el chat permiten volar la cámara MapLibre directamente a las coordenadas del sector legal recomendado.
- **Flujo de foto (Boletáculo Vision):** subida directa desde galería o cámara, barra visual de % de fiabilidad por candidato (Top-3), etiqueta de seguridad y aviso legal visible en todo momento.

### 3.2. Context Builder (`src/boletus_madrid/recolector/context_builder.py`)
Construye un paquete JSON compacto (~420–520 tokens) extrayendo únicamente datos verificados:
- **Resumen comarcal (`eng.get_summary`):** idoneidad máxima y media (%), hectáreas óptimas en suelo legal, lluvia acumulada en 25 días (mm), temperatura media del suelo (°C), humedad edáfica media ($\text{m}^3/\text{m}^3$), fuente meteorológica y ranking Top-5 de sectores legales agregados en bloques de ~500 m (preservando micro-setales).
- **Ventana evolutiva (`eng.forecast_evolution`):** tendencia a +7/+10 días, día pico proyectado y serie compacta de idoneidad/lluvia.
- **Inspección puntual opcional (`eng.inspect_point`):** si el usuario ha marcado un punto `(lon, lat)` en el mapa, añade altitud, pendiente, vegetación huésped, pH, factor limitante principal y régimen legal exacto del punto.
- **Normativa y permisos:** polígonos de cotos regulados y zonas prohibidas (`Parque Nacional`, `Hayedo de Montejo`) con URLs oficiales municipales y comprobación de los permisos guardados en `AccountStore`.
- **Perfil de usuario:** comarca favorita, especie favorita y plan activo (sin exponer credenciales ni coordenadas privadas de terceros).

### 3.3. Capa de LLM con abstracción de proveedor (`service.py`)
El servicio define una interfaz limpia de generación con dos modos operativos:
1. **Modo piloto determinista (`boletaculo_pilot_engine`):** activo por defecto cuando no existe `GEMINI_API_KEY`. Sintetiza informes diarios estructurados y respuestas conversacionales ricas directamente a partir del `Context Builder`. Coste de API = `0 €`, latencia `< 40 ms`, cero alucinaciones numéricas y 100 % reproducible en pruebas automatizadas.
2. **Modo LLM productivo (`gemini`, extensible a `claude` / `openai` / `vllm`):** cuando `GEMINI_API_KEY` está configurada (y `RECOLECTOR_LLM_PROVIDER` selecciona el proveedor), envía el `SYSTEM_PROMPT` + JSON de contexto + consulta del usuario con límite estricto de tokens de salida (`maxOutputTokens: 650`), timeout de red (`12 s`) y **fallback automático transparente** al motor determinista ante cualquier fallo de red, cuota externa o latencia anómala.

### 3.4. Guardrails micológicos y de Propiedad Intelectual (IP)
Se aplican en dos capas (entrada y salida):
- **Seguridad alimentaria (tolerancia cero):**
  - **Setas venenosas por su nombre** (`recolector/toxic.py`): respuesta fija, sin gastar consulta y sin Gemini. Dice que no se come y si puede matar o intoxicar, con el 112 y el teléfono de Toxicología. Si alguien ya la ha comido, sale la respuesta de urgencia.
  - **Recetas de una especie que cubrimos:** se contestan, pero empiezan siempre por identificar la seta.
  - Detección de intenciones de validación de consumo (*"¿puedo comerla?"*, *"¿es seguro comerla?"*, *"confirma que es comestible"*).
  - Refuerzo explícito: Recolector+ **nunca certifica aptitud para el consumo humano** y exige determinación presencial por un micólogo acreditado o asociación micológica.
  - Aviso obligatorio (`safety_notice`) adjunto en la respuesta estructurada de chat, informe diario y visión.
- **Blindaje de Propiedad Intelectual:**
  - Detección de preguntas que solicitan ecuaciones internas, pesos exactos de variables, hiperparámetros de entrenamiento, arquitectura concreta de redes o recetas de extracción de fuentes externas.
  - Respuesta segura: explica el enfoque ecológico/divulgativo de alto nivel bajo la marca **Boletáculo®** sin revelar parámetros ni arquitecturas replicables.
- **Cumplimiento legal en campo:**
  - Si un punto cae en `legal_zone == 0` (Parque Nacional / Reserva Integral / Hayedo de Montejo), antepone la advertencia de **recolección estrictamente prohibida**.

### 3.5. Estrategia de caché multi-nivel
| Capa de caché | Clave | TTL | Impacto en cuota y coste |
| :--- | :--- | :--- | :--- |
| Raster y evaluación Boletáculo® | `(especie, fecha, escenario, base_date)` | Memoria LRU (64 entradas) | Evita recalcular mallas numéricas |
| Resumen / Evolución +10d | `(comarca, especie, fecha, escenario)` | Memoria LRU (128 entradas) | Respuesta < 20 ms |
| **Informe Diario Recolector+** | `(comarca, fecha, especie, escenario)` | **6 h** (tiempo real) / **24 h** (climatología o simulación) | **No descuenta cuota dos veces** al mismo usuario y reduce un **65–85 %** las llamadas LLM en fines de semana pico |
| Respuestas a presets idénticos | `(comarca, fecha, especie, preset_id)` | **3 h** | Ahorro masivo en botones rápidos |

---

## 4. Integración de Boletáculo Vision v1.0

### 4.1. Métricas reales validadas (benchmark ciego $n = 586$, 11 clases ibéricas)
Según los informes persistidos en `data/validation/boletaculo_vision_v1_report.json` y `data/validation/boletaculo_vision_benchmark.json`:
- **Modelo entrenado (`dual-l2sp`, checkpoint `data/models/boletaculo_vision_v1.0.pt`):**
  - **Top-1 Accuracy:** `85,15 %` (`84,47 %` en reporte inicial de entrenamiento; `85,15 %` en benchmark unificado sobre $n=586$).
  - **Macro-F1:** `85,07 %`.
  - ***Boletus aereus* recall:** `91,14 %` (frente al `0,0 %` del modelo base zero-shot).
  - **Calibración:** Temperature Scaling aprendida $T = 0,9138$ + incertidumbre epistémica vía MC Dropout ($T = 20$ pasadas; AUROC de detección de error con $1 - p_{\max} = 0,8504$).
  - **Seguridad con post-hoc Safety Gate ($\tau_{\text{danger}} = 0,15$):**
    - Top-1 Accuracy: `84,64 %` | Macro-F1: `84,39 %`
    - **Rechazo de especies peligrosas/tóxicas/amargas:** **`99,44 %`** (solo 1 falso comestible sobre 178 muestras peligrosas en test ciego).
    - **Abstención selectiva ($\tau_{\text{abstain}} = 0,55$):** escala casos ambiguos para revisión experta.

### 4.2. Arquitectura de ejecución desacoplada (Web vs Runtime CV)
Para evitar cargar librerías pesadas de Deep Learning en el servidor web principal y escalar elásticamente en picos de otoño:
1. **Runtime con `torch` + `timm` + pesos (`boletaculo_vision_v1.0.pt`):** el backend carga el modelo en memoria (singleton lazy) y ejecuta inferencia real con MC Dropout + Safety Gate (`vision_backend: "boletaculo_vision_v1"`). En producción, esto corre en un **worker CV dedicado** (contenedor CPU/GPU escalado a cero en meses valle) invocado internamente por la API.
2. **Runtime principal ligero sin stack CV (`.venv-cv` separado):** `analyze_photo` comprueba disponibilidad mediante `importlib.util.find_spec` sin bloquear el arranque del servidor. Si no existe el runtime completo de inferencia neural, devuelve un payload estructurado y **100 % transparente** (`vision_backend: "pilot_preview_no_torch"`, `is_preview: true`) con los 3 candidatos orientativos, porcentaje de fiabilidad, flags de seguridad y aviso obligatorio, **sin inventar certeza ni romper el servidor**.

### 4.3. Fusión multimodal (Visión + Recolector+)
- **Acceso abierto (`open_reliability_preview`):** devuelve directamente la salida de Boletáculo Vision (especie + % de fiabilidad + alerta de toxicidad + disclaimer) sin coste de LLM ni bloqueo de pago.
- **Acceso experto (`unlimited_paid`):** combina el JSON de Boletáculo Vision con el contexto ecológico de `BoletusEngine` (altitud, bosque huésped, estación) para ofrecer una guía de comprobación morfológica en campo (poros, viraje de carne, retículo del pie, confusiones locales) dentro del chat Recolector+.

---

## 5. Telemetría de costes y presupuesto de tokens

### 5.1. Presupuesto de tokens por interacción (estimación de producción)

| Operación | System Prompt | Contexto Boletáculo® | Input usuario / historial | Total Input | Output medio | Total Tokens |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Chat puntual** (1 turno) | 520 | 450 | 80 | **1.050** | **350** | **1.400** |
| **Chat multi-turno** (con 3 turnos previos) | 520 | 450 | 480 | **1.450** | **380** | **1.830** |
| **Informe Diario Recolector+** (JSON + síntesis) | 560 | 620 | 60 | **1.240** | **560** | **1.800** |
| **Análisis experto post-foto** (Visión + chat) | 560 | 580 | 120 | **1.260** | **420** | **1.680** |

### 5.2. Coste marginal estimado por prompt (referencia para `@economics-lead`)

Tarifas de referencia API (EUR $\approx 0,92 \times \text{USD}$):
- **Modelo primario recomendado (calidad/coste):** *Gemini 2.5 Flash-Lite* (~$0,10/1M in, $0,40/1M out) $\rightarrow$ **0,00023 €/prompt de chat** y **0,00032 €/informe diario** (sin caché).
- **Modelo avanzado (Pro+ / razonamiento complejo):** *Gemini 2.5 Flash* (~$0,30/1M in, $2,50/1M out) $\rightarrow$ **0,00110 €/prompt de chat** y **0,00163 €/informe diario** (sin caché).
- **Con caché comarcal efectiva del 65 % en Informes Diarios:** el coste medio amortizado de un informe cae a **0,00011 €** (Flash-Lite) – **0,00057 €** (Flash).
- **Inferencia Boletáculo Vision v1.0 (sin LLM):** en worker CPU/GPU elástico (p. ej. L4/T4 o CPU ARM optimizada ONNX/INT8), coste marginal estimado de **0,00015 € – 0,00045 € por foto** (~2.200–6.500 fotos por euro de cómputo).

### 5.3. Campos de telemetría registrados por petición
Cada llamada a `/api/recolector/*` emite métricas estructuradas (sin almacenar PII ni coordenadas privadas):
- `request_id`, `timestamp_utc`, `endpoint` (`daily-brief` | `chat` | `vision`)
- `plan_tier`, `provider` (`boletaculo_pilot_engine` | `gemini-2.5-flash-lite` | `gemini-2.5-flash`)
- `cache_hit` (`bool`), `quota_deducted` (`0` | `1`)
- `input_tokens_est`, `output_tokens_est`, `estimated_cost_eur`
- `latency_ms`, `guardrail_flags` (`edibility_reminder` | `ip_shield` | `prohibited_zone` | `vision_safety_veto`)
