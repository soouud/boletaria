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

AUC emparejado: 0,5 es azar. IC95 agrupando por años completos, porque las citas de un mismo otoño comparten meteorología. Meteorología ERA5 2010–2026, sin AEMET. Repetida después con AEMET: [resultados](AEMET_SIRVE.md).

**1. Citas que el modelo nunca vio** — `scripts/run_external_validation.py`. 223 citas GBIF del centro de España, fuera del fichero de Madrid, terreno neutro.

| Pregunta | Modelo | Rival | Diferencia (IC95) | Lectura |
|---|---|---|---|---|
| Cuándo: mismo sitio y fecha, otros años | 0,590 (0,558 a 0,624) | azar: 0,5 | | **Hay señal** |
| La misma, solo otoño | 0,590 (0,530 a 0,646) | azar: 0,5 | | **Hay señal** |
| La misma | 0,590 | lluvia de 29 días: 0,622 | −0,032 (−0,116 a +0,056) | Empate |
| Todo el año | 0,720 | calendario aprendido en Madrid: 0,788 | −0,068 (−0,117 a −0,023) | Pierde |
| Todo el año, calendario × modelo | 0,784 | el mismo calendario: 0,788 | −0,004 (−0,038 a +0,030) | Empate |

**2. Las 91 citas de Madrid con las que se ajustó** — `scripts/run_honest_validation.py`.

| Pregunta | Modelo | Rival | Diferencia (IC95) | Lectura |
|---|---|---|---|---|
| Cuándo: mismo sitio y fecha, otros años | 0,592 (0,507 a 0,657) | lluvia de 29 días: 0,662 | −0,071 (−0,161 a +0,044) | Empate |
| Dónde: misma fecha, otros puntos (píxel) | 0,595 | solo tipo de árbol: 0,621 | −0,026 (−0,101 a +0,031) | Empate |
| Todo el año | 0,772 | calendario: 0,857 | −0,085 (−0,155 a −0,005) | Pierde |

**Conclusión:** el motor distingue años buenos de malos, también con datos nuevos, pero todavía no demuestra más que sumar la lluvia de un mes. El calendario predice mejor la época.

**Corrección:** la primera versión de este documento decía que el modelo era peor que la lluvia y que no tenía señal en otoño. Agrupaba por día y no por año, y con más citas ninguna de las dos cosas se sostiene.

### Por qué no contradice los AUC de 0,79 de los estudios anteriores

La validación LOYO del repo deja un año fuera **al ajustar los parámetros**, y eso está bien hecho. Pero la pregunta que puntúa es distinguir el día de la cita de **días al azar del mismo año**. Acertar que en octubre hay más setas que en febrero ya da una nota alta. Esta prueba obtiene un valor parecido con esa pregunta (0,772), y un calendario sin meteorología saca 0,857. La tabla de modelos no incluía un calendario por especie como rival.

### Límites

Citas de aficionados, con más gente en el campo cuando ya se sabe que hay setas; sin AEMET; fuera de Madrid, sin terreno real; el «dónde» solo se ha probado en Madrid.

**Criterio para cambiar el modelo:** un cambio se acepta si su IC95 frente al rival queda por encima de 0 en datos no usados para ajustarlo. No reajustar umbrales mirando estas tablas: si se usan para ajustar, dejan de servir como prueba.

Tareas pendientes, con órdenes: `TAREAS_COLABORADOR.md`.
