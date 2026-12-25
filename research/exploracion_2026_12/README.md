# Exploración de Boletáculo (diciembre de 2026)

Código de laboratorio: sirve para repetir las pruebas de la [propuesta](../../docs/knowledge/meteo/PROPUESTA_BOLETACULO_2.md), no para la app.

```bash
pip install omfiles fsspec aiohttp h5py rasterio lightgbm scikit-learn requests numpy pyyaml
```

1. **Descargar**, en orden: `p1_citas.py` a `p7_bosque_azar.py`. Unos 45 minutos y 3 GB en `data/raw/exploracion`.
2. **Montar la tabla:** `p8_tabla.py`, 2 minutos.
3. **Probar:** `e1_metodos.py`, `e2_mas_datos.py datos 3`, `e2_mas_datos.py curva 1`, `e3_que_aporta.py 2`, `e4_mas_citas_cada_ano.py e2_curva.pkl`, `e5_donde.py`, `e6_donde_azar.py` y `e7_donde_bosque.py`.

Los `e2` tardan entre 10 y 60 minutos. Casi todas las citas españolas son «no comercial»: esto es una evaluación interna.

## Con y sin AEMET

Necesita una clave de AEMET OpenData en la variable `AEMET_API_KEY`, nunca en un fichero. En orden: `a1_aemet_descarga.py` a `a8_libres_con_aemet.py`, y `a9_comarcas_ficticias.py` para la mezcla de cinco estaciones. Resultados y lectura en [AEMET_SIRVE.md](../../docs/knowledge/meteo/AEMET_SIRVE.md).

## Examen con las parcelas de Cesefor

`x1_tiempo_soria.py`, `x2_predicciones_antes_de_mirar.py` y `x3_examen.py`. Las cosechas no están aquí: se leen de los partes públicos de Micocyl.

Versión 2 (no aceptada): `x1_tiempo_soria.py version2`, `x4_piezas_version2.py` y `x5_version2_un_ano_fuera.py`.

## Aprendizaje federado

`f1_federado_datos.py` y `f2_federado_simulacion.py` (`control` parte solo del calendario; `control pocas`, con 5 rondas). `f3_setales_propios.py`: si los setales propios mejoran el mapa de su dueño. `f4_detector_actual.py` y `f5_usuarios_que_mienten.py`: hallazgos falsos. Lectura en [APRENDIZAJE_COLABORATIVO.md](../../docs/knowledge/ai-ip/APRENDIZAJE_COLABORATIVO.md).
