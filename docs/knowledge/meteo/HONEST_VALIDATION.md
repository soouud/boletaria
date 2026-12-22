# Meteorología y validación honesta (2026-12-22)

Documento interno. No trasladar estas cifras a páginas ni PDF públicos sin revisarlas antes.

## Reglas del motor meteorológico

- **Observado** = día terminado con al menos 22 de 24 horas de estación, o climatología validada de AEMET (llega unos 4 días tarde y siempre manda). Hoy nunca es observado.
- **Previsión municipal de AEMET: no se fusiona con la estación.** Es para la altitud del pueblo (Cercedilla, ~1.190 m) y no para la del puerto (1.894 m).
- **Altitud:** toda serie lleva su cota de referencia. Al unir series se convierte antes de mezclar (`WeatherHistoryStore.merge_series`).
- **Lluvia y humedad:** la lluvia que mide la estación y no vio el modelo corrige la humedad del suelo y se atenúa cada día, también hacia la previsión.
- **Viento:** siempre media diaria, como la estación.

Tras desplegar estos cambios hay que reparar la base de datos una vez: `PYTHONPATH=src python3 scripts/sync_weather_store.py --force-full --lookback 90`.

## Prueba honesta

`PYTHONPATH=src python3 scripts/run_honest_validation.py` → `data/validation/honest_validation.json`

91 citas GBIF de las 4 comarcas de Madrid (80 episodios), meteorología ERA5 2010–2026 sin AEMET. AUC emparejado: 0,5 es azar.

| Pregunta | Boletáculo | Rival | Diferencia (IC95) |
|---|---|---|---|
| Cuándo: mismo sitio y día del año, otros años | 0,592 | lluvia acumulada 29 d: 0,662 | −0,071 (−0,130 a −0,011) |
| Dónde: misma fecha, otros puntos (píxel) | 0,595 | solo tipo de árbol: 0,621 | −0,026 (−0,072 a +0,018) |
| Todo el año: mismo sitio, fechas al azar | 0,772 | calendario: 0,857 | −0,085 (−0,141 a −0,029) |

- Contra el azar, el «cuándo» sí tiene señal (IC95 0,524–0,662), pero no en otoño por separado (0,550; 0,459–0,648).
- No supera a ningún rival. Es peor que la lluvia sola y que el calendario; en el espacio no se distingue del arbolado.
- Límites: pocas citas, sesgo de observador, sin AEMET, y umbrales del modelo ajustados con estas mismas citas.

**Criterio para cambiar el modelo:** un cambio se acepta si su IC95 frente al rival queda por encima de 0 en datos no usados para ajustarlo. No reajustar umbrales mirando esta tabla.

## Pendiente

1. Repetir la prueba con el histórico AEMET en `data/weather_cache/aemet_historical` (el script lo detecta solo si están las 4 estaciones, incluida `3338`).
2. Recalibrar Sierra Oeste con `3338`; las cifras anteriores usaban `3200`, que es Getafe.
3. Registrar salidas de campo con hallazgos **y** ausencias, fijando la predicción antes de salir.
