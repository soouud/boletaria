# Tareas para el colaborador (rama `fix/meteo-y-prueba-honesta`)

Escrito el 2026-12-22. Todo se ejecuta desde la raíz del repo. Contexto y cifras: [`HONEST_VALIDATION.md`](HONEST_VALIDATION.md).

**Qué trae la rama:** días de AEMET parciales descartados, series convertidas de cota al unirlas, humedad del suelo corregida con la lluvia de la estación, viento siempre como media diaria, códigos INE correctos y dos scripts de validación.

## 0. URGENTE: el mapa legal está mal

Comprobado contra los límites oficiales. Se repite con:

```bash
PYTHONPATH=src python3 scripts/audit_legal_zones.py
```

| Comarca | Permitido en la app y **prohibido** de verdad | Prohibido en la app y coto con permiso |
|---|---|---|
| Sierra del Rincón | **219 ha: el Hayedo de Montejo** | 0 |
| Segovia | **1.335 ha** | 458 ha |
| Alto Guadarrama | **106 ha** | 1.971 ha |
| Lozoya | 10 ha (bordes) | **4.595 ha** |

Sierra Oeste, Soria (2) y Ávila no están comprobadas: estas fuentes no las cubren. En Soria, Segovia y Ávila las zonas prohibidas salen de una regla de altitud escrita en `geo/pilot_data.py`, no de límites oficiales.

**Causas**

1. **Hayedo:** `ingest_idem_legal_layers` (`geo/vector_ingest.py`) pone todo Madrid a 2, marca los montes públicos como 1 y solo el Parque Nacional como 0. El Hayedo es un monte público (MUP 89), así que queda como coto. La mancha «Hayedo de Montejo (Prohibido)» que se ve en el mapa, 951 ha, cae fuera de él.
2. **Lozoya y Alto Guadarrama:** la misma función marca como prohibido todo el Parque Nacional.

**Qué dice la norma** ([PRUG](https://www.miteco.gob.es/content/dam/miteco/images/es/cuerpo-normativo_tcm30-437383.pdf), recolección de hongos)

| Zona del Parque | Setas |
|---|---|
| Reserva y Uso Restringido A | Prohibido siempre |
| Uso Restringido B | Solo en otoño, con permiso |
| Uso Restringido C y Uso Moderado | Todo el año, con permiso |
| Cualquier zona sin plan de aprovechamiento aprobado | [Prohibido](https://www.parquenacionalsierraguadarrama.es/normativa/actividades-prug/329-recogida-setas) |

**Arreglo, en este orden**

1. **Hayedo ya**, sin esperar a lo demás: límite oficial en IDEM, capa `LugaresProtegidos:IDEM_MA_ENP`, «Hayedo de Montejo de la Sierra».
2. Añadir como prohibida la capa oficial «Zonas de recolección prohibida» del Parque (Segovia y Alto Guadarrama).
3. **A la vez**, no antes: abrir los cotos oficiales de Lozoya y corregir `_resolve_permit_info`. Hoy decide el ayuntamiento por latitud: 1.844 ha de Rascafría enviarían a sacar el permiso a Miraflores, que no sirve allí. La capa oficial de cotos trae el ayuntamiento y el enlace de cada monte.
4. En Uso Restringido B, mostrar «solo en otoño» (capa `Zonas:IDEM_MA_PNSG_ZONIFICACION`).
5. Dentro del Parque, lo que no sea coto oficial sigue prohibido.
6. No cambiar a «permitido» nada que no salga de una capa oficial. Confirmad con los ayuntamientos antes de publicar: el mapa del Parque lleva fecha de 24-10-2025.
7. Repetir la auditoría: `falso_permitido_ha` tiene que quedar por debajo de 20 ha en cada comarca comprobada.

Mientras no esté corregido, conviene avisar en la app de que las zonas legales están en revisión.

## 1. Integrar la rama (imprescindible)

El primer commit (`fb44e68`) es una copia de vuestro arreglo de Sierra Oeste y de la previsión municipal. Si ya está en tu `dev`, tráete solo los siguientes:

```bash
git checkout dev && git pull
git checkout -b fix/meteo-y-prueba-honesta
git fetch https://github.com/beleenco/boletaria.git fix/meteo-y-prueba-honesta
git cherry-pick fb44e68..FETCH_HEAD
```

Si no tienes acceso al fork, pide que te abran un pull request desde él.

```bash
PYTHONPATH=src python3 -m pytest -q
```

En el entorno donde se preparó la rama fallan 7 tests que ya fallaban antes en `dev`: 2 de `test_account.py`, 1 de `test_api.py`, 3 de `test_dev_platform.py` y 1 de `test_forecast_consistency.py`. Los de `tests/test_weather_fusion.py` tienen que pasar todos. Si falla otro, para aquí.

## 2. Reparar la base de datos meteorológica (imprescindible, una vez)

Cada relectura de los días guardados volvía a sumar la corrección por altitud: hasta +3,2 °C por lectura en Gredos, +2,1 en Sierra del Rincón y +1,8 en Lozoya en los días sin dato de AEMET. El código ya no lo hace, pero lo guardado puede estar mal.

Hazlo **después** de integrar la rama y en cada sitio que tenga su propia base de datos (tu ordenador, el servidor). Primero, copia de seguridad, fuera del repo para que no se suba:

```bash
sqlite3 data/weather_history.db ".backup '$HOME/weather_history.antes.db'"
```

Después, con `AEMET_API_KEY` configurada:

```bash
PYTHONPATH=src python3 scripts/sync_weather_store.py --force-full --lookback 90
```

- Cada comarca debe salir como `[OK]`, con `aemet_days` mayor que 0 y `source` empezando por `aemet+`. Si falta AEMET, los días antiguos **no** se reparan: revisa la clave y repite.
- Mira el `min_date` que imprime al final. Lo anterior a 90 días no se repara con esta orden.
- La sincronización diaria tiene que ejecutarse **todos los días**: AEMET solo da las últimas 24 horas y el día completo se forma juntando dos ejecuciones seguidas.

## 3. Descargar el histórico de AEMET (necesario para 4 y 5)

`3338` (Robledo) no se ha descargado nunca: lo que hay guardado como Sierra Oeste es `3200`, Getafe. La prueba compara con todos los años, y `fetch_aemet_historical.py` solo baja los años que tienen citas, así que hay que pedirlos todos:

```bash
PYTHONPATH=src:scripts python3 -c "
from fetch_aemet_historical import AEMETClient, fetch_station_years
for estacion in ('3104Y', '2462', '3110C', '3338'):
    fetch_station_years(AEMETClient(timeout=25.0), estacion, range(2010, 2027))
"
```

Comprueba en la salida cuántos días tiene `3338`. Si son pocos, dilo antes de calibrar nada.

## 4. Repetir la prueba honesta con AEMET

```bash
pip install omfiles requests
PYTHONPATH=src python3 scripts/run_honest_validation.py
```

Si encuentra las 4 estaciones añade solo las filas `aemet_…`. La pregunta que hay que responder: **¿supera `aemet_vs_solo_lluvia` a la lluvia?** Solo cuenta si pone `supera=True`. Sube `data/validation/honest_validation.json` salga lo que salga.

La prueba con citas que el modelo no ha visto no necesita AEMET (la primera vez tarda varios minutos):

```bash
PYTHONPATH=src python3 scripts/run_external_validation.py
```

## 5. Recalibrar Sierra Oeste con `3338`

Ahora sus factores están neutros (1,0 y 0,0) y pueden quedarse así: es lo prudente hasta tener datos.

- ⚠️ `scripts/calibrate_orographic_aemet.py` **sobrescribe** `config/orographic_calibration.json` entero, las 8 comarcas, y borra los factores por viento. Guarda antes una copia y pasa a mano solo el bloque `sierra_oeste`.
- `scripts/calibrate_orographic_wind_b.py` no escribe la configuración: sus factores también se pasan a mano.
- Acepta los factores nuevos solo si mejoran en 2026 lo que da el modelo sin calibrar.

## 6. Corregir lo publicado

Estos resultados de Sierra Oeste salieron de Getafe. Hay que **recalcularlos**, no cambiarles la etiqueta:

- `docs/estudio_ensemble_ia_meteo_y_persistencia.md` (ya lleva un aviso)
- `scripts/paper_long_part1_v2.py`, líneas 739 y 2055, y `scripts/generate_papers.py`, línea 3825
- `data/validation/aemet_thermal_shock_study.json` y `aemet_retrospective_audit.json`

Revisad también las frases que presenten el AUC de 0,79 como acierto de predicción: un calendario sin meteorología saca 0,86 en esa misma pregunta.

## 7. Mejorar el modelo, sin hacernos trampas

Para discutir en equipo, sin prisa: [`TESIS_MODELO.md`](TESIS_MODELO.md).

1. **No reajustar** umbrales ni pesos mirando las citas de estas dos pruebas.
2. Usar el calendario por especie como base y la meteorología para decir si el año viene mejor o peor de lo normal. Multiplicarlos sin más no mejora al calendario, así que hay que diseñarlo.
3. Probar ventanas de lluvia más largas que la actual, con otros datos: en estas citas la lluvia de 45 días apunta algo más que la de 29, pero es una pista vista a posteriori.
4. Añadir siempre el calendario y la lluvia como rivales en `run_model_benchmarks.py`.

## 8. Salidas de campo: lo que más nos falta

Antes de cada salida, guardad la predicción. Después, apuntad **también cuando no hay setas**. Una fila por punto y especie buscada:

`fecha, punto, especie, prediccion_pct, version_modelo, minutos_buscando, encontrada (si/no), numero`

Elegid los puntos antes de mirar el mapa, o la mitad con nota alta y la mitad con nota baja. Las coordenadas exactas no se suben al repo.

## 9. Menor: máscara legal del calendario pregrabado

`_prerecord_calendar_snapshots`, en `scripts/sync_weather_store.py`, busca la máscara en `zeng.rasters` y `zeng._layers`, que no existen, así que el máximo puede incluir zonas prohibidas. En una prueba con las 8 comarcas, 4 especies y un escenario favorable no cambió ningún valor. Arreglo: `legal_mask = np.rint(zeng.static["legal_zone"]) != 0`. Hacedlo después de corregir el mapa (tarea 0).
