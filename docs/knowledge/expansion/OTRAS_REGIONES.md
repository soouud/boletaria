# Comarcas de otras regiones: el plan

1 de enero de 2027. Continúa el [plan de expansión](PLAN_DE_EXPANSION.md), que se quedaba en el centro. **Es un plan: la app no cambia.** Los datos están en [`data/repositorio/`](../../../data/repositorio/README.md).

> **Actualización del mismo día:** Ultzama y Erro ya están [montadas y ocultas](NAVARRA.md). **El mapa suspendió el examen de la ladera** (52 de cada 100) y apareció un fallo que afecta a todo el norte: la fórmula usa las alturas de Guadarrama y da un cero a más de la mitad de las citas. **Antes de abrir ninguna comarca del norte hay que corregir la altitud y *B. aereus*.** Lo que sigue se escribió antes.

> **2 de enero de 2027.** La altitud y *B. aereus* se corrigieron y se examinaron en Baztan y Aralar: **suspende otra vez** (49 de cada 100), y esa vía se cierra. En el norte húmedo el calendario acierta, pero el mapa no sabe qué ladera es mejor ([NAVARRA.md](NAVARRA.md), apartado 9). **Albarracín ya está [montada y oculta](ALBARRACIN.md).**

## 1. En corto

1. **Empezar por Navarra: Ultzama y Erro–Roncesvalles.** Es donde más citas hay de toda España, hay un mapa oficial de cotos que se puede usar en una app de pago, y lo que ya tenemos acierta allí igual que en Guadarrama.
2. **A la vez, Cameros (La Rioja).** Es la más fácil: toca Urbión y sus permisos van por montes enteros con número. Antes hay que enseñar a la app que **los lunes y martes está prohibido**.
3. **Después, Albarracín (Teruel).** Un solo permiso para 40 montes públicos.
4. **Cataluña, más adelante.** Allí hay mucha afición, pero en monte particular las setas son del dueño aunque no haya cartel, hay al menos cinco apps, una gratis y muy completa, y nos faltan sus setas.
5. **País Vasco, cuando alguien consiga los límites.** Cada diputación y cada pueblo pone su norma, y no hay mapa de cotos que bajar.
6. **El repositorio ya está montado:** 54.911 citas de 41 setas, clasificadas por sitio, calidad y licencia; 52 comarcas medidas igual, y 59 fichas de permisos.

**Sporas dice lo mismo sin querer.** Solo pinta cotos en Castilla y León, La Rioja y Navarra, porque son [las tres comunidades que publican dónde están](https://sporas.io/cotos). Donde hay mapa oficial es fácil. Donde no, hay que ir pueblo a pueblo.

![Mapa de las comarcas: primero Ultzama, Erro y Cameros; después Irati, Roncal, Albarracín y Gredos](img/otras_regiones.png)

## 2. Por qué Navarra

| | Ultzama y Erro | Lozoya, nuestra mejor comarca |
|---|---|---|
| Citas de las 41 setas, a menos de 22 km | **4.015** | 539 |
| De boletus y níscalo, con día y desde 2010 | **442** | 90 |
| De ellas, con el sitio exacto | **350** | 32 |
| Bosque que es monte público | 86 % y 63 % | 64 % |

**Hay algo más importante que abrir mercado.** Nunca hemos podido demostrar que el mapa acierte la ladera, porque en todo el centro solo hay 116 citas de boletus con el sitio exacto. **Dentro de esos dos cotos hay 237.** Es el mejor sitio de España para hacer ese examen.

**Dos cuidados:**
- **Una sola persona apuntó 126 de 324 citas.** En el examen hay que limitar cuánto pesa cada una, o se mediría dónde pasea ella.
- **Son hayedos:** tres de cada cuatro hectáreas. La fórmula conoce el haya, pero en el centro casi no hay y nunca se ha examinado con ella.

## 3. ¿Acierta allí lo que ya tenemos?

**Sí, sin tocar nada.** Es la nota de boletus que da la app hoy, con citas que ningún modelo ha usado para aprender. De cada 100 comparaciones; 50 es echar una moneda al aire.

| Región | Citas | La temporada | Un calendario | El año bueno o malo |
|---|---|---|---|---|
| *Guadarrama (hoy en la app)* | 143 | 78 | 82 | 66 |
| **Navarra** | **355** | **75** | 76 | **65** |
| – Ultzama–Basaburua | 159 | 76 | 76 | **70** |
| – Erro–Roncesvalles | 132 | 73 | 77 | 61 |
| – Baztan–Bidasoa | 56 | 75 | 72 | 65 |
| Aralar | 43 | 77 | 77 | 62, sin demostrar |
| País Vasco | 43 | 76 | 80 | 66 |
| La Rioja y Urbión | 33 | 70 | 72 | 61 |
| Pirineo aragonés | 36 | **83** | 77 | **71** |
| Moncayo | 35 | 78 | 79 | 68 |
| Pirineo catalán | 63 | **79** | 69 | **67** |
| Montseny | 21 | 82 | 81 | 66 |

- **En el año gana al azar en todas menos Aralar.** Es lo que un calendario no sabe hacer.
- **Aragón ya no es la zona floja.** El plan anterior le daba 64 en la temporada, con la fórmula antigua y otra forma de agrupar las citas.
- **Con menos de 60 citas el número puede moverse diez puntos.** Solo Ultzama, Erro y el Pirineo catalán entero dan para fiarse.
- **Del níscalo** ya se sabía: 78 en el norte, 76 en Cataluña y 77 en Aragón, frente a 76 en el centro.
- **No dice nada de la ladera.** Para eso hay que montar el mapa y examinarlo.

Cifras en `data/validation/boletus_por_region.json`; código en `research/exploracion_2026_12/expansion/x6_boletus_por_region.py`.

## 4. Las candidatas, ordenadas

«Público» es la parte del bosque que es monte público, en un cuadrado de 30 km. Las citas son de boletus y níscalo, con día, desde 2010.

| | Comarca | Permiso para quien viene de fuera | Límites | Público | Citas | Dificultad |
|---|---|---|---|---|---|---|
| **1** | **Ultzama** | 7 € al día, 8 kg | Oficiales, CC BY 4.0 | 86 % | 239 | Media |
| **1** | **Erro–Roncesvalles** | 5 € al día, 8 kg | Oficiales, CC BY 4.0 | 63 % | 203 | Media |
| **1** | **Cameros–Cebollera** | 5 € al día, 6 kg | Por número de monte | 85 % | 31 | **Fácil** |
| **2** | **Albarracín** | 5 € al día, 5 kg | [Hecho](ALBARRACIN.md): los 40 montes | 63 % | 31 | **Fácil** |
| **2** | Gredos norte y Tiétar | 5 € al día, 5 kg | Casi todos, en la capa de la Junta | 62 % y 26 % | 40 | **Fácil** |
| **2** | Irati, Salazar y Roncal | Uno por valle, precios sin encontrar | Oficiales, CC BY 4.0 | 51 % y 58 % | 48 | Media |
| **3** | Ezcaray–Demanda | No hace falta, 3 kg | Sin coto | 91 % | 3 | Fácil, pero sin citas |
| **3** | Mosqueruela y Maestrazgo | 5 o 6 € al día | 25 montes: falta la lista | 39 % | 7 | Media |
| **3** | Jacetania | Uno por valle | Por número de monte | 86 % | 47 | Media |
| **3** | Moncayo | **Las fuentes se contradicen** | – | 63 % | 69 | Una llamada lo aclara |
| **4** | Cerdanya | No se ha encontrado ninguno | – | 57 % | 40 | Media |
| **4** | Berguedà y Ripollès | No se ha encontrado ninguno | – | 17 % y 25 % | 163 | Media: casi todo particular |
| **4** | Pallars | Alins y Esterri de Cardós cobran | Por número de monte | 80 % | 58 | Media |
| **5** | Gorbeia, Izki, Aralar | Distinto en cada pueblo | No encontrados | 54 %, 81 % y 64 % | 111 | Difícil |
| **5** | Baztan–Bidasoa | No figura como coto | – | 81 % | 65 | Difícil: no se sabe la norma |
| – | Montseny, Prades, Solsonès | Del dueño | – | 3 %, 11 % y 7 % | 75 | Difícil |
| – | Val d'Aran | Solo residentes o quien duerme allí | – | 83 % | 25 | Difícil |

El resto de España, cribado en `data/repositorio/`. Lo más fácil fuera de esta lista es Almazán (Soria), con un permiso que la app ya explica, la Sierra de Francia y la Serranía de Cuenca. **Extremadura, Cantabria, Asturias, Murcia, Baleares y Canarias no están listas:** o no hay norma clara o depende de cada pueblo.

## 5. La trampa legal de cada sitio

| Dónde | Qué pasa | Qué tiene que decir la app |
|---|---|---|
| **La Rioja** | [Lunes y martes, prohibido](https://www.larioja.org/medio-ambiente/es/gestion-forestal/aprovechamiento-setas/contenido/prohibiciones-generales) salvo festivos. La web exceptúa a los cotos del tope de 3 kg, pero no de esos días | Prohibido esos días en todas partes. Y quitarlos de «¿Cuándo voy?» |
| **Cebollera** | [El permiso es de una zona y un día](https://micocebollera.com/listado-areas-recoleccion.php), con tope de coches y personas. Solo se vende para hoy y los cinco días siguientes | «Elige zona al comprarlo» |
| **Navarra, fuera de los cotos** | El límite general va en **ejemplares** (30), no en kilos | No traducirlo a kilos |
| **Navarra, alrededor de Ultzama** | Basaburua, Imotz, Atez, Odieta, Lantz y Anue no figuran como coto, y puede haber ordenanzas que no hemos encontrado | «Sin confirmar: pregunta en el ayuntamiento» |
| **Erro** | [El permiso de internet hay que imprimirlo](https://www.parquemicologicoerro.com/permisos/): en el móvil no vale | Avisarlo. También se vende en bares y campings |
| **Ultzama** | [El resguardo va en el salpicadero](https://parquemicologicoultzama.com/es/permisos). Sin impresora, vale escribir la fecha y el código | Decirlo así. Nuestro registro decía que había que imprimirlo |
| **Aragón** | Los 3 kg libres no valen en zonas reguladas | Permiso aunque se cojan dos |
| **Cataluña** | En monte particular, las setas son del dueño **aunque no haya cartel** ([Código Civil catalán](https://boe.es/buscar/act.php?id=BOE-A-2006-11130), arts. 541-3 y 542-20; [Ley de Montes](https://boe.es/buscar/act.php?id=BOE-A-2003-21339), art. 36) | «Terreno particular: las setas son del dueño. Pide permiso». Nunca «libre» |
| **Gorbeia** | 2 kg, no 5. La berrea cierra zonas en septiembre y octubre | – |

**Corregido en nuestro registro** (`es_expansion_roadmap.json`): la fecha del decreto de La Rioja, los kilos y el precio de Cebollera, el coto de Ezcaray que no existe, los kilos de Gorbeia, la norma de Navarra, Ordesa y Aigüestortes.

## 6. Qué hay que enseñar a la app

| Qué | Para qué comarca | Tamaño |
|---|---|---|
| **Días de la semana prohibidos,** con los festivos de cada comunidad. En el mapa, el calendario, «este fin de semana» y Recolector+ | Cameros, Ezcaray | **Mediano. Es lo primero** |
| **Leer límites de un fichero oficial,** además de por número de monte | Navarra | Pequeño |
| **Límites en ejemplares** y avisos como «llévalo impreso» o «elige zona» | Navarra, Cebollera | Pequeño: son textos en `permit_rules.yaml` |
| **Aviso de «terreno particular»** que no suene a permiso | Cataluña | Pequeño, pero lo revisa un abogado |
| **Nombres de cada sitio:** hongo beltza, rovelló, cep, rebollón | Todas | Pequeño |
| **Más memoria.** Con diez comarcas, el servidor llegó a 1,6 GB de 2 | A partir de tres más | Subir a 3 o 4 GB, con su coste |
| **Camagroc, rebozuelo, llenega y negrilla** | Cataluña | Grande: cada seta es un estudio. El rebozuelo ya se intentó |

Lo demás ya funciona con mapas de toda España: `scripts/build_zone.py` monta relieve, suelo, bosque, incendios, caminos, nombres y tiempo.

## 7. El orden que propongo

| Cuándo | Qué | Se sigue si… |
|---|---|---|
| **Enero y febrero** ✅ | **[Hecho](NAVARRA.md): suspende.** Montar **Ultzama y Erro sin publicarlas.** Examinar por primera vez si el mapa acierta la ladera, limitando cuánto pesa cada persona | Acierta más que «cualquier hayedo», con todo el margen por encima del azar. **Si no, también es una respuesta:** el mapa se seguirá contando como hasta ahora |
| **Febrero** ✅ | **[Hecho](CAMEROS.md).** Enseñar a la app los **días prohibidos.** Montar **Cameros** | Un lunes de octubre, la app dice «hoy no» en todas las pantallas |
| **Marzo** | Llamar o escribir a los cotos y comprobar precios de 2027 | Tenemos confirmados los permisos de las tres |
| **Abril a junio: beta** | Nada nuevo a la vista. Preguntar a los invitados qué sierra echan de menos | – |
| **Julio y agosto** | Publicar las tres con el aviso de «nueva». Empezar **Albarracín** | La beta va bien. Nada de esto debe retrasarla |
| **Otoño de 2027** | Lanzamiento con 13 comarcas | – |
| **2028** | Gredos norte, el resto de Navarra y **decidir Cataluña** con números de verdad | Hay al menos 143 clientes, lo que hace falta para sostenerse |

**Las condiciones para abrir una comarca no cambian:** permisos claros o aviso de que no se saben, 65 de cada 100 con las citas de allí, y alguien del sitio que mire el mapa.

**Por qué no Cataluña antes.** Es el mercado más grande y el más lleno. Nuestra mejor baza, los permisos, allí pesa poco: casi no hay cotos. Entrar bien pide cuatro setas nuevas, el visto bueno de un abogado y el permiso del servicio de meteorología, cuya [conexión directa prohíbe ceder los datos](https://apidocs.meteocat.gencat.cat/documentacio/acces-ciutada-i-administracio/).

## 8. ⚠️ Antes de cobrar: las citas de iNaturalist

**Sus condiciones prohíben entrenar con sus datos modelos de uso comercial,** sin excepción visible para los de licencia libre ([condiciones](https://www.inaturalist.org/pages/terms), leídas en el buscador: la página no se deja abrir desde aquí). Por otro lado, el autor de cada cita la dio con licencia libre y GBIF la reparte así. **No está claro quién gana,** y lo tiene que decir un abogado.

**Nos afecta.** El modelo que decide la mitad de la fecha de los boletus aprendió de 1.039 citas libres, y una parte son suyas. No sé cuántas exactamente. De las 2.986 citas libres de boletus que hay desde 2009 en los cuatro países de donde salieron, 553 son de iNaturalist.

**Tiene arreglo:** volver a entrenarlo sin ellas. Quedan 2.433 de esas 2.986, y el sur de Francia suma otras 660 de 1975 a 2008. Sería la versión 2, con su examen, y la actual se quedaría hasta que apruebe.

**Mientras tanto:** en el repositorio están aparte, en `en_duda_inaturalist.csv`. En `data/training/` hay otras 172 marcadas con `es_inaturalist`: no conviene entrenar con ellas.

## 9. A quién pedir datos

El 90 % de las citas que no podemos usar para aprender son de cuatro entidades. **Un sí de Aranzadi y otro del banco catalán valdrían más que cualquier modelo nuevo.** Los correos siguen aplazados hasta que la app sea oficial.

| Quién | Qué tiene | Para qué serviría |
|---|---|---|
| **Sociedad Aranzadi** | 30.361 citas de setas del País Vasco y Navarra | Aprender de Navarra |
| **FungaCAT** (Generalitat) | 50.574 de Cataluña | Aprender de Cataluña y de sus setas |
| **Parque de Ultzama** | Parte semanal con la producción estimada | El mejor examen del «cuándo» fuera de Soria |
| **CTFC** (Solsona) | Parcelas pesadas cada semana desde 1997 | Examinar cuánto sale, no solo si sale |
| **Observation.org** | 13.593 de nuestras 41 setas | Casi toda Navarra |

Series que ya están publicadas y conviene bajar: [Bielefeld](https://zenodo.org/records/17881359) (*B. edulis* contado cada día, 2015–2024) y [La Chanéaz](https://datadryad.org/dataset/doi:10.5061/dryad.fxpnvx10p) (Suiza, 1977–2006).

## 10. Lo que enseña Sporas

- **Cubre toda la Península, pero no baja a la ladera.** Lo dice su propia web: orienta «a escala de comarca o valle».
- **Enseñar cotos gratis ya no es una novedad.** Lo hacen Sporas, Mykko, MicoLoc y Micocyl. No conviene venderlo como tal.
- **Lo que no hemos visto en nadie:** permiso y condiciones en la misma ladera, incendios descontados, afluencia y un asistente que responda por sitio, día y permiso.
- **No se puede copiar nada suyo.** Sus condiciones prohíben sacar sus datos y usar programas para ello. Aquí solo se han leído cuatro páginas públicas y no se ha guardado ninguna tabla.

## 11. Lo que tienen que hacer personas

1. **Abogado:** iNaturalist y el aviso de monte particular en Cataluña.
2. **Ayuntamiento de Ultzama** (646 184 263) y **Erro:** precios de 2027, zonas que quedan fuera y si dejarían usar su parte semanal.
3. **Villoslada** (941 468 002) **y Lumbreras** (941 468 131): si el permiso vale también en La Pineda, Dehesa de las Matas y Terrazas.
4. **Tarazona:** si el Moncayo exige permiso. Puede subir varios puestos.
5. **Alguien que coja setas en Ultzama o Erro** y mire el mapa antes de publicarlo.

## 12. Límites

- **La parte legal está comprobada a medias.** De 59 fichas, 14 se han leído en la web oficial y 9 en la propia norma. Las demás vienen del buscador, de prensa o están sin comprobar, y lo dice cada una. `www.navarra.es` no respondió.
- **El mapa de cotos de Navarra es de enero de 2020.** Hay que contrastarlo antes de publicar.
- Que una comarca no figure como coto no prueba que no lo sea. **En el monte manda el cartel.**
- Los círculos de 22 km se tocan entre sí: las citas de cada comarca dependen de dónde se puso el centro.
- El porcentaje de monte público puede quedarse corto en Navarra, el País Vasco y Cataluña, porque esa capa no trae todos los comunales.
