# Análisis de Estacionalidad, Estrés de Picos y Unit Economics a 36 Meses — Boletaria

> **Anterior a diciembre de 2026 y sustituido.** El plan vigente es [este PDF](../pdfs/Boletaria_06_Plan_de_Negocio.pdf). Aquí hay precios, clientes de empresa y costes que ya no valen.

> **Propósito:** Modelar cuantitativamente el riesgo central del negocio micológico en España —la hiperestacionalidad de demanda, el *churn* post-pico y los picos de tráfico de 48 horas— y calcular los *unit economics*, la necesidad real de caja (*runway*) y el *break-even* en 3 escenarios a 36 meses.  
> **Fuente única de verdad:** Todos los resultados numéricos proceden directamente de ejecutar `python3 docs/knowledge/economics/unit_economics_model.py` y se persisten en [`scenarios_summary.json`](./scenarios_summary.json).

---

## 1. Curva real de estacionalidad en España y micro-picos de 48 horas

### 1.1 Distribución mensual empírica vs. demanda digital nacional

El error más costoso del plan financiero anterior (`scripts/generate_business_plan.py`) era asumir crecimiento lineal mes a mes. Contrastando las **215 citas empíricas de *Boletus* en Madrid** del propio repositorio (`data/validation/gbif_boletus_madrid_all.json`) con la fenología nacional multiespecie (níscalo/Pirineo en septiembre, cola mediterránea/andaluza en diciembre, primavera *B. pinophilus*/*reticulatus* en mayo–junio y uso residual de planificación/cuaderno en valles), la demanda mensual en España sigue la curva siguiente:

| Mes | Citas GBIF Madrid (*Boletus*, n=215) | Peso demanda digital España (`SEASONAL_DEMAND_WEIGHTS`) | Tasa activación MAU sobre registrados | Fase estacional y comportamiento del usuario |
| :--- | :---: | :---: | :---: | :--- |
| **Ene** | 0,5 % | **1,8 %** | 7 % | Valle invernal; ola de bajas mensuales post-campaña |
| **Feb** | 0,0 % | **1,5 %** | 6 % | **Mínimo anual** (infraestructura debe bajar al suelo fijo) |
| **Mar** | 0,0 % | **2,2 %** | 9 % | Inicio colmenillas y consulta de lluvias tempranas |
| **Abr** | 0,0 % | **4,8 %** | 17 % | Lluvias primaverales, perrechicos y reactivación de alertas |
| **May** | 9,3 % | **8,5 %** | 28 % | **Pico secundario primavera** (*B. pinophilus*, *B. reticulatus*) |
| **Jun** | 20,9 % | **7,7 %** | 25 % | Cierre florada primavera / alta montaña (May–Jun = **16,2 %**) |
| **Jul** | 2,8 % | **2,5 %** | 9 % | Valle estival seco; caída de suscripciones mensuales |
| **Ago** | 0,9 % | **3,0 %** | 11 % | Tormentas tardías en Pirineo/norte; ventana *Early-Bird* anual |
| **Sep** | 5,6 % | **11,5 %** | 36 % | **Pre-temporada**: picos de búsqueda tras primeras lluvias otoñales |
| **Oct** | **33,5 %** | **27,5 %** | **62 %** | **PICO EXTREMO** (3,3x la media mensual; **18,3x** febrero) |
| **Nov** | **25,1 %** | **21,5 %** | **52 %** | **Segundo mes pico** (Oct+Nov = **49,0 %**; Sep–Nov = **60,5 %**) |
| **Dic** | 1,4 % | **7,5 %** | 22 % | Cola sur/mediterránea, regalos navideños y cliff de bajas mensuales |

**Implicaciones operativas:**
- **Concentración extrema:** Solo **octubre y noviembre concentran el 49,0 %** de las nuevas altas del año (y **septiembre–noviembre el 60,5 %**). En los 5 meses valle (**ene–mar + jul–ago**) solo ocurre el **11,0 %** de la demanda anual.
- **Amplitud de tráfico (pico vs. valle):** En el Año 3 del escenario Base, los usuarios activos mensuales (MAU) pasan de **3.788 en febrero** a **79.019 en octubre** (**factor 20,9x**).

### 1.2 Micro-picos de 48 horas (post-lluvia + viernes noche / sábado mañana)

Dentro de octubre, el tráfico tampoco es uniforme: responde a **eventos discretos de precipitación + choque térmico** con un desfase de 8–14 días y a un patrón semanal muy marcado:
- **Ventana crítica de 48 horas (viernes 18:00 a domingo 18:00):** Tras un frente de lluvias generalizadas en el Sistema Central, Sistema Ibérico y Pirineos, un único fin de semana pico concentra entre el **18 % y el 22 % del tráfico de todo el mes**.
- **Picos intrahorarios:**
  - *Viernes 19:00–23:00 (~35 % de la carga del fin de semana):* planificación en **Boletaria Studio**, descargas de mapas offline, consultas a **Recolector+** y tramitación de permisos QR.
  - *Sábado 06:30–11:30 (~40 % de la carga):* consultas rápidas de geovalla/coto y ráfagas de fotografías en campo hacia **Boletáculo Vision CV** (cuando el usuario recupera cobertura en pistas/puertos o en local).
  - *Domingo 08:00–15:00 (~25 % de la carga):* segunda oleada de salidas y registro de cestas/setales.
- **Concurrencia en el minuto pico:** ~**12 %** de los usuarios activos del fin de semana se conectan en la hora pico y ~**2,0 %** operan de forma estrictamente simultánea.

---

## 2. Churn estacional («alta en octubre, baja en noviembre») y palancas de mitigación

### 2.1 Cuantificación del problema del plan mensual

En suscripciones mensuales B2C de aficiones estacionales, el usuario racional contrata en octubre para planificar 2–3 salidas y cancela antes del siguiente cobro en noviembre o diciembre. En nuestro modelo (`get_monthly_churn`), con tasas de baja realistas (18 % en entrada de temporada, ~43 % en cierre jun/nov y **65 % en el *cliff* de dic/ene/jul** en el escenario Base):
- Un suscriptor **Pro Mensual (`7,99 €/mes` PVP -> `5,86 €/mes` netos)** vive en promedio solo **2,43 meses** (`2,18 meses` en Conservador).
- Su **LTV bruto** es de apenas **`13,63 €`** en Base (`12,25 €` en Conservador). Frente a un CAC blended de `12,00 €` (`17,00 €` en Conservador), el **LTV/CAC del plan mensual es `1,14x` en Base y `0,72x` en Conservador (destruye valor)**.
- Por el contrario, un suscriptor **Pro Anual (`39,00 €/año` PVP -> `28,61 €/año` netos)** con tasa de renovación interanual del `56 %` (vida media `2,27 años`) genera un **LTV de `60,74 €`** y un **LTV/CAC de `5,06x`** en Base, con **payback de caja inmediato en el Mes 0** (`28,61 € > 12,00 €` CAC).

### 2.2 Cuatro palancas concretas de pricing y producto para derrotar el churn estacional

1. **Anclaje de precio agresivo hacia el Pase Anual (o eliminación del mensual puro):**
   - **Recomendación v1 (óptima en equilibrio conversión/caja):** Subir Pro Mensual de `7,99 €` a **`8,99 €/mes`** (ancla disuasoria) y situar **Pro Anual en `44,90 €/año`** (igualando a Sporas.io `44,99 €/año`, con campaña *Early-Bird* en agosto–septiembre a `39,00 €/año`) y **Pro+ Anual en `99,00 €/año`**. Esto eleva el share anual del `78 %` al **`84 %`**, incrementa el ARPU B2C neto un **+17,9 %** (`31,08 € -> 36,63 €/año`), dispara el flujo de caja operativo Año 3 de `+13.369 €` a **`+70.733 €`** y reduce la necesidad máxima de caja en **`46.091 €`** (Seed recomendada pasa de `314 k €` a **`257 k €`**).
   - **Recomendación v2 (alternativa sin mensual):** Sustituir el plan mensual por un **Pase de Temporada de 90 días a `24,90 €`** (pago único que cubre exactamente sep–nov o abr–jun sin fugas de 1 solo mes) + **Anual Completo a `44,90 €`**. Eleva el ARR de salida Año 3 a **`548.291 €`** y el OCF Año 3 a **`+57.637 €`** (Seed recomendada **`270 k €`**).
2. **Cuaderno privado de setales con valor interanual (*switching cost*):** Los pines GPS cifrados, el historial meteorológico exacto de cada hallazgo y el ajuste bayesiano personal (`Boletáculo®`) acumulan valor de un otoño al siguiente. Si el usuario cancela, mantiene lectura de sus pines (para no generar rechazo ético), pero pierde el re-cálculo predictivo personalizado de sus setales para el otoño siguiente.
3. **Alertas pre-temporada (agosto–septiembre) y segunda campaña de primavera (abril–junio):** Enviar notificaciones push gratuitas de «primer frente de lluvias y caída térmica en tu sierra» 3 semanas antes de la fecha de renovación anual de octubre reactiva el valor percibido justo antes del cobro automático. Ampliar el motor a especies de primavera (*B. pinophilus*, *B. reticulatus*, colmenilla, perrechico) y níscalo extiende el uso activo a **6–7 meses/año**.
4. **Cobro anual anticipado como escudo financiero contra años de sequía:** En el test de estrés climático (**sequía otoñal en Año 2 con caída del -40 % de la demanda en sep–nov**, escenario realista tras las campañas irregulares de 2025–2026 documentadas en Montes de Soria), mantener un 78 % de base en cobro anual limita el impacto en la necesidad máxima de caja a solo **`+16.888 €`** (`-268.250 €` frente a `-251.362 €`). En cambio, si el mix anual cae al `45 %` con churn elevado (`stress_churn_alto`), el OCF del Año 3 se hunde hasta **`-82.649 €`** y la necesidad de financiación escala a **`409.000 €`**.

---

## 3. Estrés de costes variables en picos de octubre (5.000 / 20.000 / 50.000 activos en 48h)

### 3.1 Tarifas unitarias verificadas de APIs y cloud (diciembre 2026, 1 USD = 0,92 EUR)

| Componente | Proveedor / referencia verificada | Tarifa real de mercado | Coste unitario efectivo modelado en Boletaria |
| :--- | :--- | :--- | :--- |
| **LLM Recolector+ (router inteligente)** | 80 % Gemini 3.5 Flash-Lite (`$0,30/$2,50` por 1M tok) + 20 % Gemini 3.8 Flash (`$0,75/$3,75`) | 2,2 turnos agénticos, 2.500 tok entrada + 600 tok salida + 25 % overhead | **`0,0078 € / consulta`** *(frente a **`0,0540 €/consulta`** si se usa un modelo flagship `$3/$15` sin router)* |
| **Boletáculo Vision CV (server-side)** | Modal / RunPod GPU Serverless **NVIDIA L4** (`~$0,80/h = 0,736 €/h`, facturación por segundo, escala a cero) | ConvNeXt-Base (20 MC-Dropout passes batched + 35 % util. efectiva ~0,45 s GPU + upload/API) | **`0,0012 € / foto`** *(frente a `0,0022 €/foto` en AWS Fargate CPU y **`0,0001 €/foto`** en modelo cuantizado INT8 on-device)* |
| **Tiles de mapas y packs offline** | **Cloudflare R2** (`$0,00/GB` *egress*, `$0,36/1M` Class B reads) + **MapLibre GL** (open-source, `0 €`) | Frente a AWS CloudFront (`$0,085/GB = 0,0782 €/GB`) + Mapbox Mobile (`$4/1k MAU > 25k`) | **`0,0008 € / MAU`** en stack R2+MapLibre *(elimina la factura de tráfico de mapas offline)* |
| **Meteorología** | **Open-Meteo comercial** + AEMET OpenData / SAIH / SIAR (`0 €`, ingesta centralizada en caché cada 1–3 h) | Plan Standard `$29/mes` (`26,68 €`, 1M calls) -> Pro `$99/mes` (`91,08 €`, 5M calls) | Tarifa plana desacoplada del número de usuarios finales |
| **Compute API elástico** | AWS Fargate / Google Cloud Run (`$0,04048/vCPU-h`, escala a mínimo en meses valle) | Nota técnica: AWS Fargate **no soporta GPU**; la inferencia CV debe desacoplarse en GPU serverless (Modal/RunPod/Cloud Run GPU) | Escala linealmente con RPS en las 18 h pico del fin de semana |

### 3.2 Simulación de fin de semana pico (48 horas: Vie 18:00 – Dom 18:00)

Supuestos por usuario activo en 48 horas pico: `180` teselas/usuario, `18 %` descarga pack offline comarcal de `55 MB`, `1,8` fotos en Vision CV (incluye freemium), `0,55` consultas Recolector+ LLM (blended sobre todos los activos) y `38` peticiones API.

| Métrica / Partida (48 h pico octubre) | 5.000 activos | 20.000 activos | 50.000 activos |
| :--- | :---: | :---: | :---: |
| Usuarios en hora pico / concurrentes en minuto pico | 600 / 100 | 2.400 / 400 | 6.000 / 1.000 |
| Carga pico: API RPS / Vision fotos·min⁻¹ / LLM q·min⁻¹ | 6,3 / 21,0 / 6,4 | 25,3 / 84,0 / 25,7 | 63,3 / 210,0 / 64,2 |
| Volumen total 48h: Fotos CV / Consultas LLM / Egress GB | 9.000 / 2.750 / 81,0 GB | 36.000 / 11.000 / 324,0 GB | 90.000 / 27.500 / 810,0 GB |
| **Arquitectura Elástica Optimizada (Recomendada):** | | | |
| — Compute API autoscale (Fargate / Cloud Run) | 6,00 € | 7,63 € | 13,90 € |
| — Tiles y packs offline (Cloudflare R2 `$0` egress + MapLibre) | 1,10 € | 1,99 € | 3,78 € |
| — Boletáculo Vision CV (GPU NVIDIA L4 serverless) | 10,80 € | 43,20 € | 108,00 € |
| — Recolector+ LLM (Router Flash-Lite / Flash) | 21,45 € | 85,80 € | 214,50 € |
| — Base de datos Serverless + Meteo (prorrata 48h) | 9,00 € | 16,50 € | 31,50 € |
| **TOTAL 48h — Arquitectura Elástica Optimizada** | **48,34 €** | **155,12 €** | **371,68 €** |
| **Coste por usuario activo en fin de semana pico** | **0,0097 €/usr** | **0,0078 €/usr** | **0,0074 €/usr** |
| **TOTAL 48h — Arquitectura Ingenua (CloudFront + Mapbox + GPU 24/7 + LLM Flagship)** | **236,89 €** | **770,11 €** | **1.981,51 €** |
| **Ahorro en el fin de semana pico (Optimizada vs. Ingenua)** | **-79,6 %** | **-79,9 %** | **-81,2 %** |
| **Coste infra anualizado: Elástica vs. Provisionada fija al pico** | **3.318 € vs. 14.254 € (-76,7 %)** | **5.080 € vs. 23.512 € (-78,4 %)** | **8.653 € vs. 51.285 € (-83,1 %)** |

**Conclusiones de ingeniería económica:**
1. **Con arquitectura elástica, un pico masivo de 50.000 usuarios activos en 48 horas cuesta solo `371,68 €` (`0,0074 €/usuario`).** El principal generador de coste variable no son las teselas (gracias a R2 sin *egress*) ni la GPU serverless (`108 €`), sino las llamadas al LLM (`214,50 €`, el 57,7 % del pico).
2. **El peligro letal está en el sobredimensionamiento fijo y los LLMs sin router:** Mantener nodos GPU `g5.xlarge` dedicados 24/7 para soportar los 10 fines de semana pico del año y pagar CloudFront/Mapbox elevaría la factura anual a **`51.285 €/año`** frente a **`8.653 €/año`** con autoscaling elástico (un **83,1 % de ahorro**). Y usar un LLM flagship sin cuotas en Pro+ (`200 consultas × 0,054 € = 10,80 €/mes`) destruiría el margen de Pro+ (`10,99 €/mes` neto).

---

## 4. Evaluación económica de Boletáculo Vision CV: ¿Freemium básico o 100 % de pago?

Evaluamos la decisión de producto de abrir en el plan **Explorer (gratis)** una detección básica de especie + porcentaje de fiabilidad + semáforo de seguridad tóxicas (con límite de **5 fotos/mes**, sin LLM conversacional ni calibración de setales) frente a mantenerlo 100 % bloqueado como en `web/negocio.html`.

**Escala de referencia (`evaluate_freemium_vision`):** `60.000` nuevos registros anuales (horizonte Año 2–3 Base), media de `4,5` fotos/usuario/año en el nivel gratuito (`270.000` escaneos gratis/año), LTV B2C blended `61,67 €` y CAC base `12,00 €`.

| Opción de diseño de Vision CV | Conversión a pago | Nuevos pagos/año | Escaneos gratis/año | Coste marginal CV/año | CAC efectivo | Contribución neta (LTV − CAC − CV) | Incremental vs. Bloqueado | ROI sobre coste CV |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **A. 100 % bloqueado en pago** *(plan actual `negocio.html`)* | 6,0 % | 3.600 | 0 | **0,00 €** | 12,00 € | 178.812 € | — | — |
| **B1. Freemium básico (5 fotos/mes) en GPU L4 serverless** *(Recomendada fase 1)* | **7,8 %** | **4.680** | 270.000 | **324,00 €** | **10,20 €** | **240.556 €** | **+61.744 €** | **190,6x** |
| **B2. Freemium básico cuantizado on-device (INT8 CoreML/ONNX)** *(Recomendada fase 2)* | **7,8 %** | **4.680** | 270.000 | **27,00 €** | **10,20 €** | **240.853 €** | **+62.041 €** | **2.297,8x** |
| **C. Anti-patrón: Vision + Recolector+ LLM ilimitados gratis** | 4,2 % | 2.520 | 1.134.000 | **10.206,00 €** | 9,84 € | 120.406 € | **-58.406 €** | **-5,7x** |

**Recomendación tajante y condición bloqueante de seguridad:**
- **Económicamente es una decisión indiscutible (Opción B1 -> B2):** El coste marginal de abrir Vision básico con cuota (5 fotos/mes) es ridículo (`324 €/año` en GPU L4 serverless; `27 €/año` tras cuantizar el modelo a INT8 en el propio móvil), mientras que el incremento de conversión (+1,8 pp por *paywall* contextual en el campo al querer guardar el pin privado o superar las 5 fotos) y la caída de CAC (-15 % por viralidad orgánica) aportan **`+61.744 €` a `+62.041 €` de valor neto anual** (**ROI > 190x**).
- **Qué NO abrir nunca gratis (Opción C):** Jamás incluir llamadas ilimitadas a **Recolector+ LLM** ni la calibración del setal privado en Explorer: canibaliza la conversión (-1,8 pp) y multiplica el coste marginal por 31x (`10.206 €/año`).
- **PRERREQUISITO LEGAL Y TÉCNICO OBLIGATORIO:** Según `data/validation/boletaculo_vision_v1_report.json`, `Boletáculo Vision v1.0` tiene actualmente un rechazo de tóxicas del **98,88 %** (2 falsos comestibles sobre 178 muestras peligrosas; `safety_gate_passed = false`). **No debe lanzarse el nivel freemium abierto hasta superar el 100 % en el *safety gate*** (mediante calibración de temperaturas, abstención conservadora y detección *Out-of-Distribution*) y disponer de **póliza de Responsabilidad Civil profesional** y *disclaimer* bloqueante en pantalla.

---

## 5. Unit Economics completos y proyecciones a 36 meses (3 escenarios)

### 5.1 Ingreso neto unitario por plan (España: IVA 21 % + comisión blended 11,25 %)

Asumiendo `70 %` de suscripciones B2C vía App Store / Google Play (*Small Business Program* `15 %`) y `30 %` vía web directa Stripe (`2,5 %`) -> comisión blended **`11,25 %`**. En B2B los precios se facturan ex-IVA con comisión Stripe/SEPA `1,5 %`.

| Plan (precios actuales `negocio.html`) | PVP publicado | Base ex-IVA (21 %) | Ingreso neto Boletaria | Equiv. mensual neto | Margen bruto unitario (Base) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Pro Mensual** | 7,99 €/mes | 6,60 €/mes | **5,86 €/mes** | 5,86 €/mes | **95,9 %** *(COGS 0,24 €/mes)* |
| **Pro Anual (Pase Temporada)** | 39,00 €/año | 32,23 €/año | **28,61 €/año** | **2,38 €/mes** | **93,4 %** *(COGS 1,88 €/año)* |
| **Pro+ Mensual** | 14,99 €/mes | 12,39 €/mes | **10,99 €/mes** | 10,99 €/mes | **94,7 %** *(COGS 0,58 €/mes)* |
| **Pro+ Anual** | 89,00 €/año | 73,55 €/año | **65,28 €/año** | **5,44 €/mes** | **93,0 %** *(COGS 4,59 €/año)* |
| **B2B Hostelería / Turismo Rural** | 390 €/año *(ex-IVA)* | 390,00 €/año | **384,15 €/año** | 32,01 €/mes | **95,8 %** *(blended B2B)* |
| **B2B Cotos / Ayuntamientos** | 1.800 €/año *(ex-IVA)* | 1.800,00 €/año | **1.773,00 €/año** | 147,75 €/mes | **95,8 %** *(blended B2B)* |

### 5.2 Comparativa de Unit Economics por escenario

| Métrica de Unit Economics | Conservador | Base | Optimista |
| :--- | :---: | :---: | :---: |
| **Share de nuevos B2C en Pase Anual** | 58 % | 78 % | 85 % |
| **Share de Pro+ sobre B2C de pago** | 12 % | 18 % | 24 % |
| **Tasa de renovación anual (M+12)** | 42 % *(vida 1,72 años)* | 56 % *(vida 2,27 años)* | 65 % *(vida 2,86 años)* |
| **Vida media suscriptor mensual (estacional)** | **2,18 meses** | **2,43 meses** | **2,84 meses** |
| **ARPU B2C anualizado neto (blended)** | **25,07 €/año** *(2,09 €/mes)* | **31,08 €/año** *(2,59 €/mes)* | **34,81 €/año** *(2,90 €/mes)* |
| **Margen bruto unitario blended B2C** | 94,4 % | 93,9 % | 93,7 % |
| **LTV — Pro Mensual** | **12,25 €** | **13,63 €** | **15,94 €** |
| **LTV — Pro Anual** | **46,08 €** | **60,74 €** | **76,36 €** |
| **LTV — Pro+ Anual** | 104,64 € | 137,93 € | 173,40 € |
| **LTV — Blended B2C** | **36,47 €** | **61,67 €** | **87,58 €** |
| **CAC blended B2C / CAC B2B** | 17,00 € / 140,00 € | 12,00 € / 120,00 € | 9,00 € / 100,00 € |
| **Ratio LTV / CAC — Pro Mensual** | **0,72x** *(negativo)* | **1,14x** *(crítico)* | **1,77x** *(débil)* |
| **Ratio LTV / CAC — Pro Anual** | **2,71x** | **5,06x** | **8,48x** |
| **Ratio LTV / CAC — Blended B2C** | **2,15x** | **5,14x** | **9,73x** |
| **Ratio LTV / CAC — Blended B2B** | 16,17x | 18,87x | 22,64x |
| **Payback CAC B2C (devengado / caja Mes 0)** | 8,6 meses / Mes 0 (`21,86 €`) | **4,9 meses / Mes 0 (`28,95 €`)** | 3,3 meses / Mes 0 (`32,86 €`) |
| **Break-even suscriptores B2C (solo infra fija)** | 127 subs | **103 subs** | 93 subs |
| **Break-even suscriptores B2C (OpEx A2 / A3 solo-B2C)** | 5.833 / 7.862 subs | **6.376 / 9.256 subs** | 7.729 / 11.777 subs |

### 5.3 Proyección financiera anualizada a 36 meses (Conservador, Base, Optimista)

| Escenario y Año | Registrados acum. | MAU Pico Oct / Valle Feb | Pago B2C (Dic) + B2B | Ingresos Devengados | Caja Cobrada (*Cash-In*) | ARR Salida (Dic) | COGS (% Margen Bruto) | CAC + OpEx Fijo | EBITDA | Flujo Caja Operativo (OCF) | Caja Acumulada (Dic) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **CONSERVADOR A1** | 8.000 | 3.522 / 16 | 264 + 5 | 5.384 € | 10.270 € | 12.103 € | 3.673 € (31,8 %) | 7.500 + 84.000 € | -89.790 € | -84.903 € | -84.903 € |
| **CONSERVADOR A2** | 30.000 | 14.644 / 524 | 898 + 22 | 33.704 € | 45.652 € | 53.209 € | 6.046 € (82,1 %) | 22.950 + 138.000 € | -133.292 € | -121.344 € | -206.247 € |
| **CONSERVADOR A3** | 75.000 | 38.409 / 1.889 | 2.121 + 55 | 95.161 € | 118.383 € | 131.677 € | 11.473 € (87,9 %) | 50.520 + 186.000 € | -152.832 € | -129.610 € | **-335.857 €** |
| **BASE A1** | 15.000 | 6.603 / 30 | 811 + 12 | 15.779 € | 32.866 € | 38.256 € | 4.448 € (71,8 %) | 13.140 + 102.000 € | -103.809 € | -86.722 € | -86.722 € |
| **BASE A2** | 60.000 | 29.109 / 989 | 3.232 + 55 | 101.765 € | 153.393 € | 171.123 € | 10.276 € (89,9 %) | 45.660 + 186.000 € | -140.171 € | -88.543 € | -175.265 € |
| **BASE A3** | **155.000** | **79.019 / 3.788** | **8.191 + 145** | **305.099 €** | **411.383 €** | **445.967 €** | **23.734 € (92,2 %)** | **104.280 + 270.000 €** | **-92.915 €** | **+13.369 €** | **-161.896 €** |
| **OPTIMISTA A1** | 25.000 | 11.005 / 50 | 1.745 + 25 | 37.306 € | 76.874 € | 88.587 € | 5.698 € (84,7 %) | 20.050 + 132.000 € | -120.442 € | -80.874 € | -80.874 € |
| **OPTIMISTA A2** | 105.000 | 50.716 / 1.658 | 7.378 + 110 | 232.225 € | 361.226 € | 396.731 € | 17.250 € (92,6 %) | 71.860 + 252.000 € | -108.885 € | **+20.116 €** | -60.758 € |
| **OPTIMISTA A3** | **290.000** | **146.537 / 6.666** | **20.318 + 280** | **723.709 €** | **1.021.326 €** | **1.091.378 €** | **45.866 € (93,7 %)** | **175.175 + 384.000 €** | **+118.667 €** | **+416.285 €** | **+355.527 €** |

### 5.4 Hitos de equilibrio y necesidad mínima de caja (*runway*)

| Hito / Indicador de Caja | Conservador | Base (Precios actuales) | Optimista |
| :--- | :---: | :---: | :---: |
| **Break-even infraestructura (mes)** | M5 (May A1) | **M3 (Mar A1)** | M2 (Feb A1) |
| **Primer mes con Flujo de Caja positivo** | No en 36 m | **M22 (Oct A2)** | M10 (Oct A1) |
| **Primer mes con EBITDA positivo** | No en 36 m | **M36 (Dic A3)** | M24 (Dic A2) |
| **Break-even EBITDA sostenido (últimos 12 meses ≥ 0)** | No en 36 m | A principios A4 *(tras cosecha M34–M35)* | **M32 (Ago A3)** |
| **Caja acumulada mínima (*valle de la muerte*)** | **-335.857 €** *(M36 Dic A3)* | **-251.362 €** *(M32 Ago A3)* | **-154.504 €** *(M20 Ago A2)* |
| **Ronda Pre-Seed / Seed recomendada (+25 % colchón)** | **420.000 €** *(exige recorte OpEx o pivot)* | **314.000 €** *(baja a **257.000 €** con pricing v1)* | **193.000 €** |
| **Caja acumulada al cierre del Mes 36** | -335.857 € | -161.896 € *(OCF A3 ya positivo: +13.369 €)* | **+355.527 €** |

### 5.5 Dinámica de tesorería mes a mes: el efecto «valle de agosto y cosecha de otoño» (Base Año 3)

La tabla mensual del Año 3 Base explica por qué el punto mínimo de caja ocurre exactamente en **agosto (M32: `-251.362 €`)** y cómo los 90 días de septiembre a noviembre transforman la tesorería:

| Mes (Año 3 Base) | MAU | Pago B2C activos | Ingreso Devengado | Caja Cobrada (% anual) | COGS elástico | CAC | EBITDA | Flujo Caja Mes | Caja Acumulada |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **M25 (Ene)** | 4.320 | 3.235 | 13.963 € | 9.677 € (2,4 %) | 715 € | 1.995 € | -11.247 € | -15.533 € | -190.798 € |
| **M26 (Feb)** | 3.788 | 3.297 | 14.168 € | 8.850 € (2,2 %) | **705 €** | 1.687 € | -10.724 € | -16.042 € | -206.840 € |
| **M27 (Mar)** | 5.870 | 3.407 | 15.132 € | 11.428 € (2,8 %) | 785 € | 2.405 € | -10.558 € | -14.262 € | -221.101 € |
| **M28 (Abr)** | 11.863 | 3.683 | 17.831 € | 20.591 € (5,0 %) | 1.038 € | 5.069 € | -10.776 € | -8.016 € | -229.117 € |
| **M29 (May)** | 21.801 | 4.206 | 22.218 € | 33.944 € (8,3 %) | 1.574 € | 8.861 € | -10.717 € | +1.010 € | -228.107 € |
| **M30 (Jun)** | 21.294 | 4.591 | 23.363 € | 31.827 € (7,7 %) | 1.581 € | 8.041 € | -8.759 € | -295 € | -228.402 € |
| **M31 (Jul)** | 7.880 | 4.571 | 20.208 € | 14.065 € (3,4 %) | 976 € | 2.712 € | -5.980 € | -12.123 € | -240.525 € |
| **M32 (Ago)** | 9.944 | 4.711 | 21.138 € | 15.950 € (3,9 %) | 1.062 € | 3.224 € | -5.649 € | -10.837 € | **-251.362 €** |
| **M33 (Sep)** | 36.477 | 5.427 | 28.952 € | 45.478 € (11,1 %) | 2.356 € | 11.935 € | -7.839 € | **+8.686 €** | -242.675 € |
| **M34 (Oct)** | **79.019** | 7.143 | 45.072 € | **101.656 € (24,7 %)** | **5.469 €** | 28.332 € | -11.228 € | **+45.355 €** | -197.320 € |
| **M35 (Nov)** | 76.895 | 8.215 | 45.891 € | **83.038 € (20,2 %)** | 5.038 € | 22.183 € | -3.830 € | **+33.316 €** | -164.004 € |
| **M36 (Dic)** | 34.100 | 8.191 | 37.164 € | 34.879 € (8,5 %) | 2.435 € | 7.836 € | **+4.393 €** | **+2.108 €** | **-161.896 €** |

> **Regla de oro de tesorería para Boletaria:** Nunca ampliar estructura fija de personal en noviembre «engañados» por la caja pico de octubre (`+45.355 €` en un mes). La caja cosechada en septiembre–noviembre (`56,0 %` del cobro anual total) debe reservarse como **fondo de maniobra estacional** para financiar los 8 meses de enero a agosto del año siguiente.

---

## 6. Análisis de sensibilidad: pricing, churn estacional y sequía climática (sobre Base)

| Variante simulada sobre Escenario Base | ARPU B2C neto/año | LTV/CAC B2C | Ingresos A3 (dev.) | Caja A3 (*Cash-In*) | ARR Salida Dic A3 | EBITDA A3 | OCF A3 | Caja Mínima | Seed rec. (+25 %) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Base (precios actuales: 7,99 €/m · 39 €/a)** | 31,08 € | 5,14x | 305.099 € | 411.383 € | 445.967 € | -92.915 € | +13.369 € | -251.362 € | 314.000 € |
| **Pricing recomendado v1 (8,99 €/m · 44,90 €/a; Pro+ 99 €/a; 84 % anual)** | **36,63 €** | **6,24x** | **338.833 €** | **469.121 €** | **502.012 €** | **-59.555 €** | **+70.733 €** | **-205.271 €** | **257.000 €** |
| **Pricing recomendado v2 (Pase 90d 24,90 € + Anual 44,90 €, sin mensual)** | **34,75 €** | **5,86x** | **340.048 €** | **455.579 €** | **548.291 €** | **-57.894 €** | **+57.637 €** | **-216.161 €** | **270.000 €** |
| **Retención optimizada (85 % anual, renovación 68 %)** | 32,39 € | **7,47x** | 320.943 € | 445.036 € | 476.626 € | -77.827 € | +46.266 € | -229.868 € | 287.000 € |
| **Shock sequía otoñal Año 2 (-40 % demanda Sep–Nov)** | 31,08 € | 5,14x | 284.235 € | 398.239 € | 433.098 € | -111.904 € | +2.100 € | -268.250 € | 335.000 € |
| **Estrés churn alto (45 % anual, ren. 40 %, cliff Dic-Ene 78 %)** | **23,96 €** | **2,70x** | **257.077 €** | **312.998 €** | **344.860 €** | **-138.570 €** | **-82.649 €** | **-326.817 €** | **409.000 €** |

---

## 7. Recomendaciones ejecutivas priorizadas

1. **Ajustar la arquitectura de precios antes del lanzamiento masivo:** Adoptar **Pricing v1** (`Pro 8,99 €/mes` o **`44,90 €/año`** con *Early-Bird* `39 €` en agosto–septiembre; `Pro+ 16,99 €/mes` o **`99 €/año`**) o **Pricing v2** (eliminar el mensual puro en favor de un **Pase Temporada 90d a `24,90 €`** + **Anual `44,90 €`**). Solo esta medida reduce la necesidad de financiación en **`46 k €`** y multiplica por **5,3x** el flujo de caja operativo del Año 3.
2. **Desplegar stack 100 % elástico antes del primer octubre con > 5.000 activos:** Cloudflare R2 (`$0` egress) + MapLibre + GPU NVIDIA L4 serverless + router LLM Flash-Lite/Flash. Mantiene el coste de un fin de semana pico de 50.000 usuarios en **`371,68 €`** y ahorra **`83,1 %`** en costes anuales de infraestructura.
3. **Abrir Boletáculo Vision básico en Explorer (5 fotos/mes) SOLO tras certificar el 100 % del safety gate:** Aporta **`+61.744 €` netos/año** por `324 €` de cómputo (ROI `190,6x`), pero está estrictamente condicionado a cerrar los 2 falsos comestibles detectados en `v1.0` (`98,88 %`) y suscribir seguro de RC.
4. **Reordenar el roadmap B2B:** Priorizar en Año 1–2 el **SaaS para cotos/ayuntamientos (`1.800 €/año`)** y **turismo rural/guías (`390 €/año`)** —sin riesgo sanitario y con ingresos anuales estables— y posponer el marketplace *escrow* a Año 2–3 trabajando exclusivamente con comercializadores autorizados bajo el **Real Decreto 30/2009**.
5. **Reproducibilidad y gobernanza:** Ejecutar `python3 docs/knowledge/economics/unit_economics_model.py` tras cualquier cambio de tarifas, CAC u OpEx para actualizar automáticamente `scenarios_summary.json` antes de publicar cualquier cifra en `web/negocio.html` o dossiers de inversores.
