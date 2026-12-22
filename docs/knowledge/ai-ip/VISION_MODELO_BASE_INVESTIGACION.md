# Sustituir el modelo base del identificador de setas

22-12-2026. **[V]** = página, repositorio o API abiertos. **[E]** = solo resumen del buscador. **[O]** = opinión o cálculo mío. arXiv, CEUR y huggingface.co están bloqueados aquí: las fichas de Hugging Face son [E]; las licencias [V] salen del repositorio del autor o de `timm`.

## 1. Lo esencial

1. **Recomendado: DINOv2 ViT-B/14** (Apache 2.0, código y pesos), con cabeza y ajuste de los últimos bloques. **Alternativa: DINOv3 ConvNeXt-Base**, misma arquitectura que hoy, licencia propia de Meta que no prohíbe el uso comercial.
2. **Cambiar el modelo no basta: las fotos también tienen un problema de licencia.** `scripts/download_iberian_boletus_dataset.py` (línea 50) acepta `cc0,cc-by,cc-by-nc`, y las fotos retomadas de disco se guardan con la licencia vacía [V]. El manifiesto no está en esta copia, así que no sé cuántas son NC.
3. Con un modelo general **congelado** espero perder acierto frente a hoy. Ajustar los últimos bloques debería recuperar parte. No encontré esta comparación con boletos: hay que medirla.

## 2. Fotos disponibles con licencia abierta

Creative Commons entiende «NC» como no comercial en todas las fases, entrenamiento incluido, aunque admite ser más estricta que la ley ([guía](https://creativecommons.org/using-cc-licensed-works-for-ai-training-2/)) [E]. Usarlas es un riesgo que debe valorar un abogado.

Consulta a la API de GBIF, hoy [V]. «Abiertos» = registros con foto CC0 o CC BY:

| Especie | Con foto | Abiertos | Abiertos ES+PT+FR+IT |
|---|---|---|---|
| B. edulis | 33.448 | 5.827 | 354 |
| B. pinophilus | 2.219 | 586 | 14 |
| **B. aereus** | 1.511 | **153** | 69 |
| B. reticulatus | 6.001 | 958 | 128 |
| **R. satanas** | 1.149 | **233** | 17 |
| C. calopus | 2.551 | 733 | 35 |
| T. felleus | 6.653 | 1.572 | 11 |
| N. erythropus + luridiformis | 6.635 | 1.224 | 129 |
| S. luridus | 7.689 | 1.225 | 55 |
| I. badia | 55.706 | 3.064 | 118 |

La licencia del registro no siempre es la de la foto: dentro de registros «abiertos» aparecieron fotos NC y «todos los derechos reservados». Hay que filtrar **foto a foto**. Cuellos de botella: *B. aereus* (unas 230 fotos abiertas) y *R. satanas* (unas 330). Se cubren con fotos propias, de usuarios con permiso expreso o pidiéndolo a autores.

## 3. Modelos base

| Modelo | Licencia de los pesos | Tamaño | Dato útil | ¿Vale? |
|---|---|---|---|---|
| **DINOv2** S/B/L | Apache 2.0, «code and model weights» ([README](https://github.com/facebookresearch/dinov2)) [V] | 21/86/300 M | iNat 2018, congelado: B 76,3 %, L 79,8 %. **Con registros:** B 73,8 %, L 80,9 % ([ficha](https://github.com/facebookresearch/dinov2/blob/main/MODEL_CARD.md)) [V] | **Sí.** En B, mejor sin registros |
| **DINOv3** ViT y ConvNeXt | Propia: uso, modificación y distribución gratis, sin cláusula no comercial; al distribuir hay que incluir y mantener la licencia; excluye usos militares; Meta puede cambiarla ([texto](https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md)) [V] | ConvNeXt T/S/B 29/50/89 M; ViT-B 86 M | iNat 2021: 89,8 % el de 7.000 M, frente a 86,1 % de DINOv2-g [E]. No hallé cifra de los pequeños | **Sí**, leyendo la licencia |
| **SigLIP 2** (y SigLIP) | Apache 2.0, código y modelos ([big_vision](https://github.com/google-research/big_vision)) [V] | B ≈ 93 M | SigLIP L, hongos sin entrenar: 36,9 %; Rare Species: 47,6 % ([tabla](https://imageomics.org/bioclip-2/)) [V] | Sí |
| **OpenCLIP ConvNeXt-B (LAION-2B)** | MIT en la ficha original [E] | 89 M | CLIP L, hongos sin entrenar: 7,6 % [V] | Sí, tercera opción |
| **BioCLIP 2** | MIT [V código, E ficha] | ViT-L, 304 M | Hongos sin entrenar: **83,8 %**; Rare Species: 76,8 % [V] | Riesgo medio |
| BioCLIP 1 / 2.5 | MIT [E] | ViT-B / ViT-H | Hongos, el 1: 40,9 % [V] | Riesgo medio; el 2.5, enorme |
| ConvNeXt v1 (ImageNet) | Código MIT; `timm` marca Apache 2.0 [V] | 89 M | Base original del modelo actual | Zona gris |
| **ConvNeXt V2** | **CC BY-NC** en los preentrenados y ajustados con ImageNet ([README](https://github.com/facebookresearch/ConvNeXt-V2)) [V] | 89 M | – | **No** |
| EVA-02 | MIT ([licencia](https://github.com/baaivision/EVA/blob/master/LICENSE)) [V]; preentrenado con ImageNet-22k [E] | 86 M | iNat 2021: 92,05 % la versión L ajustada, que es NC [E] | Zona gris |
| **ViT ajustados a iNat 2021** (`timm`) | **CC BY-NC 4.0** [E]; los datos exigen uso no comercial ([términos](https://github.com/visipedia/inat_comp/tree/master/2021)) [V] | 304 M | 91,5 % [E] | **No** |
| EUPE ConvNeXt | No comercial [V, `timm`] | 29–89 M | – | **No** |

Otro candidato, `mlgraham/species-classifier-fungi` (341 hongos, Apache), es pequeño y está entrenado con iNat 2021 [E]: arrastra el problema de esos datos.

**BioCLIP.** Los pesos son MIT, pero el propio proyecto declara CC BY-NC 4.0 para la descarga de GBIF que usó (mayo de 2024) [V]. Además, nuestras fotos de prueba salen de iNaturalist y podría haberlas visto ya: su nota saldría inflada. Úsalo como referencia interna, no como producto [O].

**ImageNet.** ImageNet se cedió solo para investigación. `timm` dice que «no está claro» qué supone para los pesos, recomienda asumir que hereda esa licencia y consultar a un abogado ([README](https://github.com/huggingface/pytorch-image-models#licenses)) [V]. Otros sostienen que los pesos no son una copia de las fotos; es más limpio evitarlos [O].

## 4. Qué dicen los trabajos sobre hongos

- **Modelo general congelado o ajustado.** En plantas, con DINOv2-B exacto y 7.806 especies: solo cabeza, 63,7 %; ajustado entero, 75,9 % ([PlantCLEF 2024](https://arxiv.org/pdf/2509.15768)) [E]. Es la mejor pista de lo que se deja sobre la mesa: **unos 12 puntos**, aunque con 11 clases la diferencia debería ser menor [O].
- **Muy pocas fotos (menos de 5 por especie).** En FungiTastic, entrenar BEiT da 11 %; DINOv2 congelado, 17,9 %; BioCLIP congelado, 21,8 % ([artículo](https://arxiv.org/html/2408.13632v3)) [E].
- **Conocer hongos ayuda más que el tamaño.** En FungiCLEF 2025 (acierto entre 5), BioCLIP base congelado logró 54,7 % frente a 49,3 % de un CLIP general mucho mayor; ajustado, 58,5 % ([repositorio](https://github.com/abtraore/Prototype-Network-FungiCLEF25)) [V]. El ganador combinó modelos congelados y dice que BEiT de FungiTastic + DINOv2-B rinde casi como los cuatro ([repositorio](https://github.com/Jack-Etheredge/fungiclef2025)) [V].
- **FungiCLEF 2024.** Ganó un único Swin V2 con metadatos, entropía para lo desconocido y reordenación por toxicidad [E]. DINOv2 congelado con metadatos dio 78,4 % fuera de plazo [E].
- **Resolución.** DanishFungi, ViT-B: 70,3 % a 224 px y **76,1 % a 384 px** ([tablas](https://github.com/picekl/DanishFungiDataset)) [V].
- **Fotos por clase.** No encontré una curva para hongos. En especies marinas, con 10–20 etiquetas basta una cabeza lineal; con cientos por clase, LoRA suele ganar, y el ajuste completo de DINOv2 tiende a memorizar [E]. Regla práctica [O]: 100–300 fotos, cabeza; 300–1.000, LoRA o últimos 2–4 bloques; por encima, probar más capas.

## 5. Reducir el error peligroso

**Lo que ya dicen nuestros informes [V].** Hay 16 fallos de 585 (2,7 %; intervalo del 95 %: 1,7–4,4 %). El filtro al 0,08 los baja a 3, pero veta 188 comestibles y el acierto cae a 78,35 %. Tres avisos:
- El recuento omite 6 *N. erythropus* (tóxico en crudo) y 1 «otra» dados por comestibles: son **23**.
- *T. felleus* causa **10 de los 16** (5 hacia *I. badia*, 4 hacia *B. reticulatus*): es donde más rinde añadir fotos de poros y pie.
- Cero fallos en 585 fotos solo demostraría que la tasa real es inferior a ~0,5–0,65 %. No permite decir «seguro».

**Por orden de rendimiento:**
1. **Varias fotos del mismo ejemplar.** La mayor mejora publicada: promediar las fotos de cada observación sube ViT-B de 70,3 a **79,5 %** y ViT-L de 78,9 a 85,9 % ([DanishFungi](https://github.com/picekl/DanishFungiDataset)) [V]. Pedir sombrero, poros, pie y corte. Para el peligro, usar el **valor máximo** entre fotos, no la media [O].
2. **Abstenerse en vez de cambiar de etiqueta.** El filtro actual convierte comestibles en tóxicas. Mejor tres salidas: grupo probable, «no lo sé, haz otra foto» y «posible tóxica». En el informe v1, apartando el 20 % más dudoso, el acierto subió de 85,2 a 91,7 % [V].
3. **Metadatos.** Hábitat, mes y sustrato suman 2,5 puntos en ViT-L y 3,6 en ViT-B; el mes solo, 0,7–1,3 [V]. Altitud: sin cifra encontrada. Deben poder subir la alarma, **nunca bajarla** [O].
4. **Especie fuera de lista.** Hoy «otras» se entrena con solo 5 especies [V], así que su 98,7 % es engañoso. Añadir 40–60 especies: otros *Rubroboletus*, *Caloboletus radicans*, *Leccinum*, *Suillus*, *Xerocomus*, *Amanita* y fotos sin setas. Encima, medir la distancia a las fotos conocidas más cercanas: es lo que mejor funciona con DINOv2 en un estudio general [E]. Los autores de FungiTastic avisan de que sigue siendo difícil [E].
5. **Pérdida asimétrica (×5):** mantenerla; la solución ganadora de 2023 usaba una pérdida tóxica/comestible ([código](https://github.com/RenHuan1999/FungiCLEF2023-UstcAIGroup)) [V].

## 6. Receta para el Mac M4 Pro (24 GB)

**No encontré medidas en M4 Pro.** La más cercana: M3 Pro, ResNet-50, 50,6 fotos/s entrenando ([prueba](https://github.com/Ruturaj-Vasant/imagenet-performance-benchmark)) [V]. Escalo por operaciones y supongo que el M4 Pro rinde entre 1 y 1,8 veces eso. **Todo lo que sigue es [O], error posible de ×2:**

| Tarea | Estimación |
|---|---|
| Extraer características, 26.000 pasadas, DINOv2-B a 224 | 10–20 min |
| Entrenar la cabeza ya extraída | < 1 min (hoy: 27 s [V]) |
| Últimos 4 bloques, 11.400 fotos × 10 vueltas, 224 px | 1–2 h |
| Igual a 336 px | 2,5–4,5 h |
| Paso previo: 50.000 fotos de hongos × 5 vueltas | 2,5–4,5 h |

**Memoria:** ViT-B con lote de 16–32 debería caber; si no, lote de 8 acumulando. Empezar en precisión completa.

**Producción.** El modelo actual tarda 336 ms por foto en el ordenador de pruebas [V]. Por operaciones, DINOv2-B a 224 costaría ×1,5 (~0,5 s), a 336 px ×3,3 (~1,1 s) y un ViT-L ×5,3 (~1,8 s). El servicio tiene 2 CPU y podría ir 2–3 veces más lento: **224 px cabe en 2 s; 336 va justo; ViT-L no**. DINOv3 ConvNeXt-Base cuesta lo mismo que hoy. Para el móvil, destilar después a uno de unos 29 M.

### Orden de experimentos

**0. Arreglar los datos (antes de todo).** Licencia, autor y enlace por foto. Separar por **observador**, no solo por observación. Prueba nueva y congelada: observaciones de 2026 y fotos propias, con ≥600 peligrosas y especies que nunca se entrenen.
*Aceptar si:* ninguna foto sin licencia; ≥300 abiertas por clase o plan para las que falten.

**1. Comparar cinco modelos congelados, misma cabeza (una tarde).** DINOv2-B, DINOv3 ConvNeXt-B, SigLIP 2 B, OpenCLIP ConvNeXt-B y, como techo, el actual.
*Pasan:* los dos mejores comerciales, si quedan a ≤8 puntos del actual. Diferencias menores de ~2 puntos con 1.640 fotos son ruido: comparar foto a foto (prueba de McNemar).

**2. Fotos abiertas frente a todas.** Mide lo que cuesta quitar las NC.
*Aceptar solo abiertas si:* pierde ≤2 puntos y no suben los fallos peligrosos.

**3. Ajustar los finalistas:** LoRA (rango 8) frente a últimos 2–4 bloques; ritmo de aprendizaje bajo, tres semillas.
*Aceptar si:* gana ≥2 puntos a la cabeza sola en las tres semillas, con igual o menos fallos peligrosos.

**4. Paso previo con hongos,** si aún falta: ajustar primero con 200–500 especies europeas de fotos abiertas y después con las 11 clases. Rehace legalmente lo que aportaba FungiTastic.
*Aceptar si:* suma ≥2 puntos.

**5. Resolución 336 px.**
*Aceptar si:* suma ≥1,5 puntos o quita fallos peligrosos, y tarda <2 s en el servicio real.

**6. Seguridad:** abstención, fuera de lista y varias fotos. Umbrales fijados en validación, nunca en prueba.
*Aceptar si:* ≤3 fallos de 585 con **menos de 188** comestibles apartadas, y ≥90 % de especies desconocidas rechazadas o marcadas.

**Para sustituir el modelo actual:** acierto ≥84 % en la prueba antigua, fallos peligrosos no peores en la nueva (contando *N. erythropus* y «otras») y <2 s. Si no llega, publicar solo el grupo («noble / dudoso / posible tóxico»).

## 7. Sin comprobar

Fichas de Hugging Face (abrirlas y guardar copia de la licencia al descargar); tablas completas de FungiTastic, FungiCLEF, DINOv3 y BioCLIP 2; cuántas de las 11.000 fotos son NC; tiempos y memoria en M4 Pro y en el servicio; rendimiento de estos modelos con boletos ibéricos.
