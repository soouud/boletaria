# Auditoría de estaciones meteorológicas y pluviómetros (10 comarcas)

**Fecha:** 2027-01-01  
**Estado:** 10/10 comarcas con 5–6 estaciones AEMET activas + recogida diaria en sombra de pluviómetros públicos SAIH Duero (`config/saih_pluviometers.yaml`).

---

## 1. Red AEMET activa (`config/madrid_zones.yaml`)

Todas las comarcas leen y ponderan entre **5 y 6 estaciones AEMET** por distancia y altitud (detalle de ganancia de −19 % en error de lluvia en [`CINCO_ESTACIONES.md`](CINCO_ESTACIONES.md)):

| Comarca | Estación de referencia | Estaciones AEMET | Pluviómetros SAIH Duero (≤ 35 km) | Cobertura cuenca |
|---|---|---:|---:|---|
| `guadarrama_lozoya` | `3104Y` Rascafría (1.159 m) | 6 | 4 (`2182`, `2525`, `2526`, `PL-56`) | Tajo + divisoria Duero |
| `alto_guadarrama` | `2462` Navacerrada (1.894 m) | 5 | 4 (`PL-59`, `2525`, `2182`, `2526`) | Tajo + divisoria Duero |
| `sierra_rincon` | `3110C` Buitrago (1.030 m) | 5 | 3 (`PL-52`, `PL-51`, `2016`) | Tajo + divisoria Duero |
| `sierra_oeste` | `3338` Robledo (770 m) | 5 | 0 | Tajo (sin JSON abierto CHT) |
| `soria_pinar_grande` | `2030` Soria (1.082 m) | 5 | 4 (`PL-46`, `2101`, `2000`, `PL-47`) | **Duero (pleno monte)** |
| `soria_urbion` | `2005Y` Vinuesa (1.197 m) | 5 | 4 (`PL-47`, `2000`, `2101`, `PL-46`) | **Duero (pleno monte)** |
| `segovia_montes` | `2465` Segovia (1.005 m) | 6 | 4 (`2526`, `2525`, `2182`, `PL-59`) | **Duero (pleno monte)** |
| `avila_gredos` | `2444` Ávila (1.130 m) | 5 | 1 (`2046` Ávila) | Tajo (sin JSON abierto CHT) |
| `cantalojas_galve` | `2096B` Liceras (1.150 m) | 5 | 4 (`PL-51`, `PL-52`, `2004`, `2017`) | Tajo + divisoria Duero |
| `burgos_pinares` | `2298` Palacios (1.080 m) | 5 | 4 (`PL-45a`, `2165`, `2166`, `PL-47`) | **Duero (pleno monte)** |

## 2. Diagnóstico de la incidencia de AEMET (31 dic 2026 – 1 ene 2027)

- **Clave `aemet-api-key`:** verificada en Secret Manager; JWT válido emitido por `AEMET` con caducidad **20 de marzo de 2027** (`exp=1805565365`). No estaba caducada.
- **Causa real:** `opendata.aemet.es` agotó el timeout de lectura (`> 15 s`) en los tres endpoints probados (climatología diaria reciente, histórica 2025 y observación horaria convencional) tanto desde Cloud Run como desde conexión residencial española.
- **Comportamiento del sistema:** el *circuit breaker* tras 2 comarcas y la protección por día (`aemet-dayXX+`) funcionaron correctamente: preservaron intactos los `90/91` días medidos en las 8 comarcas históricas sin sobrescribirlos con modelo.
- **Acción cuando AEMET vuelva a responder:** en las siguientes sincronizaciones diarias el job detectará automáticamente la ausencia de días medidos en `cantalojas_galve` y `burgos_pinares` y rellenará sus 90 días; comprobar que `medidos_ultimos_4_dias` sube a `4`.

## 3. Pluviómetros SAIH Duero (recogida en sombra)

- **Fuente oficial abierta:** Confederación Hidrográfica del Duero (`datos.chduero.es`, `estado_pluviometros.json`, actualizado cada 10 min, sin clave API, 205 pluviómetros activos).
- **Por qué aporta valor real:** coloca sensores de lluvia directamente en bosques productivos de alta montaña que AEMET cubre peor, como **`PL-46` Pinar Grande (1.200 m)**, **`PL-47` Covaleda (1.445 m)**, **`PL-45a` Quintanar de la Sierra (1.389 m)**, **`2525` Valsaín (1.120 m)** y **`PL-51` El Muyo (1.270 m)**.
- **Cómo se recoge hoy (`src/boletus_madrid/weather/saih.py`):**
  - El cron diario (`scripts/sync_weather_store.py`) guarda una instantánea diaria en `app_documents['saih-duero-daily']` (privado por RLS, ventana móvil de 45 días) y calcula el delta de lluvia en 24 h a partir de `p_ahidrologico_actual_lm2` (con control del reinicio del 1 de octubre).
  - **No altera todavía `daily_weather` ni las notas del mapa** hasta acumular al menos un mes de contraste directo frente a AEMET y Open-Meteo.
- **SAIH Tajo (`sierra_oeste` y `avila_gredos`):** la Confederación Hidrográfica del Tajo no ofrece actualmente un endpoint JSON abierto equivalente al de la CHD. Queda anotado como mejora futura si publica datos abiertos o mediante convenio.

## 4. Tareas pendientes antes de la beta de primavera 2027

1. **Verificar vuelta de AEMET:** comprobar en los logs del cron que `medidos_ultimos_4_dias` vuelve a `4` y que `cantalojas_galve` y `burgos_pinares` completan su relleno de 90 días.
2. **Contrastar SAIH Duero vs. AEMET (febrero–marzo 2027):** revisar `app_documents['saih-duero-daily']` tras 30 días de lluvia para decidir si se incorpora como respaldo o refuerzo en las 6–8 comarcas de la vertiente del Duero.
3. **Recalibración orográfica con previsiones archivadas:** pendiente en `sierra_oeste` (actualmente `×1,00`), `cantalojas_galve`, `burgos_pinares` y verificación de las 5 estaciones en el resto.
4. **Citas modernas de Boletus (2010–2026) con licencia abierta verificada:** re-descargar desde GBIF filtrando `CC0` / `CC BY` para añadirlas a `data/training/citas_unificadas_libres.csv`.
5. **Ausencias de campo:** recoger las primeras salidas negativas («fui al monte y no había») durante la beta de primavera y otoño 2027.
