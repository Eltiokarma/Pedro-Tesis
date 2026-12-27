# D15 · Los consumibles declarados llegan al costo

**Defecto (PRE-03).** La interfaz ofrece las categorías «Consumibles», «Tratamiento de residuos» y «Otros» para el OPEX extra, pero el
motor económico solo sumaba materias primas, servicios, residuos con precio y productos. Lo demás se descartaba sin aviso.

**Arreglo.** Una sola función, `flowsheet_export._sumar_fila_opex`, clasifica las filas en los dos caminos: `simulate` y el Excel.

| Categoría | Va a |
|---|---|
| Consumibles, Otros | CRM. También se informan aparte (`consumibles`, `otros`), ya incluidos en CRM |
| Tratamiento de residuos | CWT |
| Una categoría desconocida | Otros: un costo declarado no se pierde |

Van dentro de CRM porque la ec. 8.2 de Turton, como la aplica el repo, da el mismo coeficiente a CRM, CUT y CWT.

## Dos filas que no podían sumarse tal cual

- **`hno3`, malla Pt-Rh.** Declaraba 25 t/año a 85 000 USD/t: 2,125 M USD/año, con una cantidad unas 30 000 veces mayor que la real y
  un precio 360 veces menor. Ahora son 0,81 kg/año a 30 887 000 USD/t, **25 018 USD/año**.
  - Pérdida: 0,88 a 0,99 g de Pt por tonelada de nitrógeno en una planta a 690 kPa manométricos (EP 0077121 B2, PDF p. 10, leído). Se usa el
    extremo alto sobre las 822 t/año de N de la alimentación. El ejemplo trabaja a 4,5 bar, y a menos presión se pierde menos (PDF p. 3).
  - Precio: 960,70 USD por onza troy, media de 2024 (USGS, *Mineral Industry Surveys, Platinum-Group Metals in March 2025*, tabla 1, leído).
  - No incluye el rodio perdido, la fabricación de la malla ni lo que se recupere en captadores.
- **`water_treat`, cloro.** Se quitan 200 USD/año: el ejemplo se declara «sin desinfección».

## Efecto

Entran 2 622 518 USD/año en 26 ejemplos. La auditoría contaba 4 722 700; la diferencia son esas dos filas. **Ningún veredicto cambia.**

| Ejemplo | Consumibles (USD/año) | NPV antes (M USD) | NPV ahora (M USD) |
|---|---:|---:|---:|
| `talara` | 1 320 000 | −719,17 | −728,10 |
| `sugar` | 336 000 | −11,84 | −13,43 |
| `industrial` | 134 000 | −283,12 | −284,14 |
| `hda_full` | 125 000 | −0,86 | −1,43 |
| `smr_eq` | 91 000 | −24,44 | −25,13 |
| `methanol` | 80 000 | +10,58 | +10,15 |
| `quimpac` | 79 000 | −99,34 | −99,94 |
| `haber_rec` | 75 000 | −32,01 | −32,58 |
| `penicillin` | 75 000 | −15,29 | −15,85 |
| `urea` | 40 000 | −16,64 | −16,94 |
| `bread` | 37 500 | +1,22 | +1,02 |
| `ethanol` | 30 000 | −12,37 | −12,59 |
| `ldpe` | 30 000 | −14,07 | −14,30 |
| `acetic` | 28 000 | −9,55 | −9,76 |
| `hno3` | 25 018 | −14,32 | −14,51 |
| `beer` | 25 000 | +2,06 | +1,93 |
| `gas_sweet` | 25 000 | −0,18 | −0,29 |
| `ammonia` | 18 000 | −27,28 | −27,42 |
| `hda` | 12 500 | −20,80 | −20,89 |
| `leche_gloria` | 8 000 | −37,07 | −37,13 |
| `rxn_flash_col` | 8 000 | −12,84 | −12,90 |
| `biodiesel` | 7 200 | −5,96 | −6,01 |
| `sulfuric` | 6 000 | −8,02 | −8,07 |
| `chloralkali_hcl` | 5 500 | −11,93 | −11,97 |
| `soap` | 1 200 | −0,74 | −0,75 |
| `water_treat` | 600 | −13,24 | −13,25 |

Ningún valor de `_golden.json` se mueve, porque ahí no hay OPEX.

## Lo que queda

Las cantidades y precios de los otros consumibles no se verificaron. El NC-43 ya marca la dosis de alumbre de `water_treat` como excesiva.

Pruebas: `tests/test_d15_consumibles.py`, nueve; seis fallan en `main`. Las otras tres cubren lo que ya funcionaba: materias primas,
servicios y que los dos caminos clasifiquen igual.
