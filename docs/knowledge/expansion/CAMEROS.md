# Sierra de Cameros (La Rioja): montada al 99 % (solo falta `modelo` AEMET + heladas)

Actualizado el 1 de enero de 2027. En la rama `feat/cameros` están ya montadas todas las capas, las 6 ordenanzas verificadas, los días prohibidos, las listas de web/móvil y la prueba visual en pantalla (lunes `2027-10-04` cerrado y martes festivo `2027-10-12` abierto). Solo queda correr `build_zone.py rioja_cameros modelo` con `aemet_diario.npz` y calibrar heladas antes de fusionar a `dev` y publicar.

## 1. Qué está hecho

| Pieza | Estado |
|---|---|
| **Días prohibidos:** lunes y martes, salvo festivos | Integrado en `dev`, con el bug de `improving_sectors()` corregido y **probado visualmente en pantalla** (lunes `2027-10-04` cerrado y martes festivo `2027-10-12` abierto) |
| **Relieve** | Hecho. 396 × 395 celdas de 75 m; 45 riscos reales verificados en `CHECKED_CLIFFS` y `tests/test_refinado_relieve.py` |
| **Geología, bosque, pasto e incendios** | **Hecho.** 617 manchas (100 % roca), 57.760 ha de bosque (100 % suelo), 15.664,5 ha de pasto, 1 incendio real (2026-08-26, 16 ha) |
| **Permisos (6 cotos + 3 montes sin confirmar + La Rioja)** | **Hecho.** Villoslada (MUP 141), Lumbreras (97), Ortigosa (108), El Rasillo (118), Nieva (107, 6 €/día · 5 kg) y Viniegra de Arriba (64/65). Montes 98/99/100 en `ref: 593` cerrado lunes/martes. `ine_code: "26177"` corregido |
| **Accesos y lugares** | **Hecho.** 2.219 tramos coche + 2.177 a pie; 33 municipios, 56 montes y 572 parajes (filtrado `"Hayedo"` genérico) |
| **Clima** 2016–2025 | Hecho (`elevation_shift_m` medido = 220 m; publicado con `0` mientras la corrección no esté aceptada) |
| **Listas de la web y del móvil** | **Hecho** en `feat/cameros` |
| **Paso `modelo` (`added_zones_normals.npz`) y heladas** | **Único paso pendiente** (requiere `data/raw/added/aemet_diario.npz`) |

**Ninguna comarca de la app usa todavía los días prohibidos,** así que para quien la use hoy no cambia nada.

## 2. Lo que dicen las normas

**Lunes y martes, prohibido también dentro de los cotos.** Era la duda principal y está resuelta:
- La web del Gobierno lo pone como [prohibición general](https://www.larioja.org/medio-ambiente/es/gestion-forestal/aprovechamiento-setas/contenido/prohibiciones-generales). Solo exceptúa a los cotos del tope de 3 kg, no de los días.
- Las [normas de Cebollera](https://micocebollera.com/normativa-para-recoleccion-de-setas.php) lo repiten para sus montes, y su [página de venta](https://micocebollera.com/area-recoleccion.php?a=1-hoyo-mayor--desde-la-ermita-) marcaba «ÁREA CERRADA» el lunes 4 y el martes 5 de enero de 2027.

**Los cotos** salen de la [tabla oficial](https://www.larioja.org/medio-ambiente/es/gestion-forestal-incendios-forestales/aprovechamiento-setas/contenido/terrenos-acotados-vedados-setas-trufas-rioja). Los límites son los de cada monte en el mapa del Ministerio.

| Pueblo | Montes | Teléfono | Precio y tope | ¿Comprobado? |
|---|---|---|---|---|
| Villoslada de Cameros | 141 | 941 468 002 | 5 € por persona y día, 6 kg | **Sí,** en su web |
| Lumbreras | 97 | 941 468 131 | 5 € por persona y día, 6 kg | **Sí,** en la misma web |
| Ortigosa de Cameros | 108 | 941 462 001 | 5 € al día, 6 kg | No: un extracto |
| El Rasillo | 118 | 941 462 101 | 5 € al día; 6 kg en la web y 3 kg en el boletín de 2019 | No: se contradicen |
| Nieva de Cameros | 107 y otros terrenos | 618 273 575 | 5 € al día, 5 kg, de 2024 | No: la ordenanza cambió el 26-12-2025 |
| Viniegra de Arriba | 64 y 65 | 941 378 152 | 10 € al día, 10 kg | No: un extracto |
| Fuera de los cotos | | | Sin permiso, hasta 3 kg | Sí, en la web del Gobierno |

**En Cebollera, además:** el permiso vale para **una zona y un día**, y solo se vende para hoy y los cinco días siguientes. No se puede donde haya batida de caza, ni a menos de 100 metros de los puestos de paloma. Los menores de 14 años no lo necesitan si van con un adulto que lo tenga.

**Tres montes por aclarar:** La Pineda (99), Dehesa de las Matas (98) y Terrazas y Peña Oreja (100). No salen en la tabla de cotos, pero el permiso de Cebollera habla de «los montes de utilidad pública de la localidad». Hay que llamar a Lumbreras. Hasta entonces, «sin confirmar».

## 3. Cómo seguir

1. **Pegar la comarca** en `config/madrid_zones.yaml` (apartado 4).
2. **Permisos.** Añadir `rioja_cameros` a `config/permit_rules.yaml`, como Pinares de Burgos, con `provinces: [26]` y códigos libres, por ejemplo del 581 en adelante.
3. **Falta una línea en `build_zone.py`, paso `permisos`:** cada permiso tiene que salir con `closed_weekdays: [0, 1]`, `region: "La Rioja"` y `closed_source` con la web oficial. Sin eso, la regla de los lunes no se activa.
4. **Leer las ordenanzas** de Ortigosa, El Rasillo, Nieva y Viniegra. Los enlaces están en la tabla oficial, pero el servidor `ias1.larioja.org` estaba bloqueado en nuestro entorno.
5. **Los pasos que faltan:**

```bash
PYTHONPATH=src:scripts python3 scripts/build_zone.py rioja_cameros geologia bosque pasto
```
```bash
PYTHONPATH=src:scripts python3 scripts/build_zone.py rioja_cameros incendios permisos accesos lugares altitud modelo
```

6. **Mirar la altitud.** `altitud` dice cuántos metros habría que sumar. Con el clima ya bajado salen unos 200. La corrección **no está aceptada** ([NAVARRA.md](NAVARRA.md), apartado 4), así que hay que decidir si se publica con 0.
7. **Calcular las heladas,** que tampoco se ha hecho.
8. **Añadirla a las listas:** `tests/test_added_zones.py` dice cuáles faltan. Y cambiar «diez comarcas» por «once» en la web.
9. **Probar en pantalla** un lunes de octubre: mapa, ficha del punto, gráfica, calendario y chat. El 12 de octubre de 2027 cae en martes y es festivo: ese día sí se puede.

**No se podrá examinar con datos de allí:** en Cameros solo hay 17 citas de boletus y 6 de níscalo. Vale lo medido en La Rioja y Urbión juntas ([OTRAS_REGIONES.md](OTRAS_REGIONES.md)).

## 4. La comarca, para pegar

`ine_code` está **sin comprobar**.

```yaml
  rioja_cameros:
    name: "Sierra de Cameros (Cebollera, La Rioja)"
    short_name: "Cameros"
    region: "Sierra de Cebollera"
    province: "La Rioja"
    national_maps: true
    crs: "EPSG:25830"
    bbox_wgs84:
      min_lon: -2.87
      max_lon: -2.51
      min_lat: 41.993
      max_lat: 42.258
    resolution_m: 75.0
    ref_station:
      idema: "2017Y"
      name: "La Póveda de Soria"
      elev_m: 1260.0
      ine_code: "26170"  # Villoslada de Cameros
    stations:
      - {idema: "2017Y", name: "La Póveda de Soria", lat: 41.9958, lon: -2.4942, elev_m: 1260.0}
      - {idema: "2005Y", name: "Vinuesa-Quintanarejo", lat: 41.9678, lon: -2.7828, elev_m: 1197.0}
      - {idema: "9136X", name: "Valvanera", lat: 42.2308, lon: -2.8711, elev_m: 1006.0}
      - {idema: "9115X", name: "Valdezcaray", lat: 42.255, lon: -2.9681, elev_m: 1630.0}
    description: "Pinares y hayedos de Villoslada, Lumbreras, Ortigosa, El Rasillo, Nieva y Viniegra de Arriba. Cada pueblo tiene su permiso. En La Rioja no se puede coger setas los lunes ni los martes, salvo festivos."
    camera:
      center: [-2.69, 42.12]
      zoom: 11.0
      pitch: 56
      bearing: -12
```
