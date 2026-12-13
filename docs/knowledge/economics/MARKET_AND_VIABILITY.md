# Estudio de Mercado y Revisión Crítica de Viabilidad Económica — Boletaria

> **Ámbito:** Auditoría cuantitativa del plan de negocio actual (`web/negocio.html` y `scripts/generate_business_plan.py`), dimensionamiento de mercado bottom-up (España y Europa), análisis de segmentos B2C/B2B y posicionamiento competitivo de precios.  
> **Reproducibilidad:** Todas las métricas económicas de este documento coinciden al 100 % con [`unit_economics_model.py`](./unit_economics_model.py) y [`scenarios_summary.json`](./scenarios_summary.json).

---

## 1. Resumen ejecutivo de viabilidad

**Veredicto honesto:** Boletaria cuenta con una **diferenciación tecnológica real y defendible** (microtopografía 3D LiDAR 2–5 m, privacidad *zero-leak* con aprendizaje federado `DP-FedAvg`, validación científica LOYO y sinergia con `Recolector+` + visión computacional), pero **el modelo financiero publicado actualmente en `web/negocio.html` y `scripts/generate_business_plan.py` no es viable tal como está proyectado** debido a cinco sesgos críticos:

1. **Sobrestimación de 2,94x a 6,83x en el ARPU B2C neto:** El script actual modela `7,00 €/mes × 12 = 84,00 €/año` por cada usuario Pro, omitiendo que el pase anual publicado cuesta `39,00 €/año` PVP (**`28,61 €/año` netos** tras IVA 21 % y comisión blended del 11,25 % de App Store/Google Play/Stripe) y que un suscriptor mensual en un hobby hiperestacional solo permanece ~2,1–2,4 meses activos (**`12,31–14,24 €/año`** netos).
2. **Ausencia total de estacionalidad en el modelo financiero:** Las proyecciones actuales dibujan una curva monótona de crecimiento mes a mes sin reflejar que el **49,0 % de la demanda anual en España se concentra en octubre y noviembre** y que existe un desplome masivo de bajas en diciembre–enero.
3. **Subestimación del OpEx de equipo y omisión de CAC y seguro de RC:** Proyectar `17.200 €/mes` en el Mes 24 para operar apps nativas iOS/Android, pipeline LiDAR nacional, modelos CV/LLM, integraciones municipales QR y un marketplace escrow B2B es irreal en España (~`6.500 €/mes` coste empresa por ingeniero senior con Seguridad Social).
4. **Riesgo regulatorio y de liquidez en el Marketplace B2B:** El plan asume 280 restaurantes pagando `59 €/mes` todo el año más `2,2 M €` de GMV (`7.857 €/restaurante/año`), obviando las barreras del **Real Decreto 30/2009** (comercialización sanitaria de setas silvestres, trazabilidad formal y registro sanitario RGSEAA/autonómico) y el hecho de que la mayoría de recolectores aficionados no son autónomos ni tienen licencia comercial.
5. **Trampa de CAC «~0 €» con ayuntamientos:** Imprimir códigos QR de una startup privada en permisos oficiales municipales está sujeto a ciclos lentos de contratación/convenio público (6–18 meses) y a principios de neutralidad institucional; sirve como palanca de Año 2–3, pero no como único motor de captación en Año 1.

**Conclusión estratégica:** Boletaria **SÍ puede ser un negocio SaaS rentable y atractivo** (margen bruto > 90 % con infraestructura elástica y `LTV/CAC > 5,0x` en planes anuales), siempre que:
- Priorice la **monetización anual / pase de temporada** (subiendo el Pase Anual de `39 €` a **`44,90 €/año`** para igualar a Sporas.io con mayor valor técnico),
- Desplace el foco B2B de Año 1–2 desde un marketplace de alto riesgo sanitario hacia **SaaS B2B para cotos/ayuntamientos, guías micológicos y turismo rural**, dejando el marketplace para operadores con registro sanitario en Año 2–3,
- Capitalice el proyecto con una ronda realista de **`257.000–314.000 €`** (escenario Base con colchón del 25 %) en lugar de asumir equilibrio operativo en el Mes 16.

---

## 2. Revisión crítica del plan actual (`web/negocio.html` y `generate_business_plan.py`)

### 2.1 Auditoría cuantitativa línea por línea

| Variable / supuesto | Plan actual (`negocio.html` / script) | Realidad contrastada y auditada | Desviación / impacto |
| :--- | :--- | :--- | :--- |
| **ARPU B2C Pro anualizado** | `7,00 €/mes × 12 = 84,00 €/año` (`generate_business_plan.py` L1699) | **Pro Anual (39 € PVP):** `28,61 €/año` netos (`2,38 €/mes`) tras 21 % IVA y 11,25 % comisión blended.<br>**Pro Mensual (7,99 € PVP, ~2,1 m/año):** `12,31 €/año` netos. | **Sobrestimación de 2,94x** frente al pase anual y **6,83x** frente al mensual estacional. |
| **ARR B2C a 13.600 suscriptores (Año 3)** | Implícito en objetivo de `~1,15 M €` ARR total | `13.600 × 31,08 €` (ARPU blended Base neto) = **`422.688 €`** (aprox. `420 k €` frente a `> 900 k €` implícitos). | Brecha de **> 500 k €** en ingresos B2C proyectados. |
| **COGS por suscriptor Pro** | KPI visible: `~0,55 €/Pro/mes`; fórmula en código L1700: `0,42 + 0,55 = 0,97 €/Pro/mes` | Con stack elástico (R2 + L4 serverless + LLM Flash-Lite/Flash): **`~0,16 €/Pro/mes`** en media anual (`~1,88 €/año`), pero exige controlar picos y evitar modelos flagship sin router. | Inconsistencia interna (`0,55` vs `0,97 €`); el COGS real con buena arquitectura es incluso mejor que el plan, pero **solo si es elástica**. |
| **Margen bruto SaaS** | `> 82 %` | **`93,4 %`** en Pro Anual y **`93,9 %`** blended B2C a escala (tras pasar suelo fijo en A1: `71,8 %` -> A2: `89,9 %` -> A3: `92,2 %`). | **Supuesto sólido** y mejorable con Cloudflare R2 y routing LLM. |
| **Break-even infraestructura** | `~100 Pro` (`330 €/mes` a 1.000 MAU) | **`103 suscriptores B2C equivalentes`** (suelo fijo elástico `~250 €/mes` en Base; alcanzado en **M3**). | **Supuesto sólido** para infraestructura base (no para empresa). |
| **Break-even operativo (OpEx completo)** | M16 (`~1.600 Pro + 25 B2B`, con `team_ops = 13.000 €/mes`) | Con OpEx lean realista en España (`15.500 €/mes` A2; `22.500 €/mes` A3) y ARPU neto real: se requieren **`6.376 subs B2C`** (A2) o **`9.256 subs`** (A3) en solo-B2C; en escenario Base el **OCF anual pasa a positivo en Año 3 (`+13.369 €`)** y el EBITDA mensual en **M36**. | **Muy optimista** (desfase de ~18–24 meses en break-even operativo). |
| **Coste de equipo y operación (M24)** | `17.200 €/mes` (incluyendo equipo + GTM + ops) | 3–4 FTE en España (`~6.500 €/mes` coste empresa por senior) + legal/seguro RC + soporte = **`15.500–22.500 €/mes` solo fijo**, más CAC variable (`45–104 k €/año`). | Subestimación estructural de costes de personal y adquisición. |
| **Marketplace B2B (Año 3)** | `280 restaurantes × 59 €/mes × 12` + `9 %` sobre `2,2 M €` GMV (`7.857 €/restaurante/año`) | Temporada de boletus dura 10–14 semanas; RD 30/2009 exige trazabilidad legal y operador autorizado (RGSEAA/autonómico). En Base realista A3: `145` clientes B2B (120 hostelería/turismo a `390 €/año` + 25 cotos a `1.800 €/año`) y `750 k €` GMV (solo vía operadores legales). | **Supuesto más frágil del plan**; alto riesgo legal, logístico y de liquidez. |
| **Permisos Micocyl (referencia mercado)** | «`80.000–90.000` permisos/año en CyL y `> 40.000` en Soria» | En campañas recientes irregulares (2025–2026), Montes de Soria expidió **`16.700–17.700` permisos** (> 55 % de CyL) y el conjunto de Micocyl ronda **`35.000–45.000` permisos/temporada** en años medios (picos históricos altos > 60k–80k solo en otoños excepcionales). | Conviene citar el **rango real por variabilidad climática** (35k–80k), no solo el máximo histórico. |

### 2.2 Supuestos sólidos vs. supuestos frágiles

#### Supuestos sólidos (mantener y potenciar)
- **Propuesta de valor de privacidad (*Two-World* + `DP-FedAvg`):** El secreto de los setales es la mayor barrera psicológica del recolector en España. Resolver la tensión entre mejorar la IA y no revelar comarcas ni pines GPS es una ventaja competitiva genuina frente a apps sociales (*Setasmanía*, *iNaturalist*).
- **Escalabilidad sin licencias cartográficas cerradas:** Basar la infraestructura geoespacial en capas abiertas europeas y estatales (cartografía oficial de alta resolución, redes hidrometeorológicas públicas y observación satelital europea) mantiene el coste de licencias de datos cercano a `0 €` en toda España y gran parte de la UE.
- **Disposición a pagar validada en España:** La existencia de *Sporas.io* (~20.000 usuarios declarados con Pase a `4,99 €/mes` y `44,99 €/año`) y la venta recurrente de miles de permisos micológicos anuales (`5–10 €/día` o `50–85 €/año` por coto) demuestran que el aficionado recurrente ya gasta entre `30 €` y `150 €/año` en su afición.
- **Márgenes brutos altos de software (> 90 %):** A diferencia de plataformas con vídeo o mapas propietarios caros, el coste marginal de servir teselas desde almacenamiento sin *egress* y ejecutar inferencia CV/LLM controlada es muy bajo.

#### Supuestos frágiles u optimistas (corregir de inmediato)
- **Ignorar IVA (21 %) y comisiones de App Store / Google Play (15 %–30 %):** En apps B2C en España, entre un 27 % y un 42 % del precio PVP nunca llega a la caja de la empresa. Todo modelo financiero debe trabajar sobre **ingreso neto ex-IVA y ex-pasarela**.
- **Confiar en suscripciones mensuales de `7,99 €/mes` para sostener ingresos todo el año:** El setero compra en octubre y cancela en noviembre. Como se demuestra en `SEASONALITY_AND_UNIT_ECONOMICS.md`, el plan mensual actual tiene un `LTV/CAC` de apenas `1,14x` en Base (`0,72x` en Conservador).
- **Lanzar un Marketplace B2B/B2C de setas frescas en Año 1:** Bajo el **Real Decreto 30/2009** y el **Reglamento (CE) 178/2002**, los restaurantes deben acreditar factura, origen legal, identificador cualificado responsable del lote y proveedor inscrito/autorizado (RGSEAA o registro sanitario autonómico). Un particular con permiso recreativo (cupo 5–10 kg) **no puede vender legalmente** a un restaurante ni facturar sin alta fiscal/comercial. Además, la logística perecedera `< 24 h` en zonas rurales dispara el coste operativo.
- **Responsabilidad civil por identificación visual (CV):** El informe técnico del propio repositorio (`data/validation/boletaculo_vision_v1_report.json`) muestra que `Boletáculo Vision v1.0` tiene un rechazo de tóxicas del **98,88 %** (2 falsos comestibles sobre 178 muestras peligrosas; `safety_gate_passed: false`). Abrir identificación visual sin superar el 100 % en el *safety gate*, sin un umbral estricto de abstención y sin póliza de Responsabilidad Civil profesional expone a Boletaria a un riesgo legal existencial.

---

## 3. Estudio de mercado: España y expansión Europa (TAM / SAM / SOM)

### 3.1 Fuentes primarias y evidencia empírica contrastada

1. **Europa — Lovrić et al. (2020), *Non-wood forest products in Europe – A quantitative overview* (encuesta a > 17.000 hogares en 28 países europeos):** Aproximadamente el **26 % de los hogares europeos** recolectan productos forestales no maderables (setas silvestres, frutos del bosque y frutos secos), con las setas entre los grupos más recolectados y una fuerte intensidad en el arco mediterráneo (España, Italia, Francia) y Europa Central/Oriental.
2. **Cataluña — Centre d'Estudis d'Opinió (CEO, Generalitat de Catalunya) y CTFC:** Se estiman **~1,2 millones de *boletaires*** (~23 % de la población catalana), de los cuales el **83,5 % (~1,0 millón; ~19,2 % de la población)** se declara buscador habitual (sale más de una vez por temporada). Más del 67 % apoya la regulación sostenible.
3. **Castilla y León — Fundación Cesefor / Micocyl y Montes de Soria (2024–2026):**
   - Impacto económico anual en CyL: **> 65 millones €/año**, desglosados en ~`40 M €` por comercialización y transformación agroalimentaria (`26,3 M €` industria, `13 M €` rentas directas a recolectores) y **`25 M €` en micoturismo**, atrayendo unos **250.000 micoturistas/año**.
   - Permisos emitidos: la red **Micocyl** expide alrededor de **35.000–45.000 permisos en temporadas medias/irregulares** (pudiendo escalar hacia 60.000–80.000 en años excepcionales). En concreto, el **Parque Micológico Montes de Soria** (mayor de España, ~170.000 ha, > 55 % de los permisos de CyL) registró **~16.700 permisos en 2025** y superó los **17.700 permisos a finales de noviembre de 2026** (con > 7.000 micoturistas visitantes).
4. **Resto de España regulado:**
   - **Aragón (Decreto 179/2014):** Regulación autonómica unificada (límite 3 kg/día en libres; permiso obligatorio en parques micológicos vía **MicoAragón** y **Albarracín**).
   - **Navarra (Ultzama, Erro-Roncesvalles), La Rioja (Cameros/Ezcaray), Madrid (Rascafría, Miraflores, Lozoya, Canencia) y País Vasco/Galicia/Andalucía:** Decenas de acotados municipales con tarifas entre `5–12 €/día` y `50–85 €/año`, confirmando una cultura de pago consolidada aunque fragmentada.
5. **Europa (Italia y Francia, mercados prioritarios de expansión Año 3+):**
   - **Italia:** Cultura micológica masiva regulada mediante *tesserino funghi* regional/comarcal de pago (con curso obligatorio en varias regiones), fuerte gasto en permisos y alta siniestralidad en montaña que refuerza el valor de mapas offline/seguridad. Estudios de cadena de suministro estiman que gran parte del mercado fresco (> 90 %) es informal o autoconsumo.
   - **Francia:** Regulación basada en el Código Civil (art. 547: propiedad privada del dueño del terreno; límite de 5 L/persona/día en bosques públicos; multas graves > 10 L hasta 45.000 €), lo que genera demanda clara de geovallas legales y mapas de titularidad forestal.

### 3.2 Dimensionamiento Bottom-Up (TAM / SAM / SOM)

A diferencia del cálculo top-down agresivo del plan actual, construimos el mercado **de abajo arriba (bottom-up)** usando hogares/recolectores reales, adopción digital outdoor y ARPU neto real (`~36,6 €` a `40 €` neto anual B2C + SaaS B2B):

| Nivel | Geografía y universo | Cálculo Bottom-Up (volumen) | Valor económico anual (neto SaaS + B2B) |
| :--- | :--- | :--- | :--- |
| **TAM Europa** | UE-27 + Reino Unido + Suiza (~200 M hogares) | • Lovrić et al. (2020): ~26 % hogares recolectan NWFPs (~52 M hogares).<br>• Subconjunto centrado en setas silvestres (España, Italia, Francia, Alemania, Polonia, Chequia, Austria, Suiza, Nórdicos): **~18–24 millones de recolectores activos**.<br>• + ~45.000 entidades B2B potenciales (cotos/consorcios forestales, alojamientos rurales micoturísticos, guías y restauración especializada). | **~180 – 260 M €/año**<br>*(Asumiendo 25 % población digitalizable ≈ 5 M usuarios × 35 €/año + capa B2B europea)* |
| **SAM España** | España (~19,3 M hogares; 48,8 M hab.) | • Recolectores totales (Cataluña ~1,2 M + CyL/Madrid/Norte/Aragón/Andalucía): **~2,8–3,5 millones de personas** que salen al menos 1 vez/año.<br>• **Aficionados recurrentes y digitales** (≥ 3 salidas/año, usan smartphone/GPS en monte, equivalente al perfil usuario de Wikiloc/cotos): **~350.000–480.000 recolectores** (coherente con 250k micoturistas solo en CyL + 1 M habituales en Cataluña).<br>• **B2B España direccionable:** ~350 cotos/parques/ayuntamientos regulados + ~4.500 alojamientos rurales/guías en comarcas seteras + ~3.500 restaurantes de temporada (no 10.000 genéricos). | **~16 – 22 M €/año**<br>*(400k digitales × 35 €/año = 14 M € B2C + ~4–6 M € SaaS B2B cotos/turismo/hostelería)* |
| **SOM Año 3 (Escenario Base)** | España nacional (Madrid, CyL, Cataluña, Aragón, Navarra, Euskadi, Galicia, La Rioja) | • **155.000 usuarios registrados acumulados** (~35 % del SAM digital).<br>• **8.191 suscriptores B2C activos de pago** al cierre de Dic A3 (~2,0 % de penetración de pago sobre el SAM digital; comparable a ~40 % de la base total declarada de Sporas.io convertida a pago).<br>• **145 clientes B2B activos** (120 hostelería/turismo/guías + 25 cotos/ayuntamientos) + `750 k €` GMV marketplace vía operadores autorizados. | **305.099 €** ingresos devengados A3 (**445.967 € ARR de salida Dic A3**; **411.383 € caja cobrada A3**).<br>*Con pricing recomendado (`44,90 €/año`): **502.012 € ARR salida A3**.* |
| **SOM Año 3 (Escenario Optimista)** | España + inicio piloto Italia/Francia en Año 3 | • **290.000 registrados acumulados**.<br>• **20.318 suscriptores B2C activos de pago** al cierre de Dic A3 (~4,5 % del SAM ibérico + 1 % inicial IT/FR).<br>• **280 clientes B2B** (230 hostelería/turismo + 50 cotos) + `1,8 M €` GMV. | **723.709 €** ingresos devengados A3 (**1.091.378 € ARR salida Dic A3**; **1.021.326 € caja cobrada A3**). |

> **Lectura clave para inversores:** El mercado español por sí solo permite construir un negocio SaaS vertical sólido de **0,5–1,1 M € ARR en 3 años** (rentable con equipo lean), pero para escalar por encima de **3–5 M € ARR** en años 4–6 es **imprescindible la expansión europea** (empezando por **Italia** y **Francia**, donde la combinación de cultura micológica, regulación local y precio de permisos replica el encaje español).

---

## 4. Segmentación de clientes y disposición a pagar

| Segmento | Tamaño est. España | Frecuencia de uso | Dolor principal | Plan óptimo y disposición a pagar (PVP) | Prioridad GTM |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Setero ocasional / familiar** | ~2,3–2,8 M personas | 1–2 salidas/año (oct–nov) | «¿Dónde salgo este sábado sin volver con la cesta vacía ni llevarme una multa o seta tóxica?» | **Explorer (0 €)** con Vision básico limitado (5 fotos/mes) -> conversión puntual a **Pase Temporada 90d (24,90 €)** o **Pro Anual (39–44,90 €)**. | **Alta (volumen / viralidad)** |
| **2. Aficionado recurrente (*boletaire* / setero serio)** | ~350.000–480.000 personas | 5–20 salidas/año (primavera + otoño) | Optimizar viajes de 100–250 km según lluvias/choque térmico, guardar setales en privado, evitar masificación de parkings. | **Pro Anual (44,90 €/año recomendado)** y **Pro+ (89–99 €/año)** por LiDAR 2–5 m, afluencia y mapas offline. **Núcleo de retención interanual.** | **Muy alta (core revenue)** |
| **3. Guía micológico / recolector comercial / sociedad micológica** | ~3.000–6.000 profesionales y expertos | 25–60 salidas/año | Planificar rutas seguras para grupos, validar productividad por cota, exportar GPX/KML, justificar valor ante clientes. | **Pro+ Anual (89–99 €/año)** o licencia profesional (`149–199 €/año`). Además actúan como **prescriptores de bajo CAC**. | **Alta (prescripción + ARPU alto)** |
| **4. Cotos, parques micológicos y ayuntamientos (B2B institucional)** | ~300–400 entidades gestoras (CyL, Aragón, Navarra, Madrid, La Rioja, Cat.) | Gestión anual / campañas | Digitalizar venta de pases, controlar aforos/presión recolectora en parkings, reducir rescates e intrusismo en reservas. | **SaaS Coto / Portal QR (`1.800 €/año` medio; rango `1.200–3.000 €/año`)** + analítica agregada anónima de afluencia + enlace oficial en la app. | **Alta en Año 2–3 (revenue recurrente estable + canal CAC bajo)** |
| **5. Turismo rural y hoteles gastronómicos (B2B)** | ~4.500 alojamientos en comarcas micológicas | Campaña otoño + primavera | Atraer reservas en temporada media (oct–nov) ofreciendo experiencia diferencial («¿hay setas esta semana cerca de la casa?»). | **Licencia B2B Turismo Rural (`390 €/año`)**: widget de pronóstico comarcal para su web + cupones Pro para huéspedes + ficha destacada. | **Media-Alta en Año 2 (baja fricción legal)** |
| **6. Restaurantes y distribuidores (B2B hostelería + Marketplace)** | ~3.500 restaurantes con carta micológica | Estacional (10–14 semanas fuertes) | Suministro irregular de boletus fresco de calidad con factura y trazabilidad sanitaria legal (RD 30/2009). | **Alerta de oferta + directorio de proveedores con RGSEAA (`390 €/año`)** en Año 2; **Marketplace escrow (9 %)** solo conectando comercializadores y cotos con licencia comercial legal. | **Media (posponer escrow a Año 2–3 tras blindaje legal)** |

---

## 5. Comparativa competitiva de precios y posicionamiento

Contrastamos Boletaria con competidores directos micológicos y referentes consolidados de *outdoor* y *photo-ID* (tarifas verificadas a diciembre de 2026):

| Competidor | Categoría | Precio mensual (PVP) | Precio anual (PVP) | Tracción / referencia | Fortalezas | Brecha frente a Boletaria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Sporas.io** | Predicción micológica ibérica (ES/PT/AD) | **4,99 €/mes** | **44,99 €/año** *(equiv. 3,75 €/mes)* | ~20.000 usuarios declarados | Cobertura ibérica (15 especies), predicción +15 días, mapa de cotos y pluviómetros SAIH. | Mapas 2D de grano más grueso; sin LiDAR 3D 2–5 m, sin IA privada bayesiana/federada, sin CV ni capa de afluencia humana. |
| **Wikiloc Premium** | Outdoor / rutas GPS España | — *(trimestral/anual)* | **19,99 €/año** | Millones de usuarios en España (estándar mental de precio outdoor) | Precio imbatible en España, mapas offline IGN, enorme comunidad de rutas. | Cero inteligencia micológica; compartir rutas públicas es el **antónimo** de lo que quiere un setero (expone setales). |
| **AllTrails Plus / Peak** | Outdoor global | — | **~35,99 $/año** *(~33–36 €/año)* | Líder global de senderismo | UX de referencia mundial, mapas offline y alertas de desvío. | Genérica de senderismo; sin modelos de fructificación, cotos ni CV micológica. |
| **Komoot Premium** | Outdoor / ciclismo y montaña Europa | **4,99 €/mes** | **59,99 €/año** | Fuerte en Europa Central (DE/FR/IT/ES) | Planificación avanzada, seguros y mapas multicapa; demuestra que en Europa se pagan `~60 €/año` por valor técnico. | Sin capas micológicas ni regulación de cotos. |
| **Picture Mushroom** | Identificación por foto (CV) global | **~5,99 $/mes** | **~29,99–39,99 $/año** | Top descargas en tiendas globales cada otoño | Embudo de conversión agresivo vía foto-ID (prueba 7 días -> anual). | Sin mapas predictivos, sin clima/relieve ibérico, sin normativa de cotos ni gestión privada de setales. |
| **App Micocyl (Cesefor)** | Institucional CyL | **0 €** *(permisos aparte: 5–10 €)* | **0 €** | 35k–80k permisos/año en CyL | Oficial, gratuita, límites GPS exactos de acotados CyL. | Solo Castilla y León; sin predicción 3D, sin alertas de florada ni IA personal. |
| **Cotos de Setas / MushTool / Fungipedia / Mykko** | Utilidades verticales España | 0–3 € / pago único | Freemium | Nicho fragmentado | Especialización puntual (normativa o fichas botánicas). | Fragmentación: obligan al usuario a usar 3–4 apps distintas en la misma salida. |
| **Boletaria (Plan actual)** | Plataforma integral 3D + IA + CV + Cotos | **7,99 €/mes** (Pro)<br>**14,99 €/mes** (Pro+) | **39,00 €/año** (Pro)<br>**89,00 €/año** (Pro+) | En validación / lanzamiento | Único en unir microtopografía 3D, privacidad federada, Recolector+, CV y cotos. | Mensual Pro (`7,99 €`) es +60 % más caro que Sporas (`4,99 €`), mientras el anual (`39 €`) deja `5,99 €/año` sobre la mesa frente a Sporas (`44,99 €`). |
| **Boletaria (Pricing recomendado)** | Plataforma integral 3D + IA + CV + Cotos | **8,99 €/mes** *(o Pase 90d a 24,90 €)* | **44,90 €/año** (Pro)<br>**99,00 €/año** (Pro+) | Posicionamiento premium justificado | Empuja > 80 % de usuarios al anual/temporada; iguala a Sporas.io ofreciendo 3D + CV + IA; mejora ARPU neto +17,9 %. | Exige entregar cobertura multiespecie nacional (al menos boletus + níscalo + senderuela/rebozuelo) y Vision con safety gate 100 %. |

### 5.1 Implicaciones competitivas clave

1. **El «techo psicológico» de precios en España:** Con Wikiloc a `19,99 €/año`, AllTrails a `~35 €/año` y Sporas.io a `44,99 €/año`, el rango óptimo para Boletaria Pro Anual está en **`39,00–44,90 €/año`**. Intentar cobrar `84 €/año` a un recolector amateur (como asumía la fórmula de `generate_business_plan.py`) provocaría un desplome de conversión; pero cobrar **`44,90 €/año`** (con oferta *Early-Bird* en agosto–septiembre a `39,00 €/año`) está completamente validado por Sporas.io y Picture Mushroom.
2. **El riesgo de nicho mono-especie:** Mientras Sporas.io ya cubre **15 especies** en toda la Península Ibérica, Boletaria nació centrada en el género *Boletus* en Madrid. Para capturar el SAM nacional (especialmente Cataluña, donde el níscalo/*Lactarius deliciosus* y la *llanega* dominan gran parte del volumen), el roadmap de producto debe incluir **níscalo y especies clave de primavera/otoño** antes de la campaña de Año 2.
3. **La convergencia «Foto-ID + Mapa Predictivo» es la cuña ganadora:** Hoy el setero descarga *Picture Mushroom* (solo foto, `~35 €/año`) y *Sporas.io* (solo mapa 2D, `44,99 €/año`). Integrar **detección visual gratuita limitada** (tras superar el 100 % del safety gate) dentro de Boletaria captura tráfico orgánico de *photo-ID* y lo convierte hacia la suscripción anual de predicción 3D y setales privados.

---

## 6. Actualización de release inicial (dic 2026): Pricing v1, cuota Pro de 50 consultas y modelo 100 % SaaS

Siguiendo las conclusiones de esta auditoría, la oferta publicada en `web/negocio.html` y las cuotas en `src/boletus_madrid/recolector/service.py` se alinean con el siguiente alcance de **release inicial 100 % SaaS**:

1. **Eliminación del Marketplace y del plan Restaurantes / HORECA en el lanzamiento inicial:** Se retiran el marketplace *escrow* (comisión 9 %) y la suscripción a restaurantes (`59 €/mes`) para evitar fricción sanitaria (RD 30/2009) y dispersión operativa. El foco B2B inicial pasa a ser exclusivamente **SaaS Institucional** para **cotos y ayuntamientos (`1.800 €/año` ex-IVA)** y **turismo rural / guías (`390 €/año` ex-IVA)**.
2. **Adopción de Pricing recomendado v1 (anclaje al pase anual):**
   - **Explorer (Gratis — `0 €`):** Boletaria Studio (Vista Básica/Avanzada, 3D/Cenital), previsión `+2 días` + serie histórica, `3 consultas/mes` de Recolector+, Boletáculo Vision básico limitado (`5 fotos/mes` en lanzamiento general tras superar el 100 % del *safety gate*) y hasta `5 chinchetas privadas`.
   - **Pro Recolector (`44,90 €/año` o `8,99 €/mes`; Early-Bird pretemporada ago–sep `39,00 €/año`):** Studio completo, Calendario con previsión `+10 días`, serie histórica y diario de colectas, capa privada Boletáculo® ilimitada, **`50 consultas/mes` de Recolector+** (actualizado desde `20/mes`), **análisis fotográficos ilimitados con Boletáculo Vision** (sujeto a uso razonable) y cartera de permisos QR con adjunto PDF/foto.
   - **Pro+ Guía & Avanzado (`99,00 €/año` o `16,99 €/mes`):** Todo lo de Pro Recolector + `200 consultas/mes` de Recolector+, detalle topográfico ampliado, alertas prioritarias y acceso incluido a mapas offline y exportación GPX/KML al desplegar la app móvil.
   - **Institucional B2B (`390 €/año` Turismo Rural/Guías · `1.800 €/año` Cotos/Ayuntamientos, ex-IVA):** Gestión de perímetros y enlaces QR oficiales, analítica agregada anónima y widget comarcal.
3. **Verificación de coste unitario y margen para Pro Recolector (`50 consultas/mes` + Vision ilimitado):**
   - Con router LLM optimizado (`0,0078 €/consulta`), el **100 % de la cuota mensual (50 consultas)** cuesta solo **`0,39 €/mes`**. Con GPU L4 serverless (`0,0012 €/foto`), **100 fotos/mes** cuestan **`0,12 €/mes`** (`0,24 €/mes` a 200 fotos; `0,01 €/mes` en fase 2 cuantizada on-device).
   - **Uso medio anual realista** (`60` consultas + `72` fotos + `1,55 €` infra/tiles/soporte = **`2,10 €/año`**): sobre `32,93 €/año` netos (`44,90 €` PVP ex-IVA y ex-comisiones), el **margen bruto unitario es del `93,6 %`** (`92,6 %` en Early-Bird `39 €`).
   - **Usuario intensivo (*power user*, `200` consultas + `150` fotos/año = `3,29 €/año`):** margen bruto **`90,0 %`**.
   - **Techo mensual en pico de octubre (`50` consultas + `100` fotos + `0,16 €` infra = `0,67 €/mes`):** sobre `6,59 €/mes` netos en Pro Mensual (`8,99 €` PVP), el margen sigue siendo del **`89,8 %`** (`88,0 %` incluso con 200 fotos/mes).
4. **Impacto financiero 100 % SaaS (Base con Pricing v1 y `0 €` de GMV Marketplace):** Sin depender del marketplace en ningún año, el modelo mantiene **ARPU B2C neto de `36,63 €/año`**, **`LTV/CAC B2C de 6,24x`** (`5,88x` en Pro Anual), **margen bruto consolidado del `91,5 %` en Año 3**, **`453 k €` de ARR de salida en Año 3** (`415 k €` caja cobrada, `8.680` subs B2C + `145` entidades B2B), **flujo de caja operativo positivo en Año 3 (`+16.733 €`)** y necesidad de ronda Pre-Seed/Seed recomendada (`+25 %` colchón estacional) de **`298.000 €`**.
