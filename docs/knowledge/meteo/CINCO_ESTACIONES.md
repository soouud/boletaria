# Varias estaciones por comarca

2026-12-22. **Este cambio sí está en la app.** Cada comarca lee cuatro o cinco estaciones de AEMET y las mezcla, en vez de fiarse de una.

## 1. Qué se gana

Examen: 484 «comarcas ficticias» en montañas de España, con una estación escondida a 4–10 km del centro. Se compara lo que da cada método con lo que esa estación midió de verdad.

| Error medio | ERA5, sin estaciones | Una estación (antes) | **Cinco (ahora)** | Cambio, y margen |
|---|---|---|---|---|
| Lluvia de 30 días en otoño | 22,6 mm | 19,7 mm | **16,0 mm** | −19 % (−23 a −15) |
| Temperatura media | 1,27 °C | 1,21 °C | **0,99 °C** | −18 % (−20 a −16) |
| Temperatura mínima | 2,09 °C | 1,90 °C | **1,60 °C** | −16 % (−19 a −13) |

Gana a la estación única en 8 de cada 10 casos. En los 221 del centro de España el resultado es parecido: lluvia de 18,1 a 14,2 mm.

**No mejora los aciertos de setas de la fórmula actual.** Vuestra prueba honesta da 0,62 con cinco estaciones, 0,63 con una y 0,59 sin ninguna: diferencias que pueden ser casualidad. Quien aprovecha el dato es el [modelo nuevo](PROPUESTA_BOLETACULO_2.md).

## 2. Qué cambia en cada comarca

| Comarca | Estación única (mm/año) | Mezcla (mm/año) | Diferencia |
|---|---|---|---|
| **Ávila y Gredos** | Ávila capital, 425 | 746 | **+76 %** |
| **Pinar Grande** | Soria, 575 | 759 | **+32 %** |
| **Sierra del Rincón** | Buitrago, 526 | 684 | **+30 %** |
| **Segovia** | Segovia, 486 | 624 | **+28 %** |
| **Sierra Oeste** | Robledo, 472 | 603 | **+28 %** |
| Urbión | Vinuesa, 1.072 | 1.034 | −4 % |
| Alto Guadarrama | Navacerrada, 1.400 | 1.315 | −6 % |
| **Lozoya** | Rascafría, 1.011 | 855 | **−15 %** |

Media de 2016 a 2025; en Robledo faltan muchos días. Las cinco primeras tomaban la lluvia de un pueblo o una ciudad más secos que la sierra. **Los porcentajes de la app cambiarán**: en general, suben donde sube la lluvia.

## 3. Cómo funciona

- Las estaciones están en `config/madrid_zones.yaml`, en `stations`. Para añadir o quitar una basta con editar esa lista.
- **Pesa más la más cercana y parecida en altitud.** 1.000 metros de desnivel cuentan como 30 km.
- La temperatura se lleva a la altitud de `ref_station`, que no cambia. La lluvia no se corrige.
- **Un hueco no es un cero.** Si una estación no mide un día, cuentan las demás. Rozas de Puerto Real, por ejemplo, solo tenía 5 de los últimos 35 días.
- Si una estación falla, la comarca sigue con el resto.

## 4. La corrección de la previsión, reajustada

`config/orographic_calibration.json` corregía la previsión para que se pareciera a la estación única. Con otro objetivo, los factores ya no valían: Gredos recortaba la lluvia prevista un 25 % para parecerse a Ávila capital.

He multiplicado cada factor por la relación entre la mezcla y la estación única, según el viento, con datos de 2016 a 2024. La mínima, con 2025 y 2026. Se mantienen vuestros topes (0,62–1,55 y −2,2 a 1,4 °C).

| Comarca | Lluvia prevista, antes | Ahora |
|---|---|---|
| Lozoya | ×1,08 | ×0,91 |
| Alto Guadarrama | ×1,21 | ×1,14 |
| Rincón | ×0,77 | ×1,01 |
| Pinar Grande | ×0,86 | ×1,15 |
| Urbión | ×1,07 | ×1,03 |
| Segovia | ×0,75 | ×0,95 |
| Ávila y Gredos | ×0,75 | ×1,31 |
| Sierra Oeste | ×1,00 | ×1,00: nunca se calibró |

⚠️ **Falta comprobarlo contra previsiones archivadas.** Es una cuenta, no una nueva calibración: desde esta sesión no podía bajar esas previsiones. `calibrate_orographic_wind_b.py` sigue comparando con una estación y habría que adaptarlo.

## 5. Probado y no probado

- **Probado en directo con AEMET:** las 8 comarcas, 33 días observados cada una, 108 peticiones en 78 segundos y ningún rechazo.
- **Espera del usuario:** si la comarca no está en memoria, 2 segundos en vez de 1,4.
- **No probado:** Open-Meteo en directo a la vez, porque rechazó las peticiones por exceso de uso de esta red. En la prueba, su parte era un tiempo inventado y guardado en una base de datos temporal.

## 6. Al desplegar

Los días ya guardados siguen siendo los de una estación. Para rehacer los últimos 90:

```bash
PYTHONPATH=src python3 scripts/sync_weather_store.py --force-full --lookback 90
```

Tarda algo más que antes: hay una pausa de 6 segundos entre comarcas para no pasar el límite de AEMET.
