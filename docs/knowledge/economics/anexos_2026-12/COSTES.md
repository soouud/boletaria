# Costes de infraestructura: qué se usa de verdad y qué cuesta

Fecha: 22-12-2026. Solo lectura del repositorio; no se ha llamado a gcloud ni desplegado nada.

**Etiquetas**
- **[DATO]** leído en el código o en página oficial. **[MEDIDO]** probado hoy en una copia local. **[CÁLCULO]** cuenta hecha aquí. **[OPINIÓN]** recomendación.
- Precios: **VERIFICADO** = abrí la página oficial. **EXTRACTO** = la página oficial no se podía abrir desde esta sesión y la cifra viene del extracto que da el buscador; ábrela una vez antes de publicarla. **NO VERIFICADO** = no confirmado.
- Sin IVA salvo que se diga. Cambio usado: 1 € = 1,16 $ (prensa, septiembre de 2026; NO VERIFICADO para diciembre). El plan usa 1 $ = 0,92 €, que da unos euros un 7 % más caros.

---

## 0. Conclusiones

1. El despliegue está preparado para **Google Cloud Run en Madrid** con Supabase. Ningún archivo despliega nada en Amazon. (No he entrado en la cuenta de Google: lo dicen los archivos, no una factura.)
2. **Una instancia fija cuesta 86 €/mes con la configuración actual y 23 € con facturación por petición.** Es cambiar una opción.
3. **Los datos de los usuarios se pierden** al apagarse la máquina, incluido el plan contratado. Hay que conectar una base de datos persistente antes de cobrar.
4. **2 GiB de memoria no bastan:** la prueba local los superó. Hay que contar con 4 GiB.
5. **Dos servicios impiden cobrar tal como están:** Open-Meteo gratuito y el satélite de Esri sin cuenta.
6. **Factura completa cobrando: unos 134–168 €/mes con 100 activos, 140–172 € con 1.000 y 245–258 € con 10.000**, según mínimo 0 o 1.

---

## 1. Coste mensual con 100, 1.000 y 10.000 usuarios activos

### 1.1 Precio por segundo (2 vCPU + 2 GiB, precios VERIFICADOS)

```
CPU siempre asignada:   2×0,000018  + 2×0,000002  = 0,000040 $/s
Por petición, activa:   2×0,000024  + 2×0,0000025 = 0,000053 $/s
Por petición, reposo:   2×0,0000025 + 2×0,0000025 = 0,000010 $/s  (solo la instancia mínima)
Mes = 730 h = 2.628.000 s. La capa gratuita vale 5,22 $ en ambos modos.

Una instancia encendida todo el mes:
  siempre asignada → 2.628.000 × 0,000040 = 105,12 − 5,22 = 99,90 $ = 86 €
  por petición     → 2.628.000 × 0,000010 = 26,28 $       = 23 €, más lo que trabaje
```

### 1.2 Supuestos de uso (míos: no hay datos reales en el repositorio)

| | 100 | 1.000 | 10.000 |
|---|---:|---:|---:|
| Visitas al mes (4 por persona) | 400 | 4.000 | 40.000 |
| Peticiones (130 por visita) | 52.000 | 520.000 | 5,2 M |
| Segundos atendiendo (40 por visita, sin descontar solapes) | 16.000 | 160.000 | 1,6 M |
| Horas encendida, mín. 0 / mín. 1 | 167 / 730 | 580 / 740 | 850 / 850 |
| Datos enviados (6 MB por visita) | 2,4 GB | 24 GB | 240 GB |

Las horas con mínimo 0 incluyen los ~15 minutos que Google puede dejar la máquina encendida tras cada visita. **[MEDIDO]** Tesela de predicción: 36 KB; de terreno: 54 KB; ~0,03 s de CPU cada una; resumen o previsión de comarca: ~0,25 s.

### 1.3 Solo Cloud Run, en €/mes [CÁLCULO]

| Memoria | Facturación | Mínimo | 100 | 1.000 | 10.000 |
|---|---|---:|---:|---:|---:|
| 2 GiB | **Siempre asignada (actual)** | **0 (actual)** | **16** | **68** | **101** |
| 2 GiB | Siempre asignada | 1 | 86 | 87 | 101 |
| 2 GiB | Por petición | 0 | 0 | 3 | 70 |
| 2 GiB | Por petición | 1 | 23 | 24 | 79 |
| 4 GiB | Siempre asignada | 0 | 18 | 75 | 112 |
| 4 GiB | Siempre asignada | 1 | 95 | 97 | 112 |
| 4 GiB | **Por petición** | **0** | **0** | **4** | **77** |
| 4 GiB | **Por petición** | **1** | **34** | **35** | **90** |

Ejemplo, 1.000 activos, por petición, mín. 1, 2 GiB:
```
160.000 s × 0,000053 − 5,22 =  3,26
2.468.000 s × 0,000010      = 24,68   →  27,94 $ = 24 €
```

### 1.4 Factura completa cobrando, 4 GiB por petición

| Partida, $/mes | 100 | 1.000 | 10.000 |
|---|---:|---:|---:|
| Cloud Run, mín. 0 / mín. 1 | 0 / 39 | 4 / 41 | 89 / 104 |
| Salida de datos | 0,2 | 3 | 29 |
| Balanceador para el dominio | 18 | 18 | 20 |
| **Supabase Pro (base de datos persistente, acceso y archivos)** | 25 | 25 | 25 |
| Open-Meteo Professional | 99 | 99 | 99 |
| Gemini 3.5 Flash-Lite (supuesto: 0,5 consultas por activo) | 0,1 | 1 | 10 |
| Apple (99 $/año) + registro de imágenes | 9 | 9 | 9 |
| Vision | 0 | 0 | 0 |
| **Total en €, con dominio, mín. 0** | **≈ 134 €** | **≈ 140 €** | **≈ 245 €** |
| **Total en €, con dominio, mín. 1** | **≈ 168 €** | **≈ 172 €** | **≈ 258 €** |

Si el histórico del tiempo deja de pedirse a Open-Meteo y basta su plan Standard, son **60 € menos al mes** en todas las columnas. Mapas a 0 € suponiendo PNOA de fondo.
No incluye comisiones de tienda, IVA, seguro, gestoría ni sueldos.

### 1.5 Las tres situaciones del encargo

| | Beta, 50 activos | 5.000 | Octubre, 20.000 |
|---|---:|---:|---:|
| Visitas por persona | 8 | 4 | 6 |
| Actual: siempre asignada, mín. 0, 2 GiB | 16 € | 77 € | 132 € |
| Siempre asignada, mín. 1, 2 GiB | 86 € | 94 € | 137 € |
| Por petición, mín. 0, 2 GiB | 0 € | 32 € | 181 € |
| Por petición, mín. 1, 4 GiB | 34 € | 59 € | 198 € |
| Siempre asignada, mín. 1, 4 GiB | 95 € | 103 € | 151 € |
| Salida de datos (aparte) | 0 € | 12 € | 74 € |

En la beta gratuita, sin plan de pago de Supabase ni de Open-Meteo, el total ronda los 26 €/mes. El techo por ataque o avería, con las 10 instancias encendidas todo el mes, es de unos 906 €: conviene una alerta de presupuesto.

### 1.6 ¿CPU por petición y mínimo 0 en meses valle?

**[OPINIÓN] Sí.** De diciembre a agosto, por petición (`--cpu-throttling`) y mínimo 0. No he encontrado trabajos en segundo plano en `src/` que lo impidan. La primera visita tras un rato vacío esperará el arranque; si molesta, mínimo 1 *por petición* cuesta 23–34 €. En octubre, si el uso se acerca al supuesto, volver a siempre asignada. El cruce está en torno al 70–75 % del tiempo ocupada. **No poner mínimo 0 en producción hasta tener los datos en Supabase.**

---

## 2. Supabase, Open-Meteo, Gemini y Vision

### 2.1 Supabase: hace falta y va incluida
- **Free, 0 $:** 500 MB, 50.000 usuarios, 5 GB de salida; se pausa tras una semana sin uso. Vale para la beta.
- **Pro, 25 $ (≈ 22 €):** 8 GB de base de datos, 100.000 usuarios, 250 GB de salida; no se pausa. Vale para los tres tamaños. (EXTRACTO, supabase.com/pricing)
- El coste está; **lo que falta es el trabajo**. Las tablas existen en `deploy/supabase/001_init_schema.sql`, pero el código no las usa (apartado 4.1).

### 2.2 Open-Meteo comercial
- El plan gratuito es solo no comercial. Sus términos ponen como ejemplo de uso comercial las apps **con suscripción o anuncios** (EXTRACTO, open-meteo.com/en/terms).
- Standard, 29 $/mes (≈ 25 €): 1 M llamadas. Professional, 99 $/mes (≈ 85 €): 5 M llamadas. (EXTRACTO; un artículo del blog oficial dice 99 **€**.)
- **El archivo histórico exige Professional**, y el código lo usa (`weather/open_meteo.py:128`). Por volumen bastaría Standard: se pide por comarca, no por usuario.
- Además de contratar hay que cambiar el código: solo conoce las direcciones gratuitas (`:128,147,231`) y no envía clave.

### 2.3 Gemini por consulta
El código hace **una** llamada por consulta, con 320 *tokens* de salida como máximo (`recolector/service.py:772,1855`). Contexto medido: 12.000 caracteres más 2.000 de instrucciones, unos 3.000–4.500 *tokens* (estimación).

| Modelo | Precio por millón (EXTRACTO) | Por consulta | 1.000 consultas |
|---|---|---:|---:|
| `gemini-2.5-flash-lite` (actual) | 0,10 $ / 0,40 $ | ≈ 0,0004–0,0005 € | ≈ 0,40–0,50 € |
| `gemini-3.5-flash-lite` | 0,30 $ / 2,50 $ | ≈ 0,0015–0,0019 € | ≈ 1,50–1,90 € |
| Lo que supone el plan | mezcla de dos modelos y 2,2 llamadas | 0,0078 € | 7,80 € |

Con el tope de 30 llamadas diarias, el gasto máximo es inferior a 2 €/mes por instancia. Los *tokens* de razonamiento, si el modelo los usa, se cobran como salida.

**Hay que mover el modelo.** Las fuentes de Google no coinciden sobre 2.5 Flash-Lite: las notas de la API dicen que sigue en servicio «hasta nuevo aviso»; la página de retiradas da el 16-10-2026 como fecha *más temprana*; la documentación de Google Cloud da el 20-10-2026; y en el foro oficial alguien informó de errores 404 en julio. Si fallara no saldría un error: el código devuelve vacío y responde el motor sin IA (`recolector/service.py:807-808`). **[OPINIÓN]** Pasar a 3.5 Flash-Lite con `GEMINI_MODEL` (`deploy_cloudrun.sh:159`) y probarlo.

### 2.4 Vision: hoy cuesta 0 € porque no funciona en la nube
`Dockerfile:23-24` no instala PyTorch y `.dockerignore` excluye los pesos. Un servicio propio que se apague solo costaría, en $/mes:

| Fotos al mes | CPU: 4 vCPU, 8 GiB, por petición | GPU L4 en Cloud Run (techo) |
|---:|---:|---:|
| 150 | < 1 $ | ≈ 39 $ |
| 1.500 | 1–4 $ | ≈ 395 $ |
| 15.000 | 9–44 $ | 764 $ (siempre encendida) |

- **CPU [CÁLCULO]:** ≈ 0,0006 $ por foto en caliente. Supone 5 s por foto, dato del plan **NO VERIFICADO**. El extremo alto supone 20 s de carga del modelo en cada foto (supuesto mío).
- **GPU [CÁLCULO]:** 0,67 $/h de tarjeta, más los 4 vCPU y 16 GiB obligatorios: **1,05 $/h**. El techo supone 15 minutos encendida tras cada foto, sin coincidir con otras: una foto suelta sale por ≈ 0,26 $, no por los 0,0012 € del plan.
- La L4 no figura en Madrid en ninguna fuente encontrada (NO VERIFICADO); sí en Bélgica y Países Bajos.
- **[OPINIÓN]** Empezar en CPU, en un servicio separado con mínimo 0, y medir antes de pensar en GPU.

---

## 3. Qué se usa y qué sobra en los documentos

### 3.1 Lo que usa el código

| Pieza | Dónde se ve | Estado |
|---|---|---|
| Cloud Run Madrid, 2 vCPU, 2 GiB, concurrencia 40, CPU siempre asignada, mín. 0, máx. 10 | `deploy/cloudrun.yaml:24-26,30,42-43`; `deploy/deploy_cloudrun.sh:195-203` | Real |
| Artifact Registry, Cloud Build, Secret Manager (5 secretos) | `deploy_cloudrun.sh:116-134,169-175` | Real |
| Cloud Scheduler + avisos diarios | `docs/CLOUD_DEPLOY.md`, apartado 4 | Documentado; hoy no serviría (4.1) |
| Supabase: acceso de usuarios | `auth/service.py:278-283` | Real |
| Supabase: tablas y archivos | `deploy/supabase/001_init_schema.sql`; `storage/media.py`, creado en `api/server.py:103,111` | **Preparado, sin usar** |
| Gemini, tope 30/día | `recolector/service.py:70-71,781` | Real |
| Open-Meteo gratuito y AEMET | `weather/open_meteo.py:128,147,231`; `weather/aemet.py:101` | Real |
| Push de Expo | `scripts/send_daily_alerts.py:30` | Real en código |
| Satélite Esri, **fondo por defecto** | `web/app.js:223,1014,1089`; `mobile/src/components/Map3DCanvas.tsx:122,205,259`; PDF: `reports/audit_pdf.py:72,635` | Real |
| PNOA (IGN) y OpenTopoMap | `web/app.js:232,241,1023,1032`; `Map3DCanvas.tsx:197,212`; `web/cuenta.html:5104` | Real, alternativas |
| MapLibre desde unpkg | `web/index.html:17-18`; `Map3DCanvas.tsx:75-76` | Real |
| Teselas propias | `api/server.py:2340,2349` | Las genera la API; no hay R2, S3 ni CDN |

### 3.2 Partidas que sobran

**Incorrecto: presenta AWS como lo que se usa. Quitar.**

| Sitio | Qué dice | Sustituir por |
|---|---|---|
| `scripts/generate_business_plan.py:454` | «Cubre AWS base + APIs (330 EUR/mes…)» | Cloud Run + Supabase, ≈ 170 €/mes |
| `…:1538,1540,1543,1549` | «Arquitectura cloud en AWS», RDS cifrado | Cloud Run Madrid + Supabase |
| `…:1557-1560` | ECS Fargate/EC2 85 €, S3 + CloudFront 35 €, RDS 45 € | Tabla 1.4 |
| `…:1611-1613` | Las mismas partidas en el gráfico | Tabla 1.4 |
| `…:1709` | «Solo infraestructura AWS + COGS IA» | «Solo infraestructura + IA» |
| `…:1775` | «S3 COG < 80 ms» | Quitar; no hay medida que lo respalde en lo revisado |
| `web/docs/boletaria_plan_negocio.pdf`, págs. 1, 12 y 13 | PDF generado por ese script | Regenerar |

**Aspiracional: diseño no construido. Quitar de los costes o marcar como «opción futura».**

| Sitio | Qué menciona |
|---|---|
| `docs/knowledge/economics/SEASONALITY_AND_UNIT_ECONOMICS.md:72` | Modal / RunPod con L4; Fargate de comparación |
| `…:73, 88, 99, 227` | Cloudflare R2 |
| `…:75, 87` | «Fargate / Cloud Run»: dejar solo Cloud Run |
| `…:94, 100` | CloudFront, Mapbox y g5.xlarge, como ejemplo de lo que no hacer |
| `docs/knowledge/economics/unit_economics_model.py:92, 97-98, 100-103` | Modal/RunPod, Fargate, R2, CloudFront |
| `…:228, 234-235` | Suelo «Cloud Run/Fargate, RDS Serverless, R2 800GB» |
| `…:803-806, 808-809, 811-812, 817-818` | Fargate, R2, L4, RDS |
| `…:823-828` | EC2/ECS, g5.xlarge, CloudFront |
| `docs/knowledge/economics/scenarios_summary.json:41, 43` y claves `tiles_r2_*`, `cloudfront_*` | Salida del modelo; cambia al corregirlo |
| `docs/knowledge/economics/MARKET_AND_VIABILITY.md:33, 34, 136` | R2 y L4 |
| `docs/knowledge/README.md:33, 38` | L4 y R2 |
| `docs/knowledge/mobile/OFFLINE_AND_CV_SPEC.md:69`; `INFRASTRUCTURE_STUDY.md:18, 88, 202, 239` | R2/S3, Cloudflare Tunnel, Fly.io |
| `docs/knowledge/mobile/BETA_ON_PHONE_PLAYBOOK.md:90, 108-109, 123-127, 141` | Cloudflare Tunnel, Fly.io, Render: opciones de prueba |
| `docs/knowledge/recolector-plus/ARCHITECTURE.md:145` | L4/T4 o CPU |
| `docs/knowledge/ai-ip/SENTINEL2_INTEGRATION_PLAN.md:135` | S3 y máquinas Spot |
| `docs/knowledge/pdfs/` 04 (págs. 8, 9, 20) y 06 (págs. 3, 11, 12, 15) | Copias en PDF |

**Obsoleto:** `docs/knowledge/ai-ip/IP_AUDIT_AND_PROTECTION.md:80, 84` pide quitar «AWS» de `web/negocio.html`, que ya no lo menciona.

**Correcto, no tocar:** datos públicos alojados en Amazon, no infraestructura propia. `scripts/run_honest_validation.py:18,53`; `scripts/build_climate_archive.py:6`; `scripts/build_fire_layers.py:36`; `scripts/download_iberian_boletus_dataset.py:110,351`; `SENTINEL2_INTEGRATION_PLAN.md:68-74,108,176`.

### 3.3 Supuestos del plan que hay que cambiar

| Dónde | Ahora | Poner |
|---|---|---|
| `generate_business_plan.py:1564` | 330 €/mes a 1.000 activos; 1.660 € a 10.000 | ≈ 170 € y ≈ 260 € |
| `unit_economics_model.py:229` suelo fijo | 210 € | **≈ 85 €** (mín. 1 por petición, balanceador, Supabase, Apple, dominio; meteo aparte) |
| `…:232` cómputo | 0,022 €/activo | **≈ 0,006 €/activo** |
| `…:235` mapas | 14 € + 0,0008 €/activo (R2) | **≈ 0,0025 €/activo**, 0,004 € en octubre (salida de datos) |
| `…:239-241` meteo | 29 $ hasta 15.000 activos | **99 $ desde el primer cobro**, o 29 $ si se sustituye el archivo |
| `…:83` cambio | 0,92 | **0,86** (confirmar en el BCE) |
| `…:88` consulta de IA | 0,0078 € | **≈ 0,002 €** con el código actual |
| `…:94` foto | 0,0012 € | **0 € hoy**; hipótesis de futuro ≈ 0,0005–0,0025 € en CPU |
| `…:60` tiendas | 15 % | Vale como prudente: Apple 15 %; Google 10 % + 5 % si cobra Google |
| `…:61` Stripe | 2,5 % | **1,5 % + 0,25 €**: 2,1 % en 44,90 € (vale), **4,3 % en 8,99 €/mes (se queda corto)** |
| Esri | No aparece | 0 € con PNOA; ≈ 360 €/mes en un octubre de 20.000 activos con Esri |

**[OPINIÓN]** La infraestructura no hunde el plan: es pequeña frente a sueldos y captación. El total del modelo es prudente, pero por partidas equivocadas.

---

## 4. Riesgos técnicos con coste

### 4.1 Los datos de los usuarios se pierden (el más grave)

El disco del contenedor vive en memoria y se borra al apagarse (EXTRACTO, documentación oficial). Con mínimo 0 puede ocurrir a diario; con mínimo 1, en cada despliegue o reinicio. Dos instancias tampoco comparten disco.

| Dato | Dónde se guarda | ¿Se pierde? |
|---|---|---|
| Setales y colectas | `findings.db`: `model/findings.py:15` | **Sí** |
| Perfil, permisos, zonas y **plan contratado** | `users/<id>.json`: `account/store.py:1080-1105,391` | **Sí. Un cliente de pago volvería al plan por defecto** |
| Fotos | `account/store.py:207,795-796` | **Sí**, aunque se configure `supabase` |
| PDF y justificantes de permisos | `account/store.py:206,208-210,635-636` | **Sí** |
| Mensajes de contacto | `account/store.py:211` | **Sí** |
| Usuarios y contraseñas | Supabase si hay clave; si no, `auth.db`: `auth/service.py:256,278-283` | No con Supabase; sí sin él |
| Móviles y días vigilados | Siempre `auth.db`: `auth/service.py:412,425,801` | **Sí** |
| Cupos y tope de Gemini | `recolector/service.py:450`; `:99-103` | **Sí**; cada instancia tiene su propio tope de 30 |
| Histórico y caché del tiempo | `weather/store.py:21`; `weather/open_meteo.py:59-63` | Sí, pero se vuelve a pedir |

Además, la imagen excluye `*.db` (`.dockerignore`), así que **los avisos diarios no enviarían nada**: esa tarea es otro contenedor y busca `auth.db` en su propio disco (`send_daily_alerts.py:385`). Y la sincronización diaria del tiempo solo está preparada para el Mac o un Linux propio (`scripts/install_daily_weather_sync.sh`).

### 4.2 Memoria: 2 GiB se quedan cortos [MEDIDO]

Copia local con el arranque de `Dockerfile:50` (2 procesos × 4 hilos), sin tiempo en vivo:

| Momento | 2 procesos | 1 proceso, 8 hilos |
|---|---:|---:|
| Recién arrancado | 233 MB | 137 MB |
| 8 comarcas, resumen y mapa | 652 MB | 404 MB |
| + previsión de las 8 | **1.528 MB** | 1.034 MB |
| + *edulis*, 4 fechas más | **2.040 MB** | 1.253 MB |
| + 2 especies más, 4 fechas cada una | **3.024 MB** | 1.749 MB |

Cada proceso guarda hasta 64 resultados completos **por comarca** (`model/engine.py:1344`), y los archivos escritos también cuentan como memoria. Pasado el límite, Cloud Run mata la instancia. **[OPINIÓN]** 4 GiB (unos 11 €/mes más con mínimo 1 por petición) y una caché menor. No es Cloud Run real: sirve para el orden de magnitud.

Además, la concurrencia es 40 (`cloudrun.yaml:30`) con solo 8 hilos: desde la novena petición simultánea se hace cola.

### 4.3 Licencias
- **Esri:** se llama a `server.arcgisonline.com` sin cuenta. Las fichas oficiales piden iniciar sesión o registrar la aplicación, y en su foro se dice que esa capa no es para uso comercial. No pude leer los términos completos (NO VERIFICADO). Con cuenta: 2 M teselas/mes gratis y luego 0,15 $/1.000 (EXTRACTO). **[OPINIÓN]** PNOA por defecto.
- **PNOA:** 0 €, licencia compatible con CC BY 4.0 con cita visible (EXTRACTO, ign.es). Que permita uso comercial se deduce de la licencia.
- **OpenTopoMap:** admite uso comercial con cita, sin garantías, y su servicio de imágenes está en retirada (EXTRACTO). No apoyar en él un producto de pago.
- **Citas:** la web principal las muestra (`web/app.js:1358`). **El móvil las tiene desactivadas** (`Map3DCanvas.tsx:182`) y `web/cuenta.html:5097` también.
- **unpkg:** si cae, no carga el mapa. Servir MapLibre desde la propia web cuesta 0 €.
- **AEMET:** condiciones de reutilización NO VERIFICADAS.

### 4.4 Otros
- **Dominio:** `docs/CLOUD_DEPLOY.md:112-120` usa el enlace directo de Cloud Run, que **no está disponible en Madrid** ni recomendado para producción (EXTRACTO). De ahí el balanceador. Alternativas: Firebase Hosting delante (precio no comprobado) o mover el servicio a Bélgica.
- **Sin compresión:** `app.js` + `index.html` pasarían de 463 KB a 102 KB. Los 10 avatares de `index.html` suman 4,7 MB.
- **Cupos:** el plan promete 50 (Pro) y 200 (Pro+) consultas (`MARKET_AND_VIABILITY.md:132-133`); el código da 30 y 60 (`recolector/service.py:132,146`). El tope global de 30 diarias dejaría sin IA a casi todos los de pago.

---

## 5. Coste fijo mensual mínimo para operar legalmente cobrando

| Partida | Mínimo | Con el código actual y sin esperas |
|---|---:|---:|
| Cloud Run, 4 GiB por petición | 0 $ (mín. 0, poco uso) | 39 $ (mín. 1) |
| Balanceador para el dominio | 18,25 $ | 18,25 $ |
| Supabase Pro | 25 $ | 25 $ |
| Open-Meteo | 29 $ (exige sustituir el archivo) | 99 $ |
| Mapas: PNOA con cita | 0 $ | 0 $ |
| Gemini | 2 $ | 2 $ |
| Apple | 8,25 $ | 8,25 $ |
| Registro de imágenes y varios | 1 $ | 1 $ |
| Dominio .es | 2,80 € | 2,80 € |
| Google Play (25 $ una vez), Expo, build, secretos, scheduler | 0 $ | 0 $ |
| **Total** | **≈ 75 €/mes** | **≈ 169 €/mes** |

Supabase Pro no es obligación legal, sino prudencia. **Falta, sin presupuestar:** seguro de responsabilidad civil, gestoría o cuota de autónomos/sociedad, y revisión de protección de datos. Probablemente pesen más que toda la nube.

**Orden recomendado [OPINIÓN]:** 1) datos en Supabase; 2) PNOA por defecto y citas en el móvil; 3) 4 GiB y facturación por petición; 4) Open-Meteo de pago antes del primer cobro; 5) Gemini 3.5 Flash-Lite; 6) alerta de presupuesto; 7) corregir plan y PDF.

---

## 6. Tabla de precios y fuentes

| Servicio | Precio | Estado · fuente |
|---|---|---|
| Cloud Run Madrid (región barata, nivel 1), por petición | 0,000024 $/vCPU·s; 0,0000025 $/GiB·s; 0,40 $/M peticiones; reposo 0,0000025 $ por vCPU·s y GiB·s | VERIFICADO · https://cloud.google.com/run/pricing |
| — siempre asignada | 0,000018 $/vCPU·s; 0,000002 $/GiB·s | VERIFICADO · ídem |
| — gratis al mes | Petición: 180.000 vCPU·s, 360.000 GiB·s, 2 M peticiones. Siempre: 240.000 y 450.000 | VERIFICADO · ídem |
| — GPU L4 | 0,0001867 $/s; con redundancia de zona 0,0002909 $/s | VERIFICADO · ídem |
| — GPU: mínimo 4 vCPU y 16 GiB | | EXTRACTO · docs.cloud.google.com/run/docs/configuring/services/gpu |
| Artifact Registry | 0,5 GiB gratis; ≈ 0,10 $/GiB·mes | VERIFICADO · https://cloud.google.com/artifact-registry/pricing |
| Cloud Build | 2.500 min gratis; 0,006 $/min | VERIFICADO · https://cloud.google.com/build/pricing |
| Secret Manager | 6 versiones gratis; ≈ 0,06 $/versión·mes | VERIFICADO · https://cloud.google.com/secret-manager/pricing |
| Cloud Scheduler | 3 tareas gratis; 0,10 $/tarea | VERIFICADO · https://cloud.google.com/scheduler/pricing |
| Salida de datos a Europa | 1 GiB gratis; 0,12 $/GiB hasta 1 TiB; luego 0,11 $ | VERIFICADO · https://cloud.google.com/vpc/network-pricing |
| Cloud Storage Madrid | ≈ 0,02 $/GiB·mes; sin capa gratuita en Madrid | VERIFICADO · https://cloud.google.com/storage/pricing |
| Balanceador | 0,025 $/h + 0,008 $/GiB | VERIFICADO · https://cloud.google.com/load-balancing/pricing |
| Supabase | Free 0 $; Pro 25 $ | EXTRACTO · https://supabase.com/pricing |
| Gemini | Ver 2.3 | EXTRACTO · https://ai.google.dev/gemini-api/docs/pricing y …/deprecations |
| Open-Meteo | 29 $ / 99 $ | EXTRACTO · https://open-meteo.com/en/pricing y …/terms |
| Esri | 2 M teselas gratis; 0,15 $/1.000 | EXTRACTO · https://location.arcgis.com/pricing/ |
| Apple Developer | 99 $/año; 15 % pequeña empresa. Condiciones UE cambiadas el 1-10-2026 | EXTRACTO · https://developer.apple.com/programs/enroll/ |
| Google Play | 25 $ una vez; suscripciones 10 % + 5 % si cobra Google | EXTRACTO · support.google.com/googleplay/android-developer/answer/14659200 |
| Expo EAS | Gratis: 15 + 15 compilaciones/mes; Starter 19 $ | EXTRACTO · https://expo.dev/pricing. Coste de los push: NO VERIFICADO |
| Stripe España | EEE estándar 1,5 % + 0,25 €; prémium 2,8 % + 0,25 €; SEPA 0,35 € | EXTRACTO · https://stripe.com/en-es/pricing. Recargo de suscripciones (0,7 %): NO VERIFICADO |
| Dominio .es | Alta 33,88 €; renovación 33,38 €/año, IVA incluido, directo | EXTRACTO · https://www.dominios.es |

## 7. Lo que no he podido comprobar
- La cuenta real de Google Cloud: qué hay desplegado y qué se paga. Lo aclara su página de facturación.
- El uso real por persona. Si las visitas se doblan, cómputo y salida suben casi en proporción.
- El tiempo por foto de Vision en CPU, y el consumo de memoria dentro de Cloud Run.
- El precio en euros: Google aplica su propia tarifa por moneda.
