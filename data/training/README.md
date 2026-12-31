# Citas para entrenar

Citas de setas de [GBIF](https://www.gbif.org) de España y Portugal, de 1975 a 2009. Se generan con `scripts/build_citation_store.py`.

| Fichero | Qué es | Para qué sirve |
|---|---|---|
| `citas_libres_1975_2009.csv` | 428 citas CC0 y CC BY | **Ajustar** modelos |
| `citas_solo_examen_1975_2009.csv` | El número de GBIF de 1.538 citas no comerciales | **Solo examinar.** El guion baja la cita completa en `data/raw/citas/`, fuera de git |
| `citas_libres_creditos.csv` | A quién hay que citar | Publicarlo si un modelo entrenado con ellas se enseña |

## Reglas

1. **Nunca ajustar con las de «solo examen».** Su licencia no lo permite en un producto de pago sin permiso de sus dueños.
2. **Ya están gastadas como examen** (31-12-2026): los modelos actuales y la regla de las colmenillas se examinaron con ellas. Un modelo entrenado con las libres se examina dejando años fuera, y de verdad con las de 2027.
3. **Pesar la calidad, no tirar citas.** `precision_m` (vacío es «no se sabe»), `tipo` (herbario u observación) y `otras_setas_ese_dia` (9 o más suele ser una excursión con fecha fija). Hasta ahora ninguna de las tres cambia mucho el resultado.
4. **Un ajuste por seta.** Donde hay muy pocas, como la seta de cardo (5) o cada boletus (13 a 33), sumar las de 2010 en adelante.

El sitio va redondeado a 0,01° (1 km) y no hay nombres de personas. Se han quitado las citas sin día exacto, las del 1 de enero, las de sitio peor de 15 km, las compradas o cultivadas y las repetidas.
