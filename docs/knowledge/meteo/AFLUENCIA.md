# Afluencia: qué estimamos, con qué datos y qué falta (2026-12-22)

La app dice si en un punto y un día cabe esperar **poca, media o mucha gente** buscando setas. Va **aparte del porcentaje** a propósito: nadie ha medido cuántas setas quedan tras un sábado, y mezclarlo sería inventar precisión.

## De dónde sale

| Pieza | Valor | Fuente |
|---|---|---|
| Distancia | Cae a la mitad hacia los 10 min a pie; pasada una hora queda en torno al 5 % | 1.241 visitas de 269 personas (GBIF), frente a la superficie de bosque a cada distancia |
| Fin de semana, festivo o puente | × 2,4 | Entre las visitas de GBIF (1,96) y los contadores del Parque Nacional en octubre y noviembre de 2025 (2,95) |
| Lluvia de 5 mm o más ese día | × 0,6 | GBIF comparado con la lluvia (0,53 a 0,75). La llovizna no se nota |
| Mes | Octubre y noviembre = 1; septiembre 0,39; diciembre 0,31; verano 0,1 a 0,4 | Visitas por día en GBIF |
| Minutos a pie | Camino más rápido desde la carretera o calle más cercana | Red viaria oficial de Madrid y de Castilla y León (`access.npz`) |

«1» es estar junto a la carretera un laborable de octubre. **Alta** desde 1,1; **media** desde 0,25. Esos dos cortes son una elección nuestra, no una medida.

- Código: `src/boletus_madrid/model/crowding.py`. Cifras: `data/validation/crowding_study.json`.
- Repetir: `scripts/build_access_layers.py` y después `scripts/run_crowding_study.py`.
- No aparece en zonas prohibidas ni quemadas: «poca gente» no debe sonar a invitación.

## Lo que no sabe

- **No cuenta personas** ni sabe si hay sitio para aparcar.
- Quien publica setas en GBIF no es exactamente quien va a llenar la cesta. En Soria, Ávila y Segovia hay pocas visitas (21 a 72 por comarca), así que la distancia se ha medido sobre todo en Madrid.
- No distingue sitios famosos de sitios iguales pero desconocidos.
- Las pistas forestales no cuentan como acceso en coche. Donde se pueda circular, habrá más gente de la que decimos.
- Los festivos trasladados al lunes se deciden cada año y no están.
- No sabemos cuántas setas menos encuentras cuando hay mucha gente. Es la pregunta importante, y solo la responden datos propios.

## Qué se ha retirado

La fórmula anterior (`estimate_human_crowding`, en `model/integrity.py`) usaba 10 aparcamientos escritos a mano, y tráfico y ocupación fijos. En Soria medía la distancia a Montejo, a más de 85 km. Solo la usan ya los scripts de documentos antiguos.

**Pendiente:** el plan de negocio y otros PDF la presentan como «modelo validado» y «experimento real en la Morcuera». Son salidas de la fórmula, no mediciones. Hay que cambiar esos textos en `scripts/generate_business_plan.py`, `generate_papers.py` y `generate_commitment_paper.py`, y regenerarlos.

## Cómo mejorarlo

1. **Datos diarios de los contadores del Parque.** Permiten comprobar los días de más y menos gente.
2. **Permisos vendidos por día y acotado.** Lo único que cuenta seteros.
3. **Tres toques al volver del monte:** coches en el acceso (0-5, 5-20, más de 20), si había setas cortadas y minutos buscando. Con eso se puede medir cuánto baja el hallazgo. Hoy un «no encontré nada» un domingo baja la nota de ese tipo de ladera aunque la causa sea la gente.

## Borradores para pedir los datos (sin enviar)

**Aplazados:** se enviarán cuando la app sea oficial.

**Al Parque Nacional de la Sierra de Guadarrama (Centro de Investigación, Seguimiento y Evaluación)**

> Asunto: Solicitud de datos diarios de los aforadores para un estudio sobre recolección de setas
>
> Buenos días:
>
> Desarrollamos Boletaria, una aplicación que informa sobre dónde está permitido recolectar setas y con qué permiso. Queremos avisar también de los días y zonas con más afluencia, para repartir mejor las visitas.
>
> Hemos leído su Informe anual de uso público 2025. ¿Podrían facilitarnos los conteos **diarios** por aforador de septiembre a diciembre, de los años disponibles? Nos interesan sobre todo los de La Morcuera, Cotos y Valsaín. No necesitamos ningún dato personal.
>
> Citaríamos la fuente y compartiríamos los resultados con ustedes. ¿Hay alguna condición de uso que debamos conocer?
>
> Gracias por su tiempo.

**A Micocyl y a los ayuntamientos con acotado (Rascafría, Miraflores, Lozoya, El Tiemblo)**

> Asunto: Número de permisos micológicos por día
>
> Buenos días:
>
> Desarrollamos Boletaria, una aplicación que explica a los recolectores qué permiso necesitan en cada monte y enlaza con su página oficial para obtenerlo.
>
> ¿Podrían facilitarnos el **número de permisos por día y acotado** de las últimas temporadas? Solo el total, sin nombres ni ningún dato de los recolectores. Nos serviría para avisar de los días de más afluencia y animar a repartir las visitas.
>
> A cambio, podemos compartirles los resultados y revisar con ustedes la información de su acotado que mostramos.
>
> Gracias por su tiempo.
