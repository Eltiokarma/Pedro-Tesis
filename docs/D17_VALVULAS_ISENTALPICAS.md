# D17 · Las válvulas de expansión son isentálpicas

Corrige el hallazgo CAL-03 de `docs/auditoria_ejemplos_2026-12/CALOR.md`.
Clasificación: caso límite analítico (primera ley en una estrangulación
adiabática) con las propiedades del propio repo. No hay comparación con
datos de planta ni con otro simulador.

> **El VPN de `gas_sweet` no debe leerse solo.** Pasa de −0,18 a +2,80 M USD
> y el veredicto a VIABLE, pero no porque la planta mejore: los 5,2 MW que
> recibía la válvula son ahora carga del regenerador T-102, y ese vapor
> todavía no se cobra (CAL-01, tarea D19). Con todo el vapor de T-102
> cobrado, el VPN es −7,25 M USD (INVIABLE).
> **Cobrado en D19.1** (`docs/D19_1_VAPOR_GAS_SWEET.md`).

## Causa

Había dos causas, una en los datos y otra en el solver.

1. **Datos.** En seis válvulas la T de salida estaba fijada
   (`temperature_locked`) en la de entrada, aunque la entalpía de la salida
   no es la misma: cambia la presión del gas o aparece vapor. Además, los
   títulos de vapor de `gas_sweet` (0,042) y `hda_full` (0,051) no eran los
   de la salida. El commit `cce9712` los calculó para la corriente de entrada
   (`S-rich-hot`, `S-liq`), con la composición de entonces; `0622bc8` los
   dejó también en la salida de la válvula.
2. **Solver.** `auto_set_duties_from_thermo` infiere el duty de todo bloque
   que tiene fijada la T de salida. No distinguía una válvula de un
   calentador, y `compute_utilities_from_duties` cobraba ese duty como vapor
   LP.

`talara` V-DP-LET daba 0 kW porque su T de salida está libre: el solver la
calcula por entalpía (de 360 a 340,3 °C, con el título de 0,5 que declara el
ejemplo). El camino correcto ya existía.

## Arreglo

- **Datos:** la T de salida queda libre en VLV-102, VLV-HDA, PCV-203, VLV-Cl2
  y VLV-H2 (`chloralkali_hcl`) y VLV-401 (`hno3`). El título de VLV-HDA pasa
  a 0,014, el de equilibrio a la T y P de salida según el modelo de fases del
  repo (NRTL 0,0137; Peng-Robinson 0,0142).
- **Solver:** una válvula sin duty fijado tiene duty 0, aunque su T de salida
  esté fijada. Ninguna válvula recibe un servicio.
- **Avisos** (`valve_energy.py`, etiqueta `[W-VALVULA]`), en tres casos: una T
  fijada que no conserva la entalpía (el dato se respeta y se dice cuántos kW
  faltan), una salida sin vapor donde el modelo de fases sí lo da, y un duty
  fijado por el usuario, que entra en el balance pero no se cobra.

### Límite en `gas_sweet`

El CO₂ y el H₂S van unidos químicamente a la MDEA y el motor no modela esa
química (`docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md`), así que no puede
calcular cuánto gas se libera ni a qué temperatura. Con el título copiado de
0,042 saldrían 70,3 °C, un número sin respaldo. La salida se deja como la
corriente sin evaporar: misma entalpía y 88 °C. Esos 88 °C no son un
equilibrio, y la corriente real sale más fría; el solver lo avisa. La carga
de T-102 no depende de ese reparto, porque la fija la entalpía.

## Antes y después

| Válvula | P (bar) | T de entrada (°C) | T de salida (°C) | Duty (kW) | Vapor LP (USD/a, sin factor 0,40) |
|---|---|---:|---|---|---|
| `gas_sweet` VLV-102 | 5 → 2 | 88 | 88 → 88 (sin evaporar) | 5 179,4 → 0 | 1 647 894 → 0 |
| `hda_full` VLV-HDA | 28 → 2 | 45 | 45 → 42,0 | 56,5 → 0 | 17 978 → 0 |
| `industrial` PCV-203 | 79 → 1,013 | 40 | 40 → 34,5 | 1,04 → 0 | 330 → 0 |
| `chloralkali_hcl` VLV-Cl2 | 1,5 → 1,1 | 85 | 85 → 84,3 | 0,0026 → 0 | 0,8 → 0 |
| `chloralkali_hcl` VLV-H2 | 1,5 → 1,1 | 85 | 85 → 84,996 | 0,00001 → 0 | 0,003 → 0 |
| `hno3` VLV-401 | 11 → 1,013 | 35 | 35 → 34,99996 | 0,00002 → 0 | 0,007 → 0 |

| Ejemplo | A dónde va el calor | CUT (USD/a) | VPN (USD) | Veredicto | Estado |
|---|---|---|---|---|---|
| `gas_sweet` | T-102: 12 293 → 17 473 kW, sin cobrar | 1 958 032 → 1 298 874 | −179 430 → 2 797 495 | INVIABLE → VIABLE | `ok` |
| `hda_full` | E-103: 197,3 → 253,8 kW, cobrado | 1 873 220, igual | −865 227, igual | INVIABLE | `ok` |
| `industrial` | la purga sale más fría a gas combustible | 2 831 619 → 2 831 487 | −283 125 036 → −283 124 039 | INVIABLE | `warning` |
| `chloralkali_hcl` | R-201 rechaza 0,003 kW menos | 125 994, igual | −11 932 014 → −11 932 010 | INVIABLE | `ok` |
| `hno3` | ninguno apreciable | −47 877, igual | −14 318 341, igual | INVIABLE | `warning` |

En `hda_full` el costo no cambia porque el mismo calor se cobra ahora en el
intercambiador que calienta la corriente, que es donde corresponde.

### `gas_sweet` con el vapor del regenerador

Se agrega el vapor LP de T-102 con el precio y el factor 0,40 del repo, como
en CAL-01. No es parte de este cambio: sirve para leer el resultado.

| Caso | CUT (M USD/a) | VPN (M USD) | Veredicto |
|---|---:|---:|---|
| Antes, T-102 sin cobrar | 1,958 | −0,18 | INVIABLE |
| Ahora, T-102 sin cobrar (lo que muestra el programa) | 1,299 | +2,80 | VIABLE |
| Antes, con los 12 293 kW de T-102 | 3,523 | −7,25 | INVIABLE |
| Ahora, con los 17 473 kW de T-102 | 3,523 | −7,25 | INVIABLE |
| Ahora, con T-102 y sin agua en los aeroenfriadores (CAL-04) | 2,609 | −3,12 | INVIABLE |

Antes y ahora coinciden cuando T-102 se cobra: el calor es el mismo y solo
estaba en el equipo equivocado. Las cifras de CAL-01 (12 293 kW) quedan
desactualizadas: D19 debe cobrar 17 473 kW.

## Goldens

- `industrial`: temperatura (−5,48 °C en `S-purge-FG`) y `sum_duty` (−1,036 kW,
  el duty de la válvula).
- `chloralkali_hcl`: temperatura (cloro e hidrógeno más fríos) y 0,08 USD de
  ISBL: VLV-H2 se dimensiona con su T de salida (S de 5,66893 a 5,66887).
- `hno3`: temperatura, en la quinta cifra decimal.
- `hda_full`: temperatura (−2,96 °C) y fracción de vapor de `S-liq-out`.
- `gas_sweet`: solo la fracción de vapor. `sum_duty` no se mueve aunque 5,2 MW
  cambian de equipo, porque es una suma; el reparto lo vigila la prueba nueva.

## Verificación

`tests/test_d17_valvulas_isentalpicas.py` recorre las 38 válvulas (tipos
`Valve…`) de los 66 ejemplos: duty 0, sin servicio y Σ(ṁ·h) igual a la entrada
y a la salida (1e-6 relativo). Sus 8 pruebas fallan en `main` (`3769679`).

## Pendiente

- **D19 / CAL-01:** cobrar el vapor de T-102. Hasta entonces, el VIABLE de
  `gas_sweet` es engañoso.
- **Evaporación no calculada.** El aviso sale también en `industrial` PCV-201
  (79 → 1,5 bar), `ldpe` VLV-101 y `talara` V-RCA-FEED, que declaran la salida
  sin vapor. Conservan la entalpía, pero su T no es de equilibrio.
- **Válvulas donde el modelo de fases no resuelve**, como `urea` VLV-101
  (amoníaco y CO₂, 150 → 20 bar): conservan la entalpía sin que el solver
  pueda decir si evaporan, y no avisa.
- **No hay flash isentálpico general.** El título de VLV-HDA es un dato fijo:
  si cambia la alimentación, la T se recalcula pero el título no. Un flash
  automático necesita antes otra referencia para los gases disueltos: el
  modelo da al metano «líquido» 2 673 kJ/kg a 45 °C, contra 43 del gas, y con
  esa cifra la corriente se calentaría al soltar metano.
- **Título de VLV-HDA uniforme.** Se aplica igual a todas las especies, cuando
  el vapor real es sobre todo metano e hidrógeno. La caída de 3 °C es
  aproximada.
