# D14 · Datos mal escritos en los ejemplos

Ocho hallazgos de la auditoría de los ejemplos (D5). Se corrige el dato; el motor no cambia.

| Hallazgo | Ejemplo | Antes | Ahora | De dónde sale |
|---|---|---|---|---|
| TAM-01 | `industrial` E-103 | 31 583 m² | 333 m² | 31 583 eran kg/h de vapor, de cuando el equipo era una caldera (`sinnott_whb_addition_2026-05.md`). 2 508 kW con el U del repo para gas-líquido (120 W/m²·K), ΔTlm = 67,2 K y F = 0,933 |
| PRE-06 | `chloralkali_hcl` S-NaOH-32 | 400 USD/t | 128 USD/t | 400 USD/t es precio de soda seca. La solución al 32 % vale 400 × 0,32 |
| PRE-11 | `cw_loop` S-air | 1 USD/t | 0 | Aire atmosférico: los demás ejemplos ya lo valoran en 0 |
| PRE-24 | `penicillin` | 14 400 USD/año de aireación | sin la fila | El ejemplo compra el caldo ya fermentado |
| COB-09 | `quimpac`, celda | 12 000 kWh/año | 1 528 691 kWh/año | 174,5 kW × 8 760 h. La fila tenía un consumo por tonelada en el lugar del total |
| COB-11 | `desal` | 120 000 kWh/año | 840 kWh/año | 1,2 kWh/m³ (1,00 de MED-TVC más 0,2 de toma y tratamiento) × 700 t/año. DOE, *Bandwidth Study… U.S. Seawater Desalination Systems*, 2017, PDF p. 45, tabla 4-3 |
| COB-11 | `water_treat` | 80 000 kWh/año | 460 kWh/año | 0,46 kWh/m³, punto medio de 1 000 a 2 500 kWh por millón de galones, × 1 000 t/año. DOE, *Energy-Water Nexus*, 2014, PDF p. 7 |
| COB-15 | `smr_eq` S-vapor | 12 USD/t | 25 USD/t | Precio del vapor MP del repo. A 12 USD/t no se paga ni el combustible para hacerlo |
| ALI-29 | `nuclear` TUR-101 | −69,9 bar | −59,9 bar | Caída real entre S-steam (60 bar) y S-exp (0,1 bar) |

## Efecto

| Ejemplo | Costo o ingreso que cambia | NPV antes (M USD) | NPV ahora (M USD) | Veredicto |
|---|---|---:|---:|---|
| `industrial` | ISBL de 244,1 a 28,3 M USD | −283,1 | +111,2 | INVIABLE → **VIABLE** |
| `chloralkali_hcl` | ingresos de 1,138 a 0,555 M USD/año | −11,93 | −15,52 | INVIABLE |
| `cw_loop` | materia prima, −200 000 USD/año | −73,31 | −71,80 | INVIABLE |
| `penicillin` | servicios, −14 400 USD/año | −15,29 | −15,18 | INVIABLE |
| `quimpac` | servicios de 14 609 a 135 944 USD/año | −99,34 | −100,26 | INVIABLE |
| `desal` | servicios, −9 533 USD/año | −64,33 | −64,26 | INVIABLE |
| `water_treat` | servicios de 6 400 a 37 USD/año | −13,24 | −13,20 | INVIABLE |
| `smr_eq` | materia prima, +43 810 USD/año | −24,44 | −24,78 | INVIABLE |
| `nuclear` | ninguno | −9,33 | −9,33 | INVIABLE |

**El VIABLE de `industrial` no es confiable.** Depende de vender el metanol a 1 100 USD/t (PRE-02, tarea D26). Con 500 USD/t el NPV es
−12,5 M USD, y con 355, −50,8. Además, su reactor supera la conversión de equilibrio (NC-19, tarea D18). **Corregido en D26.1:** el metanol pasó a 355 USD/t.

Solo se mueve un valor de referencia: el ISBL de `industrial` en `_golden.json`.

## Lo que queda

- Con la constante de equilibrio de D18, E-103 pediría 353 m², un 6 % más que los 333 fijados. La prueba admite 10 %.
- El área de E-103 está fijada porque el motor no dimensiona intercambiadores entre dos corrientes de proceso (PRE-08). Con D22 se
  puede liberar.
- El precio de 400 USD/t de soda seca no se verificó aquí: solo se corrigió la base. Los precios son la tarea D26.
- `desal` sigue pagando 400 000 t/año de vapor (COB-03, tarea D11.1).
- Las unidades `tm` de las filas eléctricas las corrige D16 (COB-19).

Pruebas: `tests/test_d14_datos_ejemplos.py`, nueve; las nueve fallan en `main` sin estos cambios.
