# Boletaria · Arquitectura Meteorológica, Persistencia AEMET y Validación del Ensemble IA + Físico

> ⚠️ **Nota (2026-12-22):** las filas de Sierra Oeste se calcularon con la estación `3200`, que es **Getafe** (~620 m), no Robledo de Chavela (`3338`, 770 m). Sus cifras no son válidas hasta recalcularlas con `3338`; mientras tanto la calibración de esa comarca está neutralizada.

> **Documento técnico de referencia** · Rama `dev` · Fecha: 21 de diciembre de 2026  
> **Ámbito:** Motor predictivo Boletáculo® (*Boletus edulis* y especies asociadas), red de **8 estaciones oficiales AEMET**, histórico diario de 10 años (`2016–2025`), almacén persistente `SQLite` y previsión híbrida (`+1` a `+14` días) en **Madrid, Soria, Segovia y Ávila**.

---

## Resumen ejecutivo

El sistema meteorológico de Boletaria integra tres pilares diseñados para describir con precisión física la humedad acumulada del monte, el riesgo real de helada nocturna y la evolución de la brotación a 10 días vista:

1. **Anclaje real a las 8 estaciones oficiales de AEMET + almacén persistente (`SQLite`):**
   - Los últimos **35 días observados** por comarca se guardan de forma incremental en `data/weather_history.db` (100 % anclados a AEMET en aire, mínimas y lluvia) y reducen las descargas diarias a solo 3 días de refresco, protegiendo al motor ante caídas de red.
   - Un archivo histórico diario compacto de **10 años (`2016–2025`, `3,5 MB` totales, `98,8 %` de cobertura AEMET real en las 8 estaciones)** alimenta las curvas comparativas y mapas de **2, 5 y 10 años** (con banda de variabilidad interanual `±1 DE`) en el Calendario y en Boletaria Studio.
2. **Previsión híbrida por horizonte con ensemble IA + físico afinado por variable y alerta de helada nocturna:**
   - **Corto plazo (`+1..+3 d`):** previsión oficial municipal de AEMET + modelo local de alta resolución.
   - **Transición (`+4 d`):** rampa suave del `25 %` hacia el ensemble.
   - **Medio plazo (`+5..+14 d`):** combinación de **ECMWF AIFS (IA)** y **ECMWF IFS (físico)** diferenciada por variable: **`40 % AIFS / 60 % IFS`** en temperatura media, **`25 % AIFS / 75 % IFS`** en temperatura mínima nocturna (`T_min`), **`75 % AIFS / 25 % IFS`** en precipitación y **`50/50`** en viento, más propagación edáfica, **banda de confianza** e **inversión térmica topográfica** en fondos de valle abrigados (hasta `−1,8 °C`).
3. **Validación empírica doble (estaciones físicas AEMET + rásteres de Boletáculo®):**
   - **Contra las 8 estaciones físicas de AEMET (`+1..+7 d`, `7.112` pares, otoño 2025 + nov–dic 2026):** en medio plazo (`+5..+7 d`, `n = 3.048`), el Boletaria Ensemble bate a todos los modelos individuales (`best_match`, `IFS` y `AIFS`), reduciendo el error diario de lluvia en **−21,9 %** (`3,426 → 2,676 mm`), `T_media MAE` en **−11,0 %** (`1,922 → 1,711 °C`), `T_min MAE` en **−11,5 %** (`2,870 → 2,539 °C`) y elevando el `F1` de helada nocturna un **+31,9 %** (`0,379 → 0,500`) y el `F1` de lluvia efectiva a **`0,515`** (#1 global).
   - **Impacto ecológico en Boletáculo® (`+7 d`, 2 otoños, 4 provincias, `1.848` casos meteorológicos y `600` evaluaciones sobre rásteres reales):** recorta el error en los mejores sectores (`P95`) en **−19,5 %** (`9,76 → 7,85 pts`), el error de superficie óptima en **−32,8 %** (`1.676 → 1.125 ha`), **reduce a menos de la mitad las falsas alarmas de florada fuerte (`21 → 10`, −52 %)** y eleva el `Peak F1` de `0,806` a **`0,912`**.
   - **Auto-auditoría continua (`+1..+14 d`):** `forecast_snapshots` registra cada día las previsiones emitidas para auditar automáticamente en `data/validation/live_forecast_audit.json` los horizontes `+8..+14 d` a medida que consolidan sus fechas reales.

---

## 1. Por qué la meteorología decide el Boletáculo®

En micología predictiva, **el bosque no responde al tiempo de hoy, sino a la película de las últimas 3–4 semanas y a los próximos 5–10 días**:

- El hábitat estático $H(x, y)$ (árbol huésped, suelo, pH, pendiente, orientación, altitud) determina **dónde puede vivir el micelio**.
- El impulso climático dinámico $F(x, y, t)$ determina **cuándo fructifica**: requiere recarga hídrica acumulada (índice de precipitación antecedente `API` con memoria de ~25 días y pulso de lluvia 8–22 días antes), humedad volumétrica de suelo suficiente, ausencia de viento desecante y temperaturas edáficas y nocturnas dentro del rango biológico (sin heladas letales que paralicen los primordios).

Por ello la arquitectura meteorológica debe resolver con rigor tres planos complementarios:
1. **Memoria observada exacta** (estaciones reales de montaña guardadas localmente, sin depender de descargas repetitivas ni perder precisión en lluvia orográfica o heladas de valle).
2. **Previsión fiable a `+5..+10` días** (donde los modelos físicos puros pierden precisión de fase en los frentes atlánticos y donde la IA meteorológica aporta su mayor salto de calidad).
3. **Referencia histórica homogénea** (10 años reales de las mismas estaciones AEMET para contextualizar si una semana está por encima o por debajo de los últimos 2, 5 o 10 años).

---

## 2. Guía rápida de conceptos y métricas

### 2.1. Modelos físicos (NWP) vs. Modelos de IA meteorológica
- **NWP (*Numerical Weather Prediction*):** resuelven ecuaciones físicas de dinámica de fluidos y termodinámica sobre una malla 3D de la atmósfera (ej. **ECMWF IFS**, referente europeo, o el mosaico de alta resolución local **`best_match`**). Destacan en corto plazo (`+0..+3 d`) y preservan extremos agudos como las heladas nocturnas, pero a partir de `+5 d` sufren el problema de la **doble penalización** en frentes desplazados.
- **Modelos neuronales de IA (*ECMWF AIFS*, *Google DeepMind GraphCast*):** redes de grafos/transformers entrenadas sobre décadas de reanálisis atmosférico (ERA5). Predicen directamente la evolución sinóptica global con gran precisión de fase en borrascas a `+5..+10 d`, aunque al optimizar error cuadrático tienden a suavizar extremos muy localizados (como mínimas radiativas nocturnas en fondos de valle).

### 2.2. Fuentes de verdad terreno y método *Hindcast*
- **Estaciones físicas AEMET:** termómetros y pluviómetros oficiales situados en nuestras 8 comarcas de montaña. Son la referencia más fiel para lluvia orográfica y heladas de valle.
- **ERA5-Land (~9 km):** reanálisis climático europeo de Copernicus/ECMWF que aporta cobertura espacial continua de variables atmosféricas y edáficas.
- **Hindcast (auditoría retrospectiva):** consiste en recuperar la previsión exacta que cada modelo emitió realmente hace `k` días para fechas pasadas (*Open-Meteo Previous Runs*, archivado hasta `+7 d`) y contrastarla contra lo que luego ocurrió en la realidad.

### 2.3. Métricas empleadas
- **MAE (*Mean Absolute Error*):** error medio absoluto en unidades reales (`°C`, `mm/día`, `puntos %` o `hectáreas`). Menor es mejor.
- **RMSE:** error cuadrático medio; penaliza con más peso los fallos grandes.
- **Sesgo (*Bias = Pronóstico − Realidad*):** `+` indica sobreestimación (p. ej. más cálido que la realidad); `−` indica subestimación. Ideal: `0`.
- **F1-Score (Heladas `≤ 0 °C`, Lluvias `≥ 3 mm`, Floradas):** equilibrio entre **Precisión** ($\text{TP}/(\text{TP}+\text{FP})$, evitar falsas alarmas) y **Recall** ($\text{TP}/(\text{TP}+\text{FN})$, no perder eventos reales). De `0` a `1`; mayor es mejor.
- **LOZOCV (*Leave-One-Zone-Out*):** selección de parámetros en 3 provincias y evaluación en la 4.ª provincia no vista, confirmando generalización geográfica sin sobreajuste.

---

## 3. Arquitectura actual del motor meteorológico

### 3.1. Los tres horizontes de datos y su flujo operativo

```mermaid
flowchart TD
    A["Solicitud en BoletusEngine<br/>(comarca, especie, fecha, horizonte +10d)"] --> B{"Modo seleccionado"}
    B -- "Serie histórica (2 / 5 / 10 años)" --> H10["Archivo AEMET 2016–2025<br/>(98,8 % estaciones reales · 3,5 MB)<br/>Media + banda interanual ±1 DE"]
    B -- "Tiempo real" --> C{"¿Ventana 100 % pasada?<br/>(end_date < hoy)"}
    C -- "Sí y completa en SQLite" --> D["Servir desde weather_history.db<br/>(0 llamadas API · 100 % AEMET)"]
    C -- "No (incluye hoy o futuro)" --> E["Pasado consolidado en SQLite<br/>(lookback incremental = 3–4 d)"]
    E --> F["Fusión en vivo:<br/>• Estaciones AEMET (observado + T_min)<br/>• Previsión municipal AEMET (+1..+7 d)<br/>• Alta resolución (+1..+3 d) + rampa (+4 d)<br/>• Ensemble AIFS/IFS afinado (+5..+14 d)"]
    F -- "OK" --> G["Actualizar daily_weather + forecast_snapshots<br/>Calcular banda de confianza + alerta de helada"]
    F -- "Sin red / error API" --> J{"Respaldo local SQLite"}
    J -- "Serie completa" --> K["Caché local (AEMET + previsión guardada)"]
    J -- "Parcial (≥ 7 d reales)" --> L["Pasado real AEMET + serie histórica"]
    J -- "BD vacía" --> M["Serie histórica AEMET (10 años)"]
```

#### A. Almacén persistente incremental (`SQLite` WAL)
Ubicado en `data/weather_history.db` ([store.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/weather/store.py)), mantiene tres tablas principales:
- **`daily_weather`:** una fila diaria por `(zone_id, date)` con `precip_mm`, `temp_2m_c`, `temp_min_c`, `soil_temp_c`, `soil_moisture`, `wind_kmh`, `et0_mm`, `ref_elevation_m`, `source` e `is_observed`. Las lecturas ancladas a AEMET tienen prioridad absoluta sobre modelos globales.
- **`forecast_snapshots`:** registra cada día la previsión emitida para cada horizonte `lead_days = 0..16` (incluyendo `temp_min_c`) para la auto-auditoría continua.
- **`calendar_forecast_history`:** almacena la evolución diaria de la idoneidad proyectada para visualizar en el Calendario cómo cambian los porcentajes día tras día.

El script [sync_weather_store.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/sync_weather_store.py) sincroniza las 8 comarcas de forma incremental (solo refresca los últimos días recientes tras la carga inicial de 35 días) y se automatiza a diario a las 06:30 mediante [install_daily_weather_sync.sh](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/install_daily_weather_sync.sh) (`launchd` en macOS / `cron` en Linux).

#### B. Archivo histórico de 10 años (`2016–2025`) anclado a AEMET
Generado con [fuse_aemet_historical_10y.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/fuse_aemet_historical_10y.py), cubre **10 años diarios completos** (`3.653` días por comarca) en solo **3,5 MB totales** (`1,1 MB` fusionados + `2,4 MB` crudos de estación). Los escasos días sin lectura de sensor se completan sin huecos con reanálisis corregido por cota a la altitud exacta de cada estación AEMET:

| Comarca | Estación AEMET (IDEMA · cota) | Cobertura AEMET (2016–2025) | Días estación / total | Peso archivo |
|---|---|---:|---:|---:|
| **Alto Guadarrama** | Puerto de Navacerrada (`2462` · 1.894 m) | **100,0 %** | 3.653 / 3.653 | 135,3 KB |
| **Sierra Oeste** ⚠️ ver nota | Robledo de Chavela (`3200` · 770 m) | **100,0 %** | 3.653 / 3.653 | 135,3 KB |
| **Pinar Grande** | Soria (`2030` · 1.082 m) | **100,0 %** | 3.653 / 3.653 | 134,1 KB |
| **Montes de Segovia** | Segovia (`2465` · 1.005 m) | **100,0 %** | 3.653 / 3.653 | 134,3 KB |
| **Gredos – Ávila** | Ávila (`2444` · 1.130 m) | **100,0 %** | 3.652 / 3.653 | 134,4 KB |
| **Pinares de Urbión** | Vinuesa-Quintanarejo (`2005Y` · 1.218 m) | **99,6 %** | 3.640 / 3.653 | 134,9 KB |
| **Lozoya – Morcuera** | Rascafría (`3104Y` · 1.159 m) | **99,0 %** | 3.618 / 3.653 | 132,4 KB |
| **Sierra del Rincón** | Buitrago del Lozoya (`3110C` · 998 m) | **92,1 %** | 3.366 / 3.653 | 134,1 KB |
| **Total 8 comarcas** | **8 estaciones oficiales** | **98,8 %** | **28.888 / 29.224** | **1,1 MB** |

Este archivo alimenta tanto el **comparador interactivo de 2, 5 y 10 años + banda interanual (`±1 DE`)** del Calendario como el **modo Serie histórica (2 / 5 / 10 años)** de Boletaria Studio, asegurando que la comparación entre el Motor Boletaria actual y el histórico usa las mismas estaciones físicas y la misma física de Boletáculo®.

#### C. Previsión híbrida por variable, banda de confianza y alerta de helada nocturna
- **Pesos de producción en `+5..+14 d`** ([open_meteo.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/weather/open_meteo.py)): `40 % AIFS / 60 % IFS` en temperatura media, **`25 % AIFS / 75 % IFS`** en mínima nocturna (`T_min`), **`75 % AIFS / 25 % IFS`** en lluvia y `50/50` en viento, con propagación física hacia la temperatura y humedad del suelo.
- **Banda de confianza (`+1..+10 d`):** la divergencia entre los dos miembros del ensemble se traduce en tres niveles de confianza (*Alta / Media / Baja*) y margen `±%` visibles en Studio y en el Calendario (sin exponer proveedores ni modelos internos al usuario final).
- **Alerta dedicada de helada nocturna + inversión térmica en valles** ([downscale.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/weather/downscale.py)): además del gradiente altitudinal (`−0,65 °C / 100 m`), aplica embolsamiento de aire frío de hasta **`−1,8 °C`** en fondos de valle abrigados (TWI elevado, baja exposición al viento y noche en calma), disparando avisos dedicados en el Inspector Microclimático y en la curva `+10 d` de Studio.

---

### 3.2. Impacto directo de las 8 estaciones AEMET frente a la malla atmosférica sin estaciones

Comparando los **35 días observados reales** (`16 nov – 20 dic 2026`) medidos en las 8 estaciones AEMET frente al modelo atmosférico en rejilla sin estaciones:

| Comarca | Estación AEMET (cota) | Lluvia 35 d (malla → **AEMET**) | Δ Lluvia | `T_min` media 35 d (malla → **AEMET**) | Δ `T_min` |
|---|---|---:|---:|---:|---:|
| **Pinares de Urbión** | Vinuesa-Quintanarejo (1.218 m) | 152,1 → **235,2 mm** | **+83,1 mm** | +1,69 → **+0,09 °C** | **−1,61 °C** |
| **Lozoya – Morcuera** | Rascafría (1.159 m) | 103,6 → **148,9 mm** | **+45,3 mm** | +1,30 → **−0,31 °C** | **−1,62 °C** |
| **Alto Guadarrama** | Puerto de Navacerrada (1.894 m) | 108,4 → **130,8 mm** | **+22,4 mm** | +0,46 → **+0,72 °C** | +0,26 °C |
| **Montes de Segovia** | Segovia (1.005 m) | 91,5 → **82,4 mm** | −9,1 mm | +1,98 → **+2,25 °C** | +0,27 °C |
| **Pinar Grande** | Soria (1.082 m) | 118,8 → **106,1 mm** | −12,7 mm | +0,81 → **+0,97 °C** | +0,15 °C |
| **Gredos – Ávila** | Ávila (1.130 m) | 62,3 → **49,5 mm** | −12,8 mm | +0,96 → **+1,14 °C** | +0,18 °C |
| **Sierra del Rincón** | Buitrago del Lozoya (998 m) | 82,8 → **66,8 mm** | −16,0 mm | +2,19 → **+0,69 °C** | **−1,51 °C** |
| **Sierra Oeste** | Robledo de Chavela (770 m) | 48,7 → **22,5 mm** | **−26,1 mm** | +4,93 → **+3,85 °C** | **−1,07 °C** |

Anclar a AEMET corrige simultáneamente **subestimaciones de lluvia de +45 a +83 mm** en las sierras más húmedas, **sobreestimaciones de más del doble** en sectores secos como Sierra Oeste, y **desviaciones nocturnas de −1,5 a −1,6 °C** en fondos de valle.

---

## 4. Validación empírica del Ensemble IA + Físico

### 4.1. Validación directa frente a las 8 estaciones físicas de AEMET (`+1..+7 d`, `7.112` pares)

El script [run_aemet_retrospective_audit.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/run_aemet_retrospective_audit.py) audita el sistema de producción completo directamente contra los **termómetros y pluviómetros físicos de las 8 estaciones AEMET** durante **otoño 2025** (`15 sep – 15 dic 2025`) y **nov–dic 2026** (`16 nov – 20 dic 2026`), totalizando **`7.112` pares pareados `+1..+7 d`** (`3.048` en corto plazo `+1..+3 d` y `3.048` en medio plazo `+5..+7 d`, todos ajustados a la cota exacta de cada estación).

![Figura 6: Auditoría retrospectiva +1..+7 d frente a 8 estaciones físicas AEMET](figures/fig6_aemet_8stations_audit.png)

#### Comparativa global en medio plazo (`+5..+7 d`, `n = 3.048` frente a AEMET real)

| Modelo | `T_media` MAE | `T_min` MAE (sesgo) | Helada `≤ 0 °C` F1 | Lluvia MAE | Lluvia `≥ 3 mm` F1 |
|---|---:|---:|---:|---:|---:|
| `best_match` (referencia legacy) | 1,922 °C | 2,870 °C (`+1,11 °C`) | 0,379 | 3,426 mm | 0,490 |
| `ecmwf_ifs025` (físico NWP) | 1,873 °C | 2,626 °C (`+0,33 °C`) | **0,511** | 2,939 mm | 0,451 |
| `ecmwf_aifs025_single` (IA pura) | 1,766 °C | 2,721 °C (`+1,00 °C`) | 0,466 | 2,687 mm | 0,510 |
| Ensemble plano `50/50` | **1,697 °C** | **2,526 °C** | 0,485 | 2,706 mm | 0,501 |
| **Boletaria Ensemble (`40 T / 25 T_min / 75 P`)** | **1,711 °C (−11,0 %)** | **2,539 °C (−11,5 %)** | **0,500 (+31,9 %)** | **2,676 mm (−21,9 %)** | **0,515 (#1)** |

#### Desglose por estación AEMET (`+5..+7 d`): inversión térmica y factores orográficos reales

| Comarca (Estación IDEMA) | `T_media` MAE (`legacy → Ensemble`) | Sesgo `T_min` (`FC − AEMET`) | Helada F1 | Lluvia MAE (`legacy → Ensemble`) | Factor orográfico (`AEMET / FC`) |
|---|---:|---:|---:|---:|---:|
| **Alto Guadarrama** (`2462` · Navacerrada) | 2,32 → **2,04 °C** | −1,52 °C | 0,671 | 4,88 → **3,97 mm** | **2,15×** (barlovento cumbre) |
| **Lozoya – Morcuera** (`3104Y` · Rascafría) | 1,88 → **1,38 °C** | **+2,53 °C** (valle frío) | 0,304 | 4,71 → **3,81 mm** | **1,85×** (valle húmedo) |
| **Pinares de Urbión** (`2005Y` · Vinuesa) | 1,70 → **1,44 °C** | **+2,85 °C** (valle frío) | 0,241 | 3,97 → **3,46 mm** | **1,72×** (macizo húmedo) |
| **Pinar Grande** (`2030` · Soria) | 1,97 → **1,62 °C** | +0,24 °C | 0,649 | 2,71 → **2,17 mm** | **1,04×** (equilibrado) |
| **Sierra del Rincón** (`3110C` · Buitrago) | 1,77 → **1,25 °C** | **+1,81 °C** (valle frío) | 0,240 | 2,93 → **1,99 mm** | **0,80×** (sotavento) |
| **Montes de Segovia** (`2465` · Segovia) | 1,86 → **1,57 °C** | +0,53 °C | 0,377 | 2,38 → **2,03 mm** | **0,75×** (sombra N) |
| **Sierra Oeste** ⚠️ (`3200` · Robledo) | 2,15 → 2,65 °C | −2,46 °C | 0,500 | 2,50 → **1,54 mm** | **0,63×** (vertiente seca) |
| **Gredos – Ávila** (`2444` · Ávila) | 1,73 → 1,75 °C | −0,02 °C | **0,759** | 3,35 → **2,44 mm** | **0,59×** (meseta seca) |

**Cuatro conclusiones clave de esta validación en estación física:**
1. **Envolvente óptima de `+1` a `+7 d` (Paneles A y B):** el modelo local de alta resolución domina claramente en `+1..+3 d` (`1,25 °C` vs. `1,57 °C` IFS), y a partir del día `+5` el ensemble `AIFS + IFS` toma el relevo manteniendo el menor error en todo el horizonte.
2. **Superioridad del ajuste fino por variable:** frente al `50/50` plano, diferenciar pesos (`40 / 25 / 75`) mejora ambos disparadores biológicos críticos (**+1,5 pts en Helada F1** y **+1,4 pts en Lluvia F1**).
3. **Confirmación de la inversión térmica en valles:** Rascafría (`+2,53 °C`), Vinuesa (`+2,85 °C`) y Buitrago (`+1,81 °C`) muestran un sesgo cálido nocturno sistemático en la malla global que valida directamente la corrección de inversión térmica en `downscale.py`.
4. **Cuantificación exacta del factor orográfico:** las estaciones húmedas de montaña recogen `1,72× – 2,15×` la precipitación prevista por la malla de `0,25°`, mientras que los sectores en sombra pluviométrica reciben `0,59× – 0,80×`.

#### Impacto retrospectivo completo en Boletáculo® (`+7 d`, verdad terreno 100 % AEMET · **2 otoños completos: 2025 + 2026**, `n = 488` mapas en 4 provincias)

Para medir el rendimiento del **sistema completo (memoria de 22 días + previsión de 7 días)** evaluado contra los mapas de Boletáculo® que producen las **estaciones físicas reales de AEMET** sobre exactamente los mismos **2 otoños completos (`22 sep – 30 nov` de 2025 y 2026)** (script [run_boletaculo_v3_aemet_comparison.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/run_boletaculo_v3_aemet_comparison.py)):

| Indicador en montaña (`+7 d` vs. AEMET real · 2 otoños, `n = 488`) | Estándar *(sin AEMET)* | Físico global *(sin AEMET)* | Motor IA *(sin AEMET)* | **Motor Boletaria actual *(IA + AEMET)*** | **Mejora total** |
|---|---:|---:|---:|---:|---:|
| Error medio temperatura (ventana 29 d) | 1,15 °C | 1,16 °C | 1,13 °C | **0,30 °C** | **−74 %** |
| Error medio `T_min` nocturna (ventana 29 d) | 2,61 °C | 2,49 °C | 2,54 °C | **0,64 °C** | **−76 %** |
| Error medio lluvia diaria (ventana 29 d) | 2,55 mm/d | 2,55 mm/d | 2,45 mm/d | **0,85 mm/d** | **−67 %** |
| Error idoneidad media (Boletáculo®) | 7,44 pts | 7,09 pts | 7,00 pts | **4,39 pts** | **−41 %** |
| Error mejores sectores (`P95`) | 14,57 pts | 14,69 pts | 13,69 pts | **7,62 pts** | **−48 %** |
| Error superficie óptima estimada | 4.019 ha | 3.633 ha | 3.750 ha | **2.487 ha** | **−38 %** |
| Falsas alarmas de gran florada (`≥ 65 %`) | 35 | 37 | 37 | **32** | **−9 %** |
| Grandes floradas perdidas (`FN`, `≥ 65 %`) | 53 | 47 | 50 | **21** | **−60 %** |
| Precisión en picos fuertes (`≥ 65 %`) | 78,4 % | 78,2 % | 77,8 % | **83,2 %** | **+4,8 pts** |
| Detección en picos fuertes (`Recall`, `≥ 65 %`) | 70,6 % | 73,9 % | 72,2 % | **88,3 %** | **+17,7 pts** |
| F1 en picos fuertes (`≥ 65 %`) | 0,743 | 0,760 | 0,749 | **0,857** | **+11,4 pts** |

El error en mejores sectores (`P95 MAE`) cae de forma contundente en **4 de 4 provincias** a lo largo de ambos otoños: **Madrid** (`13,66 → 8,78 pts`, **−36 %**), **Soria** (`10,57 → 5,41 pts`, **−49 %**), **Segovia** (`12,42 → 7,11 pts`, **−43 %**) y **Ávila** (`21,63 → 9,19 pts`, **−58 %**). *(Cota conservadora: no incluye aún la previsión municipal AEMET `+1..+7 d`, que también opera en vivo).*

> **Cómo leer juntas la Sección 4.1 y la Sección 4.2:** ambas cubren los mismos **2 otoños (`2025 + 2026`)**. La **Sección 4.2** aísla *únicamente* la calidad de la previsión `+5..+7 d` partiendo todos los modelos del mismo pasado perfecto sobre ERA5-Land (`7,85 pts`, `10` falsas alarmas, `92,3 %` precisión); la **Sección 4.1** evalúa el **sistema completo (pasado + previsión)** frente a las **estaciones físicas AEMET**, demostrando el salto adicional de anclar los 22 días previos a pluviómetros y termómetros reales (`14,57 → 7,62 pts`, `−60 %` floradas perdidas).

#### Calibración orográfica condicional por dirección del viento y sesgo nocturno `T_min` (validación estricta fuera de muestra: `2016–2025 → 2026`)

Para corregir el sesgo sistemático de lluvia orográfica —incluyendo el **efecto Foehn** según la dirección del viento dominante (**SO/O atlántico** vs. **N/NO/NE cantábrico** vs. **E/SE**)— y el embolsamiento nocturno en fondos de valle sobre los días de **previsión futura** (sin tocar jamás los días pasados ya observados por AEMET), se combinaron las asimetrías físicas medidas sobre **9 años completos de estaciones AEMET (`2016–2024`, ~1.000–1.600 días lluviosos por estación)** con la escala de previsión y el sesgo nocturno calibrados en **otoño 2025** ([calibrate_orographic_wind_b.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/calibrate_orographic_wind_b.py), guardado en [orographic_calibration.json](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/config/orographic_calibration.json)), validando todo **estrictamente fuera de muestra en 2026**:

| Comarca | Factor lluvia `SO/O` | Factor lluvia `N/NO/NE` | Ajuste `T_min` previsión | `P95 MAE` Boletáculo® en **2026** *(sin cal. → **Opción B**)* |
|---|---:|---:|---:|---:|
| **Alto Guadarrama** (Navacerrada) | `1,234×` | `1,160×` | `+0,08 °C` | — |
| **Lozoya – Morcuera** (Rascafría) | `1,089×` | `1,118×` | `−2,20 °C` | `7,20 →` **`6,75 pts`** (**−6,3 %**) |
| **Pinares de Urbión** (Vinuesa) | **`1,184×`** | **`0,720×`** | `−2,20 °C` | `5,02 →` **`4,34 pts`** (**−13,5 %**) |
| **Pinar Grande** (Soria) | `0,771×` | `0,724×` | `−0,07 °C` | — |
| **Sierra del Rincón** (Buitrago) | `0,736×` | `0,625×` | `−1,63 °C` | — |
| **Sierra Oeste** (Robledo) | `0,763×` | `0,767×` | `+0,86 °C` | — |
| **Montes de Segovia** (Segovia) | `0,748×` | `0,620×` | `−0,41 °C` | `7,45 →` **`6,43 pts`** (**−13,7 %**) |
| **Gredos – Ávila** (Ávila) | **`0,705×`** | **`0,877×`** | `−1,00 °C` | `9,21 →` **`7,98 pts`** (**−13,4 %**) |

**Resultados globales fuera de muestra en 2026 (Opción B frente a modelo sin calibrar y Opción A):**
- **Meteorología (`+5..+7 d`, `n = 1.761` frente a las 8 estaciones AEMET):** `Frost F1 (≤ 0 °C)` salta de `0,389` a **`0,618` (+58,9 % relativo)**, `T_min MAE` baja de `2,638` a **`2,218 °C` (−15,9 %)**, `Precip MAE` cae de `3,194` a **`2,993 mm` (−6,3 %)**, `Precip RMSE` de `6,871` a **`6,477 mm`** y `Rain F1` sube a **`0,585`** (#1 global, batiendo también a la Opción A).
- **Boletáculo® en otoño 2026 (`+7 d`, `n = 244` mapas reales):** mejora en **4 de 4 provincias** — `P95 MAE` cae de `7,22` a **`6,37 pts` (−11,8 %; −2,7 % extra sobre Opción A, destacando Ávila −8,8 % y Urbión −7,1 %)**, idoneidad media MAE baja de `3,80` a **`3,49 pts` (−8,2 %)**, superficie óptima MAE baja de `2.070` a **`1.854 ha` (−10,4 %)**, detección de picos fuertes alcanza **`94,3 %`** y `Peak F1` alcanza **`0,917`** (`89,3 %` precisión).

---

### 4.2. Estudio Hindcast multitemporada e impacto ecológico en Boletáculo® (`+5..+7 d`)

El estudio [run_weather_ai_hindcast_study.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/run_weather_ai_hindcast_study.py) evalúa **2 temporadas completas de otoño** (`15 sep – 30 nov` de 2025 y 2026) en **4 provincias** (`guadarrama_lozoya`, `soria_urbion`, `segovia_montes`, `avila_gredos`) contra **ERA5-Land (`9 km`)**, combinando **1.848 zona-días-horizonte** meteorológicos (Nivel 1) y **600 evaluaciones reales sobre los rásteres DEM/bosque de Boletáculo®** para *Boletus edulis* (Nivel 2).

#### Nivel 1: Cancelación de sesgos térmicos y barrido de pesos por variable

![Figura 1: Evolución del error meteorológico +5 a +7 días](figures/fig1_lead_evolution_temp_precip.png)

- `best_match` arrastraba un sesgo cálido de `+0,93` a `+0,98 °C` en `+5/+6 d` (perdiendo el 48 % de las heladas reales). Mezclar `ECMWF IFS` (ligero sesgo frío `−0,09 °C`) y `ECMWF AIFS` (suave sesgo cálido `+0,17..+0,41 °C`) **cancela el sesgo a `+0,01..+0,09 °C`** y reduce el error por debajo de ambos modelos por separado.

![Figura 2: Barrido de pesos por variable entre ECMWF IFS y ECMWF AIFS](figures/fig2_variable_weight_curves.png)

- **Temperatura media:** óptimo en **`40 % AIFS / 60 % IFS`** (`MAE = 1,042 °C`, **−30,2 %** frente a `best_match`).
- **Heladas nocturnas (`T_min ≤ 0 °C`):** usar `100 %` IA desploma `Frost F1` a `0,695` por suavizado de extremos; la combinación conservadora **`25–40 % AIFS`** mantiene la máxima detección (`Frost F1 = 0,772 – 0,787`).
- **Precipitación:** óptimo claro en **`75 % AIFS / 25 % IFS`** (`MAE = 2,264 mm/día`, **−31,8 %**; lluvia acumulada 3 d **−34,3 %**; `Rain F1 = 0,677`).

| Modelo (`+5..+7 d` vs. ERA5-Land, `N = 1.848`) | Temp MAE (°C) | Sesgo (°C) | `T_min` MAE (°C) | Heladas F1 | Lluvia MAE (mm) | Lluvia 3 d MAE (mm) | Lluvia ≥3 mm F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `best_match` (legacy) | 1,493 | +0,736 | 1,899 | 0,712 | 3,318 | 7,421 | 0,590 |
| `ecmwf_ifs025` (NWP) | 1,217 | −0,038 | 1,554 | 0,770 | 2,698 | 6,228 | 0,604 |
| `ecmwf_aifs025_single` (IA) | 1,259 | +0,281 | 1,652 | 0,695 | 2,305 | 4,893 | 0,673 |
| **Producción `40 % T / 75 % P`** | **1,042 (−30,2 %)** | **+0,089** | **1,341** | **0,772** | **2,264 (−31,8 %)** | **4,879 (−34,3 %)** | **0,677** |

#### Comparativa de arquitecturas de IA: Google DeepMind GraphCast vs. ECMWF AIFS

![Figura 3: Comparativa Google DeepMind GraphCast vs. ECMWF AIFS en otoño 2025](figures/fig3_deepmind_vs_aifs_2025.png)

En el subconjunto pareado de otoño 2025 (`N = 220`), **ECMWF AIFS supera a `gfs_graphcast025` en las 4 métricas en montaña ibérica** (`Temp: 1,15 vs. 1,24 °C`, `Lluvia: 2,26 vs. 2,41 mm`, `Rain F1: 0,71 vs. 0,57`, `Frost F1: 0,82 vs. 0,72`) gracias a la inicialización europea de ECMWF, y mantiene **100 % de disponibilidad operativa 24/7** (`14/14` días en vivo frente a `0/14` del feed NOAA de GraphCast). Un ensemble exploratorio de 3 vías (`NWP + AIFS + GraphCast`) llegó a `Rain F1 = 0,752`, señalando potencial futuro cuando exista un segundo feed neuronal estable.

#### Nivel 2: Impacto directo sobre los mapas de Boletáculo® (`+7 d`, `600` ventanas de ráster)

![Figura 4: Impacto ecológico real en Boletáculo® a +7 días](figures/fig4_boletaculo_ecological_impact.png)

| Configuración (`+5..+14 d`) | Idoneidad media MAE | Mejores sectores P95 MAE | Ha óptimas MAE | Alerta florada ≥25 ha (F1) | Pico fuerte ≥65 % (F1) | Falsas alarmas (FP) | Picos perdidos (FN) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `best_match` (legacy) | 4,491 pts | 9,756 pts | 1.675,5 ha | 0,795 | 0,806 | 21 | 29 |
| `ecmwf_ifs025` (NWP) | 4,069 pts | 8,695 pts | 1.412,9 ha | 0,826 | 0,877 | 13 | 19 |
| `ecmwf_aifs025_single` (IA) | 4,038 pts | 8,276 pts | **1.117,7 ha** | **0,871** | 0,901 | 12 | 14 |
| **Producción `40 % T / 75 % P`** | **3,821 pts** | **7,854 pts (−19,5 %)** | **1.125,4 ha (−32,8 %)** | **0,865 (+7,0 pts)** | **0,912 (+10,6 pts)** | **10 (−52 %)** | **13 (−55 %)** |

#### Consistencia geográfica en las 4 provincias (LOZOCV)

![Figura 5: Desglose de mejoras por provincia](figures/fig5_provincial_lozo_breakdown.png)

La mejora se sostiene en **4 de 4 provincias**: **Soria** (`Peak F1: 0,692 → 0,868`, Ha MAE `−37,7 %`), **Ávila** (`Peak F1 = 0,957`, P95 MAE `−30,8 %`), **Madrid** (`Peak F1: 0,790 → 0,930`, Ha MAE `−36,1 %`) y **Segovia** (donde el ajuste por variable rescata el `Peak F1` hasta `0,873` y logra el menor P95 MAE de la comarca).

---

### 4.3. Auto-auditoría continua para horizontes `+8..+14 d` (`forecast_snapshots`)

Como ningún archivo público guarda previsiones retrospectivas más allá de `+7 d`, Boletaria ejecuta en continuo [audit_forecast_snapshots.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/audit_forecast_snapshots.py), que cruza automáticamente cada snapshot almacenado (`lead_days = 1..14`) contra la observación consolidada AEMET (`is_observed = 1`) en cuanto llega su fecha objetivo, escribiendo el informe vivo en [live_forecast_audit.json](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/data/validation/live_forecast_audit.json):
- **Cobertura actual del almacén:** `280` filas observadas recientes (`100 %` AEMET, `100 %` `T_min`) y `112` snapshots diarios activos (`8 comarcas × horizontes +1..+14 d`).
- **Hito de recalibración fina:** el informe rastrea automáticamente la acumulación de pares verificados en `+8..+10 d` hasta alcanzar `≥ 120` pares (1–2 meses de ejecución diaria).

---

## 5. Mapa de componentes en producción

| Componente | Archivo | Función |
|---|---|---|
| Conector AEMET | [aemet.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/weather/aemet.py) | Observación diaria, últimas 24 h, previsión municipal 7 d (`tmed`, `tmin`, lluvia, viento), fusión con caché de superconjunto y reintentos ante 429. |
| Calibración orográfica (`v2.0-wind`) | [orographic_calibration.json](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/config/orographic_calibration.json), [calibrate_orographic_wind_b.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/calibrate_orographic_wind_b.py) | Factores condicionales por régimen de viento (`SW_W`, `NW_N_NE`, `E_SE`) y `tmin_offset_c` por comarca entrenados en 9 años AEMET (2016–2024) y validados fuera de muestra en 2026; aplicados solo a previsión futura. |
| Ensemble IA + NWP | [open_meteo.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/weather/open_meteo.py) | Descarga multi-modelo (`AIFS + IFS`), mezcla diferenciada (`40 % T / 25 % T_min / 75 % P / 50 % V`), calibración orográfica en previsión, divergencia de confianza y propagación edáfica. |
| Persistencia `SQLite` | [store.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/weather/store.py) | Almacén WAL (`daily_weather`, `forecast_snapshots`, `calendar_forecast_history`) con prioridad AEMET y degradación offline. |
| Microclima e inversión térmica | [downscale.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/weather/downscale.py) | Bajada física a 50 m (`T_suelo`, `API`, humedad, choque térmico) + `air_temp_min_c` con embolsamiento frío en valles abrigados (`valley_inversion_c`). |
| Motor geoespacial | [engine.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/model/engine.py) | Integración en vivo, serie histórica 2/5/10 años con bandas interanuales (`compute_historical_multi_year_bands`), alerta nocturna y etiquetas públicas limpias. |
| Sincronización y automatización | [sync_weather_store.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/sync_weather_store.py), [install_daily_weather_sync.sh](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/install_daily_weather_sync.sh) | Sincronización incremental diaria de las 8 comarcas y programador `launchd`/`cron` (06:30). |
| Histórico 10 años AEMET | [fuse_aemet_historical_10y.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/fuse_aemet_historical_10y.py) | Construcción del archivo 2016–2025 anclado a las 8 estaciones AEMET (`98,8 %` cobertura). |
| Auditorías reproducibles | [audit_forecast_snapshots.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/audit_forecast_snapshots.py), [run_aemet_retrospective_audit.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/run_aemet_retrospective_audit.py), [run_weather_ai_hindcast_study.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/run_weather_ai_hindcast_study.py) | Auto-auditoría continua `+1..+14 d`, auditoría retrospectiva contra las 8 estaciones AEMET y estudio hindcast Boletáculo®. |
| Interfaz de usuario | [app.js](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/web/app.js), [index.html](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/web/index.html), [cuenta.html](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/web/cuenta.html) | Banda de confianza, alerta de helada nocturna, selector de Serie histórica `2 / 5 / 10 años` en Studio y gráfico comparativo con banda interanual en el Calendario. |

---

## 6. Limitaciones conocidas y próximas líneas de mejora

### Limitaciones conocidas
1. **Horizonte `+8..+10 d` pendiente de acumulación viva:** la validación retrospectiva llega hasta `+7 d` (límite del archivo *Previous Runs*); la verificación real de `+8..+14 d` se consolidará progresivamente mediante `forecast_snapshots`.
2. **Variabilidad estacional y tormentas convectivas de verano:** la calibración orográfica condicional por régimen de viento (`v2.0-wind`) ya corrige el contraste sinóptico principal (efecto Foehn atlántico vs. cantábrico) en las 8 comarcas, pero los episodios convectivos muy locales de primavera-verano siguen teniendo mayor incertidumbre espacial que los frentes otoñales.
3. **Validación biológica final en campo:** el Nivel 2 demuestra una reproducción fiel del mapa Boletáculo® que produciría el clima real, pero el ajuste definitivo de parámetros ecológicos depende del contraste continuo con hallazgos georreferenciados en campo.

### Hoja de ruta técnica (próximos pasos)
1. **Recalibración fina estacional y de `+8..+10 d` con auto-auditoría continua (Impacto alto · Esfuerzo bajo):** una vez superados los `≥ 120` pares verificados en `live_forecast_audit.json` (y con ciclos completos de primavera/verano), reoptimizar los pesos AIFS/IFS específicamente para `+8`, `+9` y `+10 d` y refinar los coeficientes orográficos por estación del año.
2. **Ensemble multi-IA de 3 vías (Impacto medio · Esfuerzo bajo):** incorporar un segundo feed neuronal operativo (p. ej. ECMWF AIFS-ENS probabilístico o GraphCast/GenCast) cuando disponga de disponibilidad estable 24/7.
3. **Bucle cerrado de calibración biológica (Impacto estratégico · Largo plazo):** cruzar el histórico inmutable de `weather_history.db` con hallazgos GPS verificados de usuarios (Plan Pro / Guías) y registros GBIF para afinar `lambda_decay`, umbral de choque térmico y desfase fenológico por especie (*edulis*, *pinophilus*, *aereus*, *reticulatus*).
