# D19.2 · Todo calor externo se cobra o se avisa

Corrige CAL-02, CAL-08, CAL-09 y CAL-11, y avisa CAL-10 y CAL-21, de
`docs/auditoria_ejemplos_2026-12/CALOR.md`. Clasificación: primera ley con los
duties del solver y los precios del repo. No hay comparación con una planta
real.

## Criterio

El calor de un recipiente, una torre sin columna activa, un divisor o un flash
sale de las temperaturas y fases declaradas. Puede ser real o venir de un dato
que no cuadra. `heat_charging.py` decide:

- **Se cobra** si el bloque declara su servicio (`heat_source`) o su duty está
  fijado. Se declaró donde el calor viene de un cambio de temperatura.
- **Se avisa y no se cobra** en los demás, con `[W-CALOR]`. Si el bloque entra
  y sale a la misma temperatura, el calor viene de la fase o del reparto:
  cobrarlo taparía ese error.
- **El condensador de una columna activa** se cobra siempre. El duty del
  bloque es solo el rehervidor. Al sumar el condensador, el balance de las
  ocho columnas de los ejemplos cierra a menos de 0,01 kW, así que no repite
  el condensador de producto que esté dibujado.

El aviso sale también cuando el calor se cobra pero falta el equipo que lo
intercambia: su costo no está en el CAPEX.

## Lo que ahora se cobra

USD/año con el factor 0,40.

| Ejemplo | Bloque | kW | Servicio | USD/año |
|---|---|---:|---|---:|
| `sidedraw` | T-101 | +2 600,0 | vapor LP | 330 892 |
| `talara` | T-101 | −5 235,6 | agua | 314 495 |
| `hda_full` | T-102, condensador | −1 571,1 | agua | 94 376 |
| `cdu` | T-101 | −1 106,8 | agua | 66 483 |
| `haber_rec` | V-101 | −255,2 | agua | 15 328 |
| `talara` | T-201 | −193,2 | agua | 11 608 |
| `industrial` | T-201, condensador | −125,7 | agua | 7 548 |
| `distillation` | T-101, condensador | −118,7 | agua | 7 128 |
| `hda` | T-101, condensador | −103,3 | agua | 6 203 |
| `hda_full` | T-101 | +36,3 | vapor LP | 4 617 |
| `ethylene_crk` | T-101, condensador | −8,5 | refrigeración | 4 305 |
| `methanol` | V-101 | +13,6 | vapor LP | 1 732 |
| `acetic` | T-101, condensador | −10,3 | agua | 619 |

## Efecto

| Ejemplo | VPN antes (M USD) | VPN después (M USD) | Veredicto |
|---|---:|---:|---|
| `sidedraw` | −4,28 | −6,79 | INVIABLE |
| `talara` | −717,56 | −719,77 | INVIABLE |
| `hda_full` | −1,63 | −2,08 | INVIABLE |
| `cdu` | 12,70 | 12,40 | VIABLE |
| `haber_rec` | −34,18 | −34,30 | INVIABLE |
| `hda` | −21,45 | −21,49 | INVIABLE |
| `industrial` | 106,08 | 106,04 | VIABLE |
| `distillation` | 3,46 | 3,42 | VIABLE |
| `ethylene_crk` | −16,51 | −16,55 | INVIABLE |
| `methanol` | 9,10 | 9,09 | VIABLE |
| `acetic` | −10,346 | −10,350 | INVIABLE |

Ningún veredicto cambia y los otros ejemplos no se mueven. `_golden.json`
tampoco: el balance es el mismo, solo cambia quién paga.

## El signo de T-101 en `gas_sweet`

T-101 pide +3 584 kW. **El signo no está invertido: falta un término.** El
ejemplo fija la amina a 42 °C en la entrada y a 55 °C en la salida, y
calentarla cuesta 3 410 kW. En una planta ese calor lo da la propia absorción
del CO₂ y del H₂S, que el motor no modela. No es un servicio, así que no se
cobra; el aviso lo dice.

Orden de magnitud: el ejemplo absorbe 35,3 mol/s de CO₂ y 27,9 mol/s de H₂S.
Con 59 a 66 kJ/mol para el CO₂ en MDEA, son 2,1 a 2,3 MW, cerca de dos tercios
de lo que falta. Ese rango se leyó en el extracto de un buscador (2026-12-27),
que no asoció la frase a un documento; **no se usa en ningún cálculo**. Para el
H₂S no se encontró un valor.

Consecuencia: el calor que libera T-101 hay que devolverlo en el regenerador.
El vapor de T-102 (D19.1) está corto en ese mismo orden, 2 MW o más.

## Lo que se avisa y no se cobra

| Ejemplo | Bloque | kW | Por qué |
|---|---|---:|---|
| `hda_full` | V-101 | −5 241,8 | isotermo: fase de S-5 (lo trata #226) |
| `gas_sweet` | V-102, V-101 | −1 625,4; −68,6 | isotermos: título de vapor declarado |
| `industrial` | V-201, V-204 | −142,9; −1,1 | isotermos |
| `nested_recycle` | V-101 | +137,4 | entra líquido a 289 °C, imposible |
| `hda` | V-101 | −96,4 | por temperatura serían +16,8; el resto es fase |
| `ldpe` | V-101 | −59,0 | por temperatura serían −4,5; el resto es fase |
| `hno3` | V-201, T-401 | +41,8; +2,0 | isotermos |
| `rxn_flash_col` | V-101 | +31,2 | isotermo: E-101 enfría de más |
| `quimpac`, `chloralkali_hcl` | V-201, V-101-MEM | +7,8; +7,7 | lo da la celda, que ya tira calor |
| `cement`, `talara`, `sulfuric`, `ethanol`, `smr_eq`, `acetic` | siete bloques | < 8 | fase o reparto |

`dist_eth_az` T-101 no avisa: su vapor va en `opex_extras`. Los bloques que el
ejemplo marca «sin servicio» a propósito (`air_sep` E-102 y calderas con
combustible aparte) tampoco.

## Pendiente

- **Corregir las fases** de la tabla anterior, en la tarea de cada ejemplo.
- **CAL-20:** cinco mezcladores estáticos pagan un calor que no deberían. Es
  el caso contrario y pide liberar su temperatura de salida.
- **Costo de los intercambiadores que faltan.** Hoy solo se avisa.
- **`sidedraw`:** los 2 600 kW están fijados a mano; #216 los baja a 77.
- **Calor de absorción** de la amina, con una fuente verificada.
