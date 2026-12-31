# Colmenillas: resultado de la investigación

31 de diciembre de 2026. **Estudio, no cambia la app.** El método y el mínimo para aprobar se escribieron antes de medir.

## 1. Conclusión

- **Cuándo salir: aprueba.** Es la primera seta nueva que pasa el examen.
- **Dónde: no.** Ningún mapa de los que tenemos dice en qué sitio buscar.
- **Seguridad: es lo que más pesa.** Crudas o poco hechas son tóxicas, y su confusión más peligrosa sale en los mismos meses.
- **Recomendación: no ponerla en el mapa.** Estudiar un **aviso de temporada por comarca**, sin señalar sitios, y solo si lo aprueba un micólogo.

## 2. Qué se probó

Dos recetas, ajustadas con 220 citas de licencia libre de fuera del centro:

1. **Por fecha:** época × lluvia × temperatura, como el níscalo.
2. **Por calor acumulado:** cuenta cuánto se ha calentado el suelo desde enero. Viene de [un estudio de cinco años en Misuri](https://doi.org/10.1016/j.mycres.2007.01.007) (PubMed), donde salían antes en las primaveras cálidas y eran más abundantes si había llovido fuerte en los 30 días anteriores.

**Ganó la de la fecha,** con la lluvia de los últimos 29 días, muy parecido a los 30 de Misuri. Se eligió sin mirar el centro.

| La regla | |
|---|---|
| Época | Mejor a mediados de abril |
| Lluvia que cuenta | Últimos 29 días. Más lluvia nunca baja la nota |
| Temperatura ideal | 8,6 °C de media en 20 días |

## 3. El examen en el centro

134 citas, de unas 100 personas. 0,50 es azar.

| ¿Distingue el día de la cita de…? | Regla | Solo calendario |
|---|---|---|
| Días con gente en el campo | 0,86 | 0,85 |
| **Días con buscadores de setas** (mínimo 0,65) | **0,91 ✔** | 0,92 |
| **La misma fecha de otros años** (mínimo: más que el azar) | **0,67 ✔** | 0,55 |

**No hay que emocionarse con el 0,91.** Casi todos los buscadores salen en otoño, y separar abril de octubre es fácil. Si se comparan solo días de marzo a mayo, la regla da 0,72 y el calendario 0,75.

**Lo que aporta el tiempo es el año:** decir si esta primavera viene buena o mala. Ahí el margen va de 0,54 a 0,78.

**Año a año, en Lozoya:** las dos primaveras que peor puntúa, 2017 y 2023, son de las que menos citas tienen: 2 y 1. Es una pista, no una prueba. Sin esos dos años, la relación casi desaparece (de 0,43 a 0,20).

**La altitud cuenta.** La mitad de las citas son anteriores al 7 de abril por debajo de 700 m, y al 2 de mayo por encima de 1.100 m. La regla solo lo recoge en parte.

## 4. Dónde

35 citas precisas en el centro.

| ¿Qué separa los sitios de colmenillas? | De otras setas cercanas | De puntos al azar |
|---|---|---|
| Árbol de ribera (fresno, chopo, sauce…) | 0,58 | 0,58 |
| Fondo de valle | 0,51 | 0,59 |
| Más bajo | 0,65 | 0,53 |
| Sin árbol en el mapa | 0,52 | 0,41 |

- **«Más bajo» llega al mínimo de 0,60 que me puse, pero no lo doy por bueno.** Solo dice que quien busca otras setas sube más. Frente a un punto cualquiera no separa nada.
- **La ribera es una pista real pero pequeña:** 1 de cada 5 colmenillas, cuando en puntos al azar es 1 de cada 25.
- **Una de cada cuatro** está donde el mapa forestal no pone árboles. La app daría ahí un 0 %.
- **Solo 13 de las 134 citas caen en nuestras ocho comarcas:** Sierra del Rincón, Lozoya, Alto Guadarrama y una en Gredos.
- **Quemados:** solo 1 de 354 citas españolas con notas los menciona. No se ha podido estudiar.

## 5. Seguridad

- **Crudas o poco hechas hacen daño.** En Montana, en 2023, un restaurante las sirvió crudas en sushi y a medio hacer: [51 enfermos, 3 hospitalizados y 2 muertos](https://www.cdc.gov/mmwr/volumes/73/wr/mm7310a1.htm). El riesgo era mayor con las crudas. Cocinarlas lo reduce, pero no hay garantía completa.
- **En España solo se pueden vender tratadas:** así lo dice el [Real Decreto 30/2009](https://boe.es/buscar/act.php?id=BOE-A-2009-1110), parte C de su lista.
- **La confusión peligrosa es *Gyromitra*, que puede matar** y está prohibida para la venta. En el centro hay 76 citas y **67 son de marzo a mayo, justo cuando salen las colmenillas.** Al revés que con el rebozuelo, aquí la época no ayuda.
- **Vision no reconoce ninguna de las dos.**

## 6. Qué haría

1. **Primavera de 2027: prueba a ciegas.** Queda congelada la regla y se guarda su nota cada día sin enseñarla. En junio se compara con las citas nuevas.
2. **Preguntar en la beta** a los invitados si han visto colmenillas, y si han salido sin encontrarlas.
3. **Micólogo.** Sin su visto bueno sobre *Gyromitra* y la cocción, no se publica nada.
4. **Primavera de 2028, si todo va bien: aviso de temporada.** Algo como «En Lozoya, buenas condiciones para colmenillas esta semana», con el aviso de cocinarlas bien siempre delante. **Sin mapa ni porcentajes por ladera.**

**Una duda sobre el aviso:** animar a buscar una seta peligrosa sin poder ayudar a reconocerla es una decisión vuestra, no del modelo. No avisar también es una opción razonable.

## 7. Límites

- No se han separado las especies de colmenilla, que viven en sitios distintos.
- El examen usa días de cita, no cantidades.
- El tiempo es el de ERA5, en cuadros de unos 25 km.
- En la beta habrá unas 12 citas nuevas del centro. La prueba a ciegas dirá poco por sí sola: hará falta más de una primavera.
- Las citas de licencia no comercial solo se han usado para examinar.

Cifras y regla congelada en `data/validation/colmenillas_when_study.json`; código en `research/exploracion_2026_12/colmenillas/`.
