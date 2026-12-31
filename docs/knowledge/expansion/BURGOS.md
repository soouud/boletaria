# Pinares de Burgos

31 de diciembre de 2026. Comarca nueva: Quintanar, Canicosa, Regumiel, Vilviestre, Palacios, Neila, Huerta de Arriba y parte de Valdelaguna.

## 1. En corto

- **427 km², 35.200 ha de bosque, tres cuartas partes de pinar.** Continúa Pinares de Urbión hacia el oeste.
- **Cada pueblo tiene su permiso, y el de uno no vale en otro.** Recolector+ lo explica.
- **En Quintanar y Palacios no hace falta permiso** hasta 3 kg al día.
- **No se puede comprobar si el mapa acierta:** solo hay 4 citas de boletus y níscalo. La app avisa de que es nueva.

## 2. Quién da el permiso

![Mapa de permisos de Pinares de Burgos](img/burgos_permisos.png)

| Coto | Dónde | Precio para quien viene de fuera | Cómo se saca |
|---|---|---|---|
| Montes de Soria (`PMSO-50001`) | Canicosa y Regumiel | 10 € dos días | [Por internet](https://asociacionmontesdesoria.com/permiso-de-recoleccion-de-setas/) o en comercios |
| Demanda–San Millán (`BU-50017`) | Seis montes de Valdelaguna | 10 € al día, 15 € dos días, 60 € la temporada | [Por internet, en Micocyl](https://www.micocyl.es/areas/demanda-san-millan) |
| Pinares de Urbión (`SO-50001`) | Duruelo | 10 € dos días, 30 € siete | [Por internet](https://www.pinaresdeurbion.es/licencias/) |
| Huerta de Arriba (`BU-50059`) | Su término | 10 € al día, 40 € la temporada | En bares y tiendas, 947 569 579 |
| Vilviestre (`BU-50011`) | Su término | **Sin confirmar** | Ayuntamiento, 947 390 651 |
| Neila (`BU-50013`) | Su término | **Sin confirmar** | Ayuntamiento, 947 395 464 |
| Ledanías (`BU-50026`) | Entre Salas y Palacios | **Sin publicar** | Preguntar en Salas de los Infantes, 947 380 021 |
| Pinares Sur (`BU-50004`) | Hontoria | **Sin publicar** | Consorcio de pueblos |

**Fuera de los cotos** manda el [Decreto 31/2017](https://bocyl.jcyl.es/boletines/2017/10/09/pdf/BOCYL-D-09102017-1.pdf), artículo 13: hasta 3 kg por persona y día, para casa y sin permiso, si no hay carteles de coto o de reserva.

**Sin confirmar (5 % del bosque):** Rabanera del Pinar, el monte Patria de Valdelaguna y la esquina de La Rioja. La app dice que no se dé por permitido.

## 3. Lo que descubrí por el camino

**El mapa de cotos de la Junta no los trae todos.** Faltan los que gestiona Micocyl. Demanda–San Millán ocupa aquí 2.800 ha y no estaba: sin mirarlo, la app habría dicho «sin permiso» donde hace falta. Se ha resuelto como en Segovia: son seis montes enteros del catálogo público, y basta con su número. **El mapa de Micocyl no se ha copiado.**

**Hay que hacer esta comprobación en cada comarca nueva de Castilla y León.**

## 4. Qué lleva

| Pieza | De dónde sale |
|---|---|
| Relieve, carreteras y nombres | IGN |
| Árboles | Mapa Forestal de España |
| Suelo | Instituto Geológico. Casi todo ácido: solo un 5 % en caliza |
| Tiempo | Cinco estaciones de AEMET. La de Palacios está dentro; la siguiente, a 16 km |
| Heladas | Corrección propia de −1,9 °C: se detecta el 50 % en vez del 18 % ([detalle](../meteo/HELADAS.md)) |
| Mezcla de los boletus | El modelo congelado, sin tocarlo |

Se rehace con `scripts/build_zone.py burgos_pinares` y sus pasos. **La temporada sale con sentido:** casi nada en mayo, lo mejor de finales de septiembre a noviembre y nada a mediados de diciembre.

## 5. Límites

- **Los precios son de hoy.** Hay que repasarlos cada septiembre en `config/permit_rules.yaml`: de ahí salen el mapa y las respuestas de Recolector+.
- Un ayuntamiento puede haber creado un coto después. En el monte manda el cartel.
- No he hablado con ningún ayuntamiento.
