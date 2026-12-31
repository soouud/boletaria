# Citas antiguas (2026-12-31)

Laboratorio de [EXAMEN_CITAS_ANTIGUAS.md](../../../docs/knowledge/meteo/EXAMEN_CITAS_ANTIGUAS.md). En orden, de `a0` a `a9`; `a4` se ejecuta con `modernas` y con `viejas`, y `a7` con `niscalo`, `edulis` y `cardo`. `com2.py` y `lee.py` son piezas comunes. Los datos van en `data/raw/exploracion/vie/`, fuera del repositorio; las citas modernas, su tiempo y el relieve salen de los estudios de boletus (`bol2/`) y de níscalo y cardo (`nc/`).

`a4` usa el mismo código para las citas antiguas y las modernas, así que sus cifras se pueden comparar. Las citas de licencia no comercial solo se usan para examinar.

`a10` a `a13` son la mezcla para los boletus ([MEZCLA_BOLETUS.md](../../../docs/knowledge/meteo/MEZCLA_BOLETUS.md)): `a10` guarda la nota de cada día, `a11` la examina con citas, `a12` con cosechas y `a13` mira lo habitual de cada mes.

`a14` a `a16` son la segunda versión: `a14` repite `a10` guardando las piezas de la fórmula, `a15` tiene las variantes probadas y `a16` las examina.

**Ojo con el otoño de 2023.** El archivo público no tiene la humedad del suelo del 11 de septiembre al 7 de diciembre. Hasta el 31-12-2026 estos guiones leían el hueco como suelo seco. `com2.py` ya no lo hace, pero sí `n3_tabla.py`, `r3_tabla.py` y `c3_tabla.py` de los otros estudios: solo afecta a sus columnas «app» o «antes».
