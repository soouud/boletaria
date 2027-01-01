# Citas de setas para entrenar y evaluar

Catálogo trazable de citas de setas de [GBIF](https://www.gbif.org) (España y Portugal), separado estrictamente por **licencia comercial abierta** (`CC0` / `CC BY`) frente a **solo evaluación** (`CC BY-NC` o licencia no verificada).

## 1. Catálogo unificado (`1975–2026`)

Se regenera de forma determinista con `python3 scripts/unify_citation_catalog.py` a partir de las fuentes locales (sin tocar las tablas base de 1975–2009):

| Fichero | Qué contiene | Uso permitido |
|---|---|---|
| `citas_unificadas_libres.csv` | **711 citas de setas reales** con licencia verificada `CC0` (100) o `CC BY` (611). Incluye la columna `es_inaturalist` (`0`: 619 citas; `1`: 92 citas) para filtrar iNaturalist en una línea | **Entrenar / ajustar** modelos comerciales |
| `citas_unificadas_creditos.csv` | Atribución de los **38 datasets** abiertos usados en `citas_unificadas_libres.csv` | Publicar atribución si se usa un modelo entrenado con ellos |
| `citas_unificadas_solo_examen_ids.csv` | **3.865 identificadores** (`gbif_id`, `seta`, `anio`, `licencia`, `fuente`) de citas `CC BY-NC` (3.431) o `NO_VERIFICADA` (434). Sin coordenadas ni nombres | **Solo evaluar** (nunca entrenar) |
| `catalogo_citas_resumen.json` | Resumen automático por especie, periodo (`1975-2009` vs `2010-2026`), licencia y huecos | Auditoría y tests |

> **Planta huésped excluida:** los 4.166 registros de *Eryngium campestre* (`host_cardo`, 2.824 abiertos y 1.342 solo evaluación) que venían mezclados en el volcado de seta de cardo quedan excluidos de las citas de setas.

## 2. Tablas base de 1975–2009 (compatibilidad con estudios previos)

Se generan con `scripts/build_citation_store.py` y se mantienen intactas para reproducir los estudios de diciembre de 2026:

| Fichero | Qué es | Para qué sirve |
|---|---|---|
| `citas_libres_1975_2009.csv` | 428 citas CC0 y CC BY | **Ajustar** modelos |
| `citas_solo_examen_1975_2009.csv` | El número de GBIF de 1.538 citas no comerciales | **Solo examinar.** El guion baja la cita completa en `data/raw/citas/`, fuera de git |
| `citas_libres_creditos.csv` | A quién hay que citar (1975–2009) | Publicarlo si un modelo entrenado con ellas se enseña |

## 3. Reglas de higiene y licencias

1. **Nunca entrenar con `solo_examen`.** Incluye registros `CC BY-NC` y volcados locales antiguos (`ml_cyl_boletus`, `gbif_boletus_madrid`) cuya licencia no quedó guardada fila a fila.
2. **Privacidad y limpieza:** coordenadas redondeadas a `0,01°` (~1 km), sin nombres de observadores (`recorded_by` eliminado), sin fechas imprecisas ni 1 de enero, sin incertidumbres > 15 km y deduplicadas por `(seta, fecha, lat, lon)`.
3. **Huecos pendientes:**
   - **Boletus modernos (`2010–2026`) abiertos:** falta re-descargar desde GBIF con filtro explícito `CC0` / `CC BY` para añadirlos a `citas_unificadas_libres.csv`.
   - **Ausencias de campo («fui al monte y no había setas»):** 0 registros propios todavía; objetivo clave de la beta de primavera y otoño 2027.
