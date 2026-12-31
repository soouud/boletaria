# Tareas para el colaborador (rama `fix/meteo-y-prueba-honesta`)

Escrito el 2026-12-22. Todo se ejecuta desde la raíz del repo. **Empieza por [`CAMBIOS_PARA_REVISAR.md`](CAMBIOS_PARA_REVISAR.md)**, que resume todo lo que cambia. Contexto y cifras: [`HONEST_VALIDATION.md`](HONEST_VALIDATION.md).

**Qué trae la rama:** días de AEMET parciales descartados, series convertidas de cota al unirlas, humedad del suelo corregida con la lluvia de la estación, viento siempre como media diaria, códigos INE correctos y dos scripts de validación.

## 0. URGENTE: publicar el mapa legal corregido

El mapa anterior mostraba el **Hayedo de Montejo** (prohibido) como coto permitido, 1.335 ha prohibidas de Segovia y 106 ha de Alto Guadarrama como permitidas, 4.595 ha de cotos oficiales de Lozoya como prohibidas, y **5.945 ha del Valle de Iruelas (Ávila) como permitidas**, casi todas en un monte cerrado tras el incendio de julio de 2026. **Está corregido en esta rama, en las 8 comarcas**; falta desplegarlo.

**Cómo funciona ahora**

- Cada comarca tiene un `legal.npz` pequeño, hecho solo con límites oficiales, que **siempre manda** sobre `layers.npz`. Reconstruir las zonas no puede devolver el error.
- `config/legal_refs.json` dice qué ayuntamiento o gestor emite el permiso de cada monte. Ya no se decide por latitud.
- El Uso Restringido B del Parque Nacional solo aparece como permitido en otoño (22 de septiembre a 21 de diciembre; la norma dice «otoño» sin fechas).
- Dentro del Parque, lo que no es coto oficial está prohibido, como dice [el propio Parque](https://www.parquenacionalsierraguadarrama.es/normativa/actividades-prug/329-recogida-setas).
- Un permiso guardado solo se da por válido en el coto que lo emite. Antes bastaba con que mencionara «Lozoya» o «Guadarrama».
- El calendario pregrabado ya descarta las zonas prohibidas.

**Qué tenéis que hacer**

1. Desplegar, **incluyendo los ficheros `legal.npz`, `fire.npz` y `forest.npz`**, y comprobar en la app el Hayedo (41.1186, -3.5026: prohibido) y La Morcuera (40.8480, -3.8515: coto de Rascafría).
2. Borrar los paquetes sin conexión del móvil con el mapa antiguo. En la web, la caché ya se renueva sola (`web/sw.js`, v2).
3. **Incendios de julio de 2026: ya descontados.** Fueron dos y quemaron el 55 % de la comarca de Gredos – El Tiemblo (29.449 de 53.885 ha) y el 33 % de la de Sierra Oeste (10.982 de 32.864 ha), contando los fuegos menores de 2025. Cada comarca afectada lleva un `fire.npz` que hay que **desplegar con el resto**. Donde ardió, el modelo da 0 y la app lo explica.
   - Método: perímetros de Copernicus (EFFIS) y satélite Sentinel-2. En Ávila coincide en un 94 % con el [mapa provisional de la Junta](https://comunicacion.jcyl.es/web/jcyl/Comunicacion/es/Plantilla100Detalle/1284721258244/NotaPrensa/1285672687578/Comunicacion).
   - Repetidlo antes de cada temporada: `PYTHONPATH=src python3 scripts/build_fire_layers.py` (necesita `pip install rasterio`).
   - Los estudios sobre años pasados necesitan el bosque de entonces: ejecutadlos con `BOLETARIA_IGNORE_FIRES=1`. `run_honest_validation.py` ya lo hace.
   - Pendiente: incendios de 2016 a 2024 (por ejemplo, 387 ha en Valsaín en 2019 y 258 ha en Cebreros en 2021). Solo hay que descontarlos si el mapa forestal es anterior; no consta su fecha en Castilla y León.
   - A revisar en unos años: robles y castaños rebrotan, el pinar tarda décadas.
   - **Mapa de árboles y suelo: ya sustituidos por datos oficiales.** En Soria, Segovia y Ávila, y en los bordes de las comarcas madrileñas fuera de Madrid, buena parte del bosque y todo el suelo salían de una fórmula por altitud. Ahora usan el Mapa Forestal de España (servicio abierto del Ministerio) y la litología de la Junta, en un `forest.npz` por comarca que también hay que **desplegar**.
     - Examen: dentro de Madrid, donde ya había datos reales, los dos mapas coinciden en un 98,0–99,6 %.
     - Efecto: 26 de los 80 sitios que la app recomendaba en Soria, Segovia y Ávila dejan de valer.
     - Para repetirlo, en este orden: `build_forest_layers.py`, `build_fire_layers.py`, `build_legal_layers.py` y `audit_legal_zones.py`.
     - **Las cifras publicadas de Soria, Segovia y Ávila hay que recalcularlas** (`all_8_zones_benchmark.json`, `cyl_gbif_validation.json` y los PDF): se hicieron con el bosque inventado. Al hacerlo, descartad las citas sin precisión: muchas están en el centro del pueblo, y el mapa antiguo ponía bosque allí, así que acertaba por error.
     - Pendiente: la parte de Guadalajara (Sierra del Rincón) y la de La Rioja (Urbión) siguen con suelo de fórmula. Y el modelo trata igual todos los pinos: el resinero o el piñonero puntúan como el silvestre.
4. **Confirmar por teléfono o correo** antes de la temporada:
   - Ayuntamientos de Rascafría, Miraflores y Lozoya: el mapa del Parque es del 24-10-2025.
   - Parque Natural de Urbión: si se pueden coger setas en la Zona de Reserva. El plan no lo aclara, y la app dice «no recolectar» por prudencia (unas 2.100 ha).
   - Valle de Iruelas: cuándo se reabre el monte 60.
   - Ayuntamientos de El Tiemblo y Casillas: cómo se pide el permiso.
   - Rozas de Puerto Real, Cenicientos y Cadalso: si hay algún coto. No he encontrado ninguno; la app muestra los montes públicos como «consultar».
5. **Preguntar a la Junta por su capa de acotados.** Le faltan al menos `SG-50002` y `AV-50006`, que Micocyl sí vende. (31-12-2026: `SG-50002` se puede reconstruir con montes del catálogo abierto, ver [AYLLON.md](../expansion/AYLLON.md).) Por eso la app nunca trata como libre un sitio que no aparezca: dice «sin verificar». En Ávila son unas 26.000 ha.
6. Corregir los textos que sitúan `AV-50006` en El Tiemblo. Es falso: son tres montes fuera de nuestra comarca, y El Tiemblo tiene su propio acotado, `AV-50001`. Ya está corregido en la app y en Recolector+; quedan `data/cotos_registry/es_cyl.json`, `es_madrid.json`, `es_expansion_roadmap.json` y `docs/knowledge/cotos/`.
7. Conseguir una capa de propiedad. «Zona libre» y «Acceso libre» ya dicen «Sin coto conocido», porque esa clase incluye fincas privadas, donde hace falta permiso del dueño; en Lozoya son unas 12.500 ha.
8. Revisar los avisos de [Micocyl](https://www.micocyl.es/noticias) cada semana en temporada: los cierres temporales no salen en ninguna capa. Hay que cambiarlos en dos sitios: `scripts/audit_legal_zones.py` (mapa) y `PLACE_ALERTS` en `recolector/context_builder.py` (respuestas del chat).
9. Desplegar también `config/places.json` y `data/zones/*/places.npz`: son los 5.900 lugares que entiende Recolector+. Se regeneran con `scripts/build_places.py`, y solo dicen **dónde** está cada sitio; si se puede recolectar lo lee del mapa en cada pregunta. La lista `FAMOUS_OUTSIDE` de ese script recoge sitios conocidos fuera del mapa (La Pedriza, Cotos…): ampliadla si os preguntan por otros.
10. Resolver Canencia: la guía de permisos dice que hay coto (5 €/día), pero el mapa oficial no lo recoge. El chat avisa de la duda; hay que confirmarlo con el Ayuntamiento.
11. Decidir si las cuentas nuevas deben seguir trayendo dos permisos de demostración. Ya no autorizan nada en el chat ni en las recomendaciones, pero siguen viéndose en la cartera.
12. **Tiempo inventado en la base meteorológica.** Hasta esta rama, ejecutar las pruebas (`test_forecast_consistency.py`) guardaba 28 días falsos de Lozoya en `data/weather_history.db`, marcados como observados. Ahora las pruebas usan una base temporal y la app borra esas filas al arrancar. Mirad si os pasó: `sqlite3 data/weather_history.db "select count(*) from daily_weather where source like '%mock%'"` **antes** de desplegar. Si sale más de 0, las previsiones de Lozoya de esos días estaban mal.

Para actualizarlo cuando cambien los límites:

```bash
PYTHONPATH=src python3 scripts/build_legal_layers.py --refresh
```

```bash
PYTHONPATH=src python3 scripts/audit_legal_zones.py
```

La auditoría termina con error si queda alguna zona prohibida marcada como permitida.

## 0 bis. URGENTE: antes de dar acceso a más gente

Encontrado al revisar el despliegue. Los puntos 1, 2 y 3 ya tienen el código hecho; **el resto no está arreglado**.

**1. Datos de los usuarios: ahora se guardan en Supabase.** Antes, setales, permisos, fotos y plan contratado iban al disco del contenedor, que se borra al reiniciar. Para activarlo, **en este orden**:

1. En el SQL Editor de Supabase, ejecutad `deploy/supabase/001_init_schema.sql` (si no estaba) y después `002_app_storage.sql`.
2. Pasad `scripts/check_supabase.py` con vuestras claves. Tiene que acabar en «Todo listo».
3. Desplegad la app. `/api/health` debe decir `"user_data": "supabase"`.
4. Recread la tarea de avisos diarios con las variables nuevas ([`CLOUD_DEPLOY.md`](../../CLOUD_DEPLOY.md), apartado 4.2).
5. Guardad un setal, desplegad otra revisión y comprobad que sigue.

- **Lo que ya haya en el disco del servidor no se recupera** con este cambio. Si alguna cuenta actual tiene datos que importen, avisad antes de desplegar.
- **Decisión pendiente:** quien usa la app sin cuenta comparte un mismo usuario, «default». Lo que guarda un anónimo lo ve otro anónimo de la misma instancia. `BOLETARIA_REQUIRE_AUTH=true` lo evita, pero no está puesto en el despliegue y no he probado la web con él.

**2. Boletáculo Vision, preparado para la nube.** Decisión: sale a producción con un aviso en cada predicción.
- **Hecho:** Vision va en un servicio aparte que se apaga solo. Si no responde, la app dice «no disponible»; ya no inventa una especie según el color.
- **Falta desplegarlo**, y para eso hace falta vuestro `boletaculo_vision_v2.0.pt`, que no está en GitHub:

```bash
openssl rand -hex 32 | tr -d '\n' | gcloud secrets create boletaria-vision-key --data-file=-
```

```bash
./deploy/deploy_vision.sh --project boletaria-prod --checkpoint data/models/boletaculo_vision_v2.0.pt
```

- El script acaba dando la orden que conecta los dos servicios.
- **Comprobad el fichero antes:** el informe de la 2.0 dice por dentro «Vision v1.0» y apunta a `boletaculo_vision_v1.0.pt`. Hay que confirmar que es el modelo del 85,7 %.
- **Después de desplegar**, pasad 20 fotos conocidas y mirad que el resultado es el esperado. Yo no he podido probar los pesos reales.
- **Licencia, antes de la beta:** los pesos del modelo base no permiten uso comercial; la licencia BSD de su GitHub es solo del código. Hay un borrador de correo para los autores y un plan B en la [revisión económica, apartado 4](../economics/REVISION_PLAN_ECONOMICO.md).

**3. Calibración personal: arreglada.** Un hallazgo cambia ya el mapa de quien lo guarda, y solo el suyo.
- **Decisión pendiente:** cuánto debe subir la nota. Los valores ya estaban en el código y nadie los ha comprobado con datos (ver [`TESIS_MODELO.md`](TESIS_MODELO.md)).

**4. Permisos de Soria: resuelto.** La asociación [lo confirma en su web](https://asociacionmontesdesoria.com/permiso-de-recoleccion-de-setas/): el permiso de Montes de Soria vale también en Cidones (SO-50002) y en los montes de la Junta en Soria (SO-50003). Ya lo dicen el mapa y Recolector+.

**5. Otros puntos del despliegue** (detalle en [`COSTES.md`](../economics/anexos_2026-12/COSTES.md)):
- **Memoria:** una copia local pasó de 2 GiB al consultar varias especies y fechas. Subid a 4 GiB o reducid la caché.
- **Mapas:** el satélite de Esri es el fondo por defecto y se usa sin cuenta. Poned el del IGN (PNOA), y activad las citas en el móvil (`attributionControl: false` en `Map3DCanvas.tsx`).
- **Open-Meteo:** contratad el plan comercial antes del primer cobro. El código solo conoce las direcciones gratuitas.
- **Promesas de la página de Planes que el código no cumple todavía** (cupos, previsión y setales de Gratis, cobro): tabla en la [revisión económica, apartado 4](../economics/REVISION_PLAN_ECONOMICO.md).
- **Gemini 2.5 Flash-Lite** puede estar en retirada. Si falla, la app responde sin IA y nadie se entera: comprobadlo.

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

## 3. Descargar el histórico de AEMET (necesario para 5)

**Hecho en una sesión de pruebas** con todas las estaciones: [resultados](AEMET_SIRVE.md). En tu ordenador hace falta bajarlo de nuevo.

`3338` (Robledo) no se ha descargado nunca: lo que hay guardado como Sierra Oeste es `3200`, Getafe. La prueba compara con todos los años, y `fetch_aemet_historical.py` solo baja los años que tienen citas, así que hay que pedirlos todos:

```bash
PYTHONPATH=src:scripts python3 -c "
from fetch_aemet_historical import AEMETClient, fetch_station_years
from boletus_madrid.config import load_zones_config
for estacion in sorted({s['idema'] for z in load_zones_config().values() for s in z.stations}):
    fetch_station_years(AEMETClient(timeout=25.0), estacion, range(2010, 2027))
"
```

Comprueba en la salida cuántos días tiene `3338`. Si son pocos, dilo antes de calibrar nada.

## 4. Repetir la prueba honesta con AEMET ✅ Hecho

**Resultado: no.** Con AEMET la app llega a 0,624 y la lluvia sola de 29 días a 0,680 (`supera=False`; con ERA5 la lluvia sola da 0,662). Detalle en [AEMET_SIRVE.md](AEMET_SIRVE.md). La app ya usa [varias estaciones por comarca](CINCO_ESTACIONES.md). **Tareas nuevas:** rehacer los días guardados al desplegar (apartado 6 de ese documento) y comprobar los factores de previsión contra previsiones archivadas (apartado 4).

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
