# Boletaria · Persistencia Climática Incremental y Estudio Hindcast de Ensemble Físico + IA (+5 a +10 días)

> **Documento técnico de referencia** · Rama `dev` · Fecha: 21 de diciembre de 2026  
> **Ámbito:** Motor predictivo Boletáculo® (`Boletus edulis`), almacén meteorológico `SQLite` y previsión a medio plazo (`+5` a `+14` días) en las sierras de **Madrid, Soria, Segovia y Ávila**.

---

## Resumen ejecutivo

Este informe documenta dos avances estructurales en el motor meteorológico de Boletaria y la evidencia empírica que los respalda:

1. **Almacén meteorológico persistente incremental (`SQLite`):** guarda permanentemente el clima real observado de las últimas semanas por comarca, reduce las llamadas históricas de 35 días a solo 3 días por sincronización, registra instantáneas diarias de previsión (`forecast_snapshots`) para auto-auditoría futura y evita caer a climatología genérica cuando no hay conexión.
2. **Ensemble híbrido físico + IA diferenciado por variable (`40 % ECMWF AIFS / 60 % ECMWF IFS` en temperatura; `75 % AIFS / 25 % IFS` en precipitación; `50/50` en viento)** a partir del día `+5`:
   - Validado con un estudio **hindcast retrospectivo** sobre **2 temporadas completas de otoño (2025 y 2026)**, **4 provincias** (`guadarrama_lozoya`, `soria_urbion`, `segovia_montes`, `avila_gredos`), **1.848 zona-días-horizonte** meteorológicos y **600 evaluaciones reales sobre los rásteres de Boletáculo®**.
   - Frente al modelo anterior (`best_match`), reduce el error térmico en **−30,2 %** (`1,493 → 1,042 °C`), el error diario de lluvia en **−31,8 %** (`3,318 → 2,264 mm`), el error en mejores sectores de Boletáculo® (`P95`) en **−19,5 %** (`9,76 → 7,85 pts`), el error de superficie óptima en **−32,8 %** (`1.676 → 1.125 ha`) y **recorta a menos de la mitad las falsas alarmas de florada fuerte (`21 → 10`, −52 %)** elevando el `Peak F1` de `0,806` a **`0,912`**.
   - Se evaluó también **Google DeepMind GraphCast (`gfs_graphcast025`)** frente a **ECMWF AIFS (`ecmwf_aifs025_single`)**: AIFS supera a GraphCast en montaña ibérica en todas las métricas y, crucialmente, mantiene **100 % de disponibilidad operativa en 2026**, mientras que el feed en vivo de `gfs_graphcast025` en Open-Meteo está pausado (`0/14` días).

---

## 1. Propósito: ¿por qué es tan crítica la meteorología en Boletaria?

En micología predictiva, **el bosque no responde al tiempo de hoy, sino a la película de las últimas 3–4 semanas y a los próximos 5–10 días**:

- El hábitat estático $H(x, y)$ (árbol huésped, suelo, pH, pendiente, orientación, altitud) indica **dónde puede vivir el micelio**.
- El impulso climático dinámico $F(x, y, t)$ decide **cuándo fructifica**: necesita una recarga hídrica acumulada (índice de precipitación antecedente `API` con memoria de ~25 días y pulso de lluvia 8–22 días antes), humedad volumétrica de suelo suficiente, ausencia de viento desecante y temperaturas edáficas dentro del rango biológico (sin heladas letales que paralicen los primordios).

De aquí nacían dos problemas reales que necesitábamos resolver:

1. **Dependencia repetitiva de la API y pérdida de memoria sin red:** en cada consulta de tiempo real, el servidor pedía una y otra vez los últimos 28 días a Open-Meteo. Si la API fallaba o el servidor corría sin salida a internet, se descartaba toda la memoria de lluvias reales del mes y la app degradaba a una climatología mensual promedio (muy distinta de la realidad de esa temporada).
2. **Degradación de la previsión determinista entre `+5` y `+10` días:** las proyecciones a 10 días son una pieza central del valor de Boletaria (permiten planificar salidas de fin de semana con antelación). Sin embargo, más allá de 4–5 días, los modelos meteorológicos físicos tradicionales pierden precisión de fase en los frentes atlánticos y, como descubrimos en este estudio, `best_match` arrastraba un sesgo cálido cercano a `+1 °C` en montaña ibérica.

---

## 2. Guía rápida de conceptos (para entender el estudio sin ser meteorólogo)

Antes de revisar las gráficas, conviene fijar seis conceptos clave que aparecen a lo largo de este informe:

### 2.1. Modelos físicos (NWP) vs. Modelos de IA meteorológica
- **NWP (*Numerical Weather Prediction*):** resuelven ecuaciones diferenciales de la física de fluidos y termodinámica sobre una malla 3D de la atmósfera (ej. **ECMWF IFS**, el referente europeo, o el mosaico **`best_match`** de Open-Meteo). Son excelentes a corto plazo (`+0` a `+3 d`) y conservan muy bien fenómenos extremos agudos (como heladas nocturnas), pero a partir de `+5 d` sufren el problema de la **doble penalización**: si un frente lluvioso llega 12 horas antes o 40 km al norte, el modelo falla tanto en el día/sitio donde pronosticó lluvia como en el día/sitio donde realmente cayó.
- **Modelos neuronales de IA (*GraphCast*, *ECMWF AIFS*):** redes neuronales de grafos/transformers entrenadas con décadas de reanálisis histórico (ERA5). En lugar de integrar ecuaciones paso a paso, predicen directamente la evolución sinóptica global. Su gran fortaleza en medio plazo (`+5` a `+10 d`) es capturar con enorme fidelidad **la trayectoria de borrascas y masas húmedas**. Su debilidad clásica: al entrenarse minimizando el error cuadrático medio (MSE), tienden a **suavizar extremos muy bruscos**, como heladas radiativas puntuales en valles de montaña.

### 2.2. ¿Qué es ERA5-Land y qué es un estudio *Hindcast*?
- **ERA5-Land:** reanálisis oficial del servicio europeo Copernicus/ECMWF a ~9 km de resolución. Combina observaciones reales de estaciones, satélites y física atmosférica para reconstruir qué tiempo hizo **de verdad** cada día. Actúa como nuestra **verdad terreno** (*ground truth*).
- **Hindcast (pronóstico retrospectivo):** consiste en «viajar al pasado», recuperar la previsión exacta que cada modelo emitió realmente hace 5, 6 o 7 días para una fecha pasada (mediante la API *Previous Runs* de Open-Meteo) y compararla con lo que luego midió ERA5-Land. Así no hay trampa ni sesgo de futuro: medimos el rendimiento real en condiciones de producción.

### 2.3. Cómo leer las métricas del informe
- **MAE (*Mean Absolute Error*):** error medio absoluto en las unidades reales (`°C`, `mm/día`, `puntos porcentuales` o `hectáreas`). **Cuanto más bajo, mejor.**
- **RMSE (*Root Mean Square Error*):** parecido al MAE, pero penaliza mucho más los fallos grandes.
- **Sesgo (*Bias = Pronóstico − Realidad*):** indica si un modelo tiende sistemáticamente a sobreestimar (`+`, p. ej. demasiado cálido) o subestimar (`-`, p. ej. demasiado seco). **El valor ideal es `0`.**
- **Detección de eventos (Heladas ≤ 0 °C, Lluvias ≥ 3 mm, Alertas de florada):**
  - **FP (Falso Positivo / Falsa alarma):** la app anuncia florada fuerte, haces 150 km de coche y el monte está vacío.
  - **FN (Falso Negativo / Pico perdido):** hubo florada real, pero la app no avisó.
  - **Precisión:** de las veces que avisamos, qué porcentaje fue cierto ($\text{TP} / (\text{TP} + \text{FP})$).
  - **Recall (Cobertura):** de todas las floradas/heladas reales, qué porcentaje logramos detectar ($\text{TP} / (\text{TP} + \text{FN})$).
  - **F1-Score:** media armónica entre Precisión y Recall (de `0` a `1`; **cuanto más cerca de `1`, mejor**).
- **Validación cruzada *Leave-One-Zone-Out* (LOZOCV):** elegimos los parámetros en 3 provincias y evaluamos en la 4.ª provincia que el modelo «no ha visto», rotando las 4. Garantiza que las mejoras **generalizan geográficamente** y no son sobreajuste.

---

## 3. Arquitectura 1: Almacén meteorológico persistente incremental (`SQLite`)

Se ha construido un almacén local transaccional en modo WAL ([store.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/weather/store.py)) ubicado en `data/weather_history.db` (excluido de Git en `.gitignore`), con dos tablas:

- **`daily_weather`:** una fila por `(zone_id, date)` con `precip_mm`, `temp_2m_c`, `soil_temp_c`, `soil_moisture`, `wind_kmh`, `et0_mm`, `ref_elevation_m`, `source` e `is_observed` (`1` para días estrictamente pasados ya consolidados; `0` para hoy y previsión futura). Las observaciones enriquecidas con estaciones AEMET tienen prioridad sobre Open-Meteo puro y nunca se sobrescriben por una corrida menos precisa.
- **`forecast_snapshots`:** guarda diariamente la foto completa de cada horizonte (`lead_days = 0..16`) emitido ese día. Esto convierte a Boletaria en un sistema auto-auditable capaz de medir en el futuro el error real de `+8`, `+9` y `+10` días.

```mermaid
flowchart TD
    A["Solicitud de clima en BoletusEngine<br/>(zona, fecha objetivo, horizonte +10d)"] --> B{"¿Ventana 100 % pasada?<br/>(end_date < hoy)"}
    B -- "Sí y completa en SQLite" --> C["Servir desde weather_history.db<br/>(0 llamadas a API · observado real)"]
    B -- "No (incluye hoy o futuro)" --> D["Consultar días observados ya guardados<br/>(últimos 28 días)"]
    D --> E{"¿Pasado ya en SQLite?"}
    E -- "Sí" --> F["Reducir llamada API a lookback = 3 días"]
    E -- "No" --> G["Descarga inicial lookback = 28-35 días"]
    F --> H["Open-Meteo live (+0..+3d NWP)<br/>+ Ensemble AIFS/IFS (+4..+14d)<br/>+ Fusión AEMET si hay clave"]
    G --> H
    H -- "OK" --> I["Unir pasado SQLite + cola fresca<br/>Guardar días observados y forecast_snapshots"]
    H -- "Error / Sin red" --> J{"¿Existe serie completa<br/>en SQLite?"}
    J -- "Sí" --> K["Estado: Caché local (datos reales + IA)"]
    J -- "Parcial (≥ 7 días reales)" --> L["Mantener pasado real observado +<br/>rellenar hueco con climatología"]
    J -- "BD vacía" --> M["Degradación final: Climatología mensual"]
```

### Comprobación real de funcionamiento incremental
Ejecutando [sync_weather_store.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/sync_weather_store.py) sobre las 8 comarcas de Boletaria:
- **1.ª sincronización:** descarga `lookback=35 d` + `15 d` de previsión (`50 días` guardados por comarca, `120` filas de `forecast_snapshots`).
- **2.ª sincronización:** detecta que los `35` días observados ya son inmutables en disco y reduce automáticamente la petición a **`lookback=3 d`**, actualizando únicamente los días recientes y el pronóstico con `+aifs`.

---

## 4. Arquitectura 2: Estudio Hindcast (+5 a +7 días) y resultados

### 4.1. Diseño experimental
El script reproducible [run_weather_ai_hindcast_study.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/run_weather_ai_hindcast_study.py) descarga y cachea localmente (en `data/weather_cache/hindcast_study/`) dos temporadas completas de otoño micológico:

- **Temporadas:** Otoño 2025 (`15 sep – 30 nov 2025`, 77 días) y Otoño 2026 (`15 sep – 30 nov 2026`, 77 días).
- **4 provincias representativas del gradiente climático ibérico:**
  1. `guadarrama_lozoya` — Madrid (vertiente sur de Guadarrama, 1.159 m).
  2. `soria_urbion` — Soria (Sistema Ibérico continental frío, 1.218 m).
  3. `segovia_montes` — Segovia (vertiente norte/umbría de Guadarrama, 1.005 m).
  4. `avila_gredos` — Ávila (vertiente atlántica húmeda de Gredos, 1.130 m).
- **Horizontes verificados:** `+5`, `+6` y `+7` días (máximo archivado en *Open-Meteo Previous Runs*), totalizando **1.848 zona-días-horizonte** en Nivel 1 (meteorología) y **600 ventanas completas de `+7 d`** en Nivel 2 (evaluación real sobre los rásteres DEM/bosque de Boletáculo® para *Boletus edulis*, manteniendo idénticos los días previos para aislar estrictamente el impacto del tramo `+5..+7 d`).

---

### 4.2. Nivel 1: Evolución por horizonte y el descubrimiento del sesgo cálido

![Figura 1: Evolución del error meteorológico +5 a +7 días](figures/fig1_lead_evolution_temp_precip.png)

La **Figura 1** revela tres hallazgos decisivos:
1. **El «sesgo cálido oculto» de `best_match` (Panel B):** en `+5` y `+6` días, `best_match` presentaba un sesgo sistemático de **`+0,93 °C` a `+0,98 °C`** sobre ERA5-Land en montaña ibérica. Como consecuencia, en `+5 d` **se le escapaban 41 de 86 heladas reales (`Recall = 52 %`)**.
2. **Cancelación física de sesgos (Paneles A y B):** `ecmwf_ifs025` (físico) tiene un ligerísimo sesgo frío (`-0,09 °C`), mientras que `ecmwf_aifs025` (IA) tiene un suave sesgo cálido (`+0,17` a `+0,41 °C`). Al mezclarlos, **los sesgos se compensan (`+0,01 °C` a `+0,04 °C` en `+5/+6 d`)** y el error térmico del ensemble es **inferior al de ambos modelos por separado en los tres horizontes** (`0,85 °C` en `+5 d`, `1,04 °C` en `+6 d`, `1,24 °C` en `+7 d`).
3. **Salto masivo en precipitación (Panel C):** la línea verde del ensemble reduce el MAE diario de `2,91–3,55 mm` (`best_match`) a **`2,06–2,38 mm`** (caída de **−31,8 %** global y **−34,2 %** en lluvia acumulada de 3 días).

---

### 4.3. Ajuste fino por variable: por qué NO todos los pesos deben ser 50/50

Uno de los aprendizajes más valiosos del estudio es que **la proporción óptima de IA depende de la física de cada variable**. La **Figura 2** muestra el barrido completo de `w_AI ∈ [0 %, 100 %]` (`0 % = ECMWF IFS físico`, `100 % = ECMWF AIFS neuronal`):

![Figura 2: Barrido de pesos por variable entre ECMWF IFS y ECMWF AIFS](figures/fig2_variable_weight_curves.png)

- **Temperatura media (Panel A):** curva en U casi simétrica con óptimo en **`40 % AIFS / 60 % IFS`** (`MAE = 1,042 °C`, sesgo `+0,089 °C`, mínimo global en temperatura mínima `T_min MAE = 1,341 °C`).
- **Heladas ≤ 0 °C (Panel B):** demuestra el **riesgo de usar 100 % IA**. A medida que el peso de AIFS supera el 60 %, la red neuronal suaviza los descensos nocturnos agudos y el `Frost F1` se desploma hasta **`0,695`**. Fijar la temperatura en **`40 % AIFS / 60 % IFS`** mantiene la protección frente a heladas en **`F1 = 0,772`** (por encima incluso del modelo físico puro `0,770`).
- **Precipitación (Panel C):** la curva se desplaza claramente hacia la IA, alcanzando su mínimo global en **`75 % AIFS / 25 % IFS`** (`MAE = 2,264 mm/día`, lluvia acumulada de 3 días `4,88 mm`, `Rain F1 = 0,677`), **batiendo tanto a `IFS` puro (`2,698 mm`) como a `AIFS` puro (`2,305 mm`)**.

#### Tabla comparativa global de Nivel 1 (`+5..+7 d` agrupado, 2 otoños, `N = 1.848`)

| Modelo | Temp MAE (°C) | Temp RMSE (°C) | Sesgo (°C) | `T_min` MAE (°C) | Heladas ≤0 °C (F1) | Lluvia MAE (mm) | Lluvia 3 d MAE (mm) | Lluvia ≥3 mm (F1) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `best_match` (NWP anterior) | 1,493 | 1,934 | +0,736 | 1,899 | 0,712 | 3,318 | 7,421 | 0,590 |
| `ecmwf_ifs025` (NWP físico) | 1,217 | 1,590 | −0,038 | 1,554 | 0,770 | 2,698 | 6,228 | 0,604 |
| `ecmwf_aifs025_single` (IA pura) | 1,259 | 1,616 | +0,281 | 1,652 | 0,695 | 2,305 | 4,893 | 0,673 |
| Híbrido uniforme `50 % / 50 %` | **1,039** | **1,357** | +0,121 | 1,346 | 0,769 | 2,326 | 5,142 | 0,661 |
| **Producción `40 % T / 75 % P`** | **1,042 (−30,2 %)** | **1,364** | **+0,089** | **1,341** | **0,772** | **2,264 (−31,8 %)** | **4,879 (−34,3 %)** | **0,677** |

---

### 4.4. Cara a cara: Google DeepMind GraphCast vs. ECMWF AIFS

![Figura 3: Comparativa Google DeepMind GraphCast vs. ECMWF AIFS en otoño 2025](figures/fig3_deepmind_vs_aifs_2025.png)

En el subconjunto pareado de otoño 2025 donde `gfs_graphcast025` tenía datos completos (`N = 220`), **Figura 3** deja dos conclusiones cristalinas:

1. **Rendimiento científico:** DeepMind GraphCast mejora de forma contundente al `best_match` anterior (`Temp MAE: 1,24 vs. 1,88 °C`; `Lluvia MAE: 2,41 vs. 3,26 mm`), pero **ECMWF AIFS lo supera en las cuatro métricas en montaña ibérica** (`Temp: 1,15 vs. 1,24 °C`, `Lluvia: 2,26 vs. 2,41 mm`, `Rain F1: 0,71 vs. 0,57`, `Frost F1: 0,82 vs. 0,72`). La razón física es la inicialización: AIFS parte del análisis atmosférico de ECMWF (el más preciso sobre Europa), mientras que `gfs_graphcast025` parte del GFS de NOAA. Aun así, un **ensemble de 3 vías (`NWP + AIFS + GraphCast`)** alcanzó el mejor `Rain F1 = 0,75`, confirmando el valor de diversificar arquitecturas neuronales cuando estén operativas.
2. **Viabilidad en producción:** en diciembre de 2026, el feed en vivo de `gfs_graphcast025` en Open-Meteo devuelve **`0/14` días** (pausado por NOAA), mientras que `ecmwf_aifs025_single` es un modelo operativo 24/7 con **`14/14` días en vivo**. Por ello, **ECMWF AIFS + ECMWF IFS** es la combinación industrialmente robusta hoy.

---

### 4.5. Nivel 2: Impacto real dentro de Boletáculo® (`+7 días`, 600 ventanas de ráster)

![Figura 4: Impacto ecológico real en Boletáculo® a +7 días](figures/fig4_boletaculo_ecological_impact.png)

Traducir la mejora meteorológica al motor completo de Boletáculo® (terreno 50–75 m, pendiente, arbolado, pH, humedad y temperatura edáfica) confirma que el salto llega intacto al recolector (**Figura 4**):

| Configuración (`+5..+14 d`) | Idoneidad media MAE | Mejores sectores P95 MAE | Ha óptimas MAE | Alerta florada ≥25 ha (F1) | Pico fuerte ≥65 % (F1) | Falsas alarmas pico (FP) | Picos perdidos (FN) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `best_match` (anterior) | 4,491 pts | 9,756 pts | 1.675,5 ha | 0,795 | 0,806 | 21 | 29 |
| `ecmwf_ifs025` (NWP) | 4,069 pts | 8,695 pts | 1.412,9 ha | 0,826 | 0,877 | 13 | 19 |
| `ecmwf_aifs025_single` (IA) | 4,038 pts | 8,276 pts | **1.117,7 ha** | **0,871** | 0,901 | 12 | 14 |
| Híbrido `50 % / 50 %` | **3,792 pts** | 7,973 pts | 1.154,4 ha | 0,852 | 0,906 | 12 | 13 |
| Híbrido `45 % T / 65 % P` | 3,799 pts | 7,865 pts | 1.130,1 ha | 0,857 | **0,917** | 11 | **11** |
| **Producción `40 % T / 75 % P`** | **3,821 pts** | **7,854 pts (−19,5 %)** | **1.125,4 ha (−32,8 %)** | **0,865 (+7,0 pts)** | **0,912 (+10,6 pts)** | **10 (−52 %)** | **13 (−55 %)** |

**Lectura práctica para el usuario:** al planificar una salida a 7 días vista en temporada de picos fuertes (≥ 65 %), las falsas alarmas (viajes en balde) caen de **21 a 10 (−52 %)** y las grandes floradas que se escapaban caen de **29 a 13 (−55 %)**, alcanzando **> 90 % de precisión y > 90 % de cobertura simultáneamente**.

---

### 4.6. Consistencia geográfica en las 4 provincias

![Figura 5: Desglose de mejoras por provincia](figures/fig5_provincial_lozo_breakdown.png)

La **Figura 5** confirma que la mejora se reproduce en **4 de 4 provincias** (validado también por *Leave-One-Zone-Out*):

- **Soria (`soria_urbion`):** la mayor ganancia relativa en alertas (`Alert F1: 0,766 → 0,894`, **+12,8 pts**; `Peak F1: 0,692 → 0,868`, **+17,6 pts**; hectáreas MAE `−37,7 %`). El clima continental del Sistema Ibérico sufría especialmente con los errores de fase de `best_match`.
- **Ávila (`avila_gredos`):** alcanza un **`Peak F1 = 0,957`** y recorta el P95 MAE de `8,53 → 5,90 pts` (**−30,8 %**). Los frentes atlánticos del SO que entran limpios por Gredos son el escenario ideal para AIFS.
- **Madrid (`guadarrama_lozoya`):** reduce el error de superficie óptima en **−36,1 %** (`1.362 → 871 ha`) y sube `Peak F1` de `0,790 → 0,930`.
- **Segovia (`segovia_montes` — vertiente norte/umbría):** es donde mejor se aprecia el valor del ajuste por variable. El ensemble uniforme `50/50` había bajado ligeramente el `Peak F1` (`0,862 → 0,836`), mientras que **`40 % T / 75 % P`** lo rescata y supera hasta **`0,873`**, reduciendo el P95 MAE al mínimo de la comarca (`10,72 pts`). Aun así, Segovia mantiene el mayor error absoluto residual por el brusco gradiente Foehn/sombra pluviométrica entre las dos vertientes de Guadarrama.

---

## 5. Qué se ha integrado en producción (mapa de archivos)

| Archivo | Rol en el sistema |
|---|---|
| [store.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/weather/store.py) | Base de datos `SQLite` WAL (`daily_weather` + `forecast_snapshots`), sincronización incremental, fusión priorizando AEMET y degradación offline. |
| [open_meteo.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/weather/open_meteo.py) | `_fetch_ai_ensemble_daily_payload()` (1 sola llamada diaria multi-modelo `ecmwf_aifs025_single,ecmwf_ifs025`) y `_maybe_blend_medium_range_ai_ensemble()` (`+0..+3 d` alta resolución, `+4 d` rampa 25 %, `+5..+14 d` pesos `40 % T / 75 % P / 50 % V` con propagación física de temperatura y humedad del suelo). |
| [engine.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/src/boletus_madrid/model/engine.py) | Integración de `WeatherHistoryStore` en `get_weather()` con `lookback` incremental (`3 d`), cascada offline limpia y consistencia exacta entre resumen, inspector, curva `+10 d` y mejores sectores. |
| [sync_weather_store.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/sync_weather_store.py) | CLI para pre-poblar o sincronizar diariamente las 8 comarcas (ideal para cron diario). |
| [run_weather_ai_hindcast_study.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/run_weather_ai_hindcast_study.py) | Script reproducible del estudio hindcast (`--fetch-only` / `--eval-only`). |
| [generate_hindcast_figures.py](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/scripts/generate_hindcast_figures.py) | Generador reproducible de las 5 figuras de este informe. |
| [app.js](file:///Users/bcamposo/.gemini/antigravity/scratch/boletaria/boletaria/web/app.js) | Indicador de estado en Studio distinguiendo `Activo (NWP + IA ECMWF AIFS)`, `Caché local (datos reales + IA)`, `Sin red (pasado real + climatología)` y `Desconectado (climatología)`. |

---

## 6. Limitaciones honestas y líneas futuras de mejora

Para que este documento guíe las próximas iteraciones con rigor, conviene registrar tanto los límites actuales como las **7 líneas de mejora de mayor retorno**:

### Limitaciones conocidas hoy
1. **Horizonte verificado (`+5..+7 d`) vs. desplegado (`+5..+14 d`):** *Previous Runs* de Open-Meteo solo archiva hasta `+7 d`. Aunque físicamente la ventaja de la IA frente al NWP tiende a crecer entre `+7` y `+10 d`, todavía no tenemos verificación retrospectiva directa de los días `+8..+10`.
2. **Sesgo seco orográfico en malla `0,25°` (`−0,5` a `−0,8 mm/día`):** las mallas globales de ~25 km suavizan el realce orográfico de la lluvia en alta montaña frente a ERA5-Land (`9 km`) y las estaciones de puerto.
3. **Validación meteorológico-ecológica vs. biológica de campo:** el Nivel 2 demuestra que el pronóstico a `+7 d` reproduce con mucha mayor fidelidad el mapa Boletáculo® que daría el clima observado real, pero la validación biológica final depende de contrastar contra hallazgos reales en campo.

### Próximas líneas de mejora recomendadas (ordenadas por impacto / esfuerzo)

1. **Activar la clave AEMET + cron diario de `sync_weather_store.py` (Impacto muy alto · Esfuerzo mínimo):**
   - Al añadir `AEMET_API_KEY` al `.env`, cada sincronización diaria anclará el pasado observado de `weather_history.db` con estaciones reales de montaña (Rascafría `3104Y`, Navacerrada `2462`, Vinuesa `2005Y`, Segovia `2465`, Ávila `2444`), eliminando el sesgo seco de la malla global y mejorando especialmente la **umbría de Segovia**.
2. **Auto-auditoría continua `+8..+10 d` con `forecast_snapshots` (Impacto alto · Esfuerzo bajo):**
   - Tras 1–2 meses de uso de la tabla `forecast_snapshots`, crear un pequeño script que cruce cada snapshot emitido hace `k = 1..14` días contra la fila `is_observed=1` final de esa misma fecha. Nos dará métricas reales propias de **`+8`, `+9` y `+10` días** en nuestras 8 comarcas exactas.
3. **Calibración orográfica por vertiente / comarca (Impacto alto · Esfuerzo medio):**
   - Medir el factor multiplicativo de lluvia real (estación AEMET / ERA5-Land frente a malla `0,25°`) por comarca y régimen de viento (SO vs. N/NO) para corregir el efecto Foehn y la sombra pluviométrica entre Guadarrama Sur (Madrid) y Guadarrama Norte (Segovia).
4. **Riesgo específico de helada nocturna con `T_min` conservadora (Impacto medio-alto · Esfuerzo bajo):**
   - Actualmente el modelo edáfico usa temperatura media diaria + inercia térmica. Incorporar la temperatura mínima diaria (`temperature_2m_min` con peso **`25 % AIFS / 75 % IFS`**, donde el barrido alcanzó `Frost F1 = 0,787`) como disparador de alerta de helada nocturna en fondos de valle (inversión térmica).
5. **Bandas de incertidumbre / confianza en la curva `+10 días` de Studio (Impacto alto en UX · Esfuerzo medio):**
   - Aprovechar la discrepancia entre `ECMWF AIFS` y `ECMWF IFS` (ya los descargamos en la misma llamada!) como indicador natural de **incertidumbre meteorológica**: si ambos coinciden, mostrar confianza alta; si divergen mucho a `+8 d`, sombrear una banda de incertidumbre en la gráfica de Studio.
6. **Ensemble multi-IA cuando haya un segundo feed estable (Impacto medio · Esfuerzo bajo):**
   - Nuestro ensayo de 3 vías (`NWP + AIFS + GraphCast`) ya alcanzó `Rain F1 = 0,752`. Cuando Google GenCast / GraphCast o ECMWF AIFS-ENS (probabilístico) dispongan de feed operativo estable en Open-Meteo, añadirlos al ensemble será inmediato.
7. **Bucle cerrado de calibración biológica (Impacto estratégico · Largo plazo):**
   - Cruzar el historial inmutable de `daily_weather` en `SQLite` con los reportes GPS verificados de usuarios (Plan Pro / Guías) y registros GBIF para recalibrar periódicamente los parámetros de memoria hídrica (`lambda_decay`, umbral de choque térmico y desfase fenológico por especie: *edulis*, *pinophilus*, *aereus*, *reticulatus*).
