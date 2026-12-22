# Tesis sobre el modelo: qué funciona, qué falla y qué haría

Escrito el 2026-12-22 para discutirlo en equipo. **No hay ningún cambio de modelo en esta rama.** Datos y método: [`HONEST_VALIDATION.md`](HONEST_VALIDATION.md). Documento interno.

## En una frase

La meteorología del motor contiene información real sobre si un año viene bueno o malo, pero la fórmula actual pierde parte de ella y no sabe en qué época estamos tan bien como un calendario.

## Qué funciona

- **Distingue años**, con citas que nunca había visto: 0,590 (IC95 0,558 a 0,624), también solo en otoño.
- **La lluvia manda.** Es lo que más separa los años buenos de los malos, y el motor ya la usa.
- **El tipo de árbol** es buena base para el «dónde».

## Qué creo que está mal

Los puntos 1 a 3 salen de separar el componente dinámico por piezas con las 91 citas de Madrid (pregunta «mismo sitio y fecha, otros años»; 0,5 es azar). Son pistas, no pruebas: los intervalos se solapan.

1. **Convertir a notas pierde señal.** La lluvia acumulada con decaimiento da 0,631 en milímetros y 0,593 después de pasar por su curva de idoneidad. La humedad del suelo pasa de 0,610 a 0,535. Las curvas se saturan: a partir de cierto valor, un año normal y uno excelente reciben la misma nota.
2. **La temperatura del suelo pesa mucho y separa poco los años** (0,534 con el mayor peso, 0,34). Sirve sobre todo para saber la época, y eso lo hace mejor el calendario.
3. **La ventana de lluvia puede ser corta.** La suma de 29 días da 0,662 y la de 45, 0,731. En las citas externas la de 45 también queda por encima, con menos diferencia.
4. **La época no está en el modelo.** Se deduce de la temperatura y la lluvia. Por eso pierde contra un calendario por especie: 0,720 frente a 0,788.
5. **Multiplicar todo hace que un solo factor flojo hunda la nota**, y que el error de cada pieza se propague a las demás.
6. **El «dónde» no mejora al tipo de árbol** (0,595 frente a 0,621, empate). El relieve fino, la orientación y el suelo no han demostrado aportar.
7. **El porcentaje no es una probabilidad.** Un 80 % no significa encontrar setas 8 de cada 10 veces: no hay ausencias con las que calibrarlo. Convendría llamarlo «índice» en la aplicación.
8. **Los estudios publicados hacen una pregunta fácil.** Comparar con días al azar del año premia saber que es otoño.

## Qué haría

**Separar tres preguntas** que hoy están mezcladas:

| Pregunta | Pieza | Tiene que superar a |
|---|---|---|
| ¿Es la época? | Calendario por especie y altitud | Meses fijos |
| ¿Viene bueno este año? | Lluvia y humedad como **anomalía** respecto a lo normal de ese sitio y fecha | Lluvia acumulada |
| ¿En qué sitio? | Tipo de árbol, y solo después relieve y suelo | Solo tipo de árbol |

La nota final sería la época, corregida hacia arriba o hacia abajo por la anomalía. Cada pieza entra solo si supera a su rival, y si no, se queda la regla simple.

- **Empezar pequeño:** dos o tres variables por pieza. Con unos cientos de citas, un modelo grande memoriza.
- **Usar toda España** para época y año, donde no hace falta el ráster. Madrid solo no tiene citas suficientes.
- **Reservar datos antes de ajustar:** por ejemplo, las citas de 2027 y las salidas de campo.
- **Corregir el esfuerzo de búsqueda:** comparar con citas de otras setas del mismo sitio y fecha, que indican que alguien estaba mirando.

## Qué me haría cambiar de opinión

- Que con el histórico real de AEMET el motor supere a la lluvia acumulada: ERA5 suaviza la lluvia de montaña.
- Que las salidas de campo, con ausencias, muestren que los sitios con nota alta dan más setas que otros con el mismo arbolado.
- Que el calendario pierda ventaja al corregir el esfuerzo: puede estar midiendo cuándo salen los aficionados y no cuándo salen las setas.

## Lo que no haría

- Retocar pesos o umbrales con las citas de estas pruebas.
- Añadir variables nuevas (satélite, redes neuronales) antes de superar a las reglas simples.
- Publicar el 0,79 como acierto de predicción.
