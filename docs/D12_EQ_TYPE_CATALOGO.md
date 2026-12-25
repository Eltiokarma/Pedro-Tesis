# D12 — Tipos de equipo fuera del catálogo

Hallazgo 7 de la auditoría 3 del solver (2026-12-25).

## Qué pasaba

`salt_crystal` escribía tres tipos de equipo con guion ASCII («-») donde el
catálogo usa raya («—»):

| Bloque | Tipo en el JSON | Tipo del catálogo |
|---|---|---|
| TK-101 | `Storage tank - cone roof` | `Storage tank — cone roof` |
| P-101 | `Pump - centrifugal` | `Pump — centrifugal` |
| EV-101 | `Evaporator - vertical` | `Evaporator — vertical` |

Un tipo que no está en el catálogo no tiene correlación de costo
(`equipment_costs.bare_module_cost` devuelve CBM = 0), ni puertos, ni
servicio por tipo: `ELECTRICAL_EQUIPMENT` no reconocía la bomba, que se
cobraba como vapor LP. El solver y el auditor no avisaban, y el estado era
`ok`.

El mismo barrido encontró `Valve — control` en `ldpe` y `urea` (VLV-101 y
VLV-102 de cada uno): el catálogo solo tiene `Valve — control globe` como
válvula de control, así que también costaban 0. Se cambiaron a ese tipo.
Que sean de globo es un supuesto (el único cuerpo de válvula de control
del catálogo; los ejemplos no dicen el cuerpo).

## Qué cambia

- Los tres nombres de `salt_crystal` y las cuatro válvulas de `ldpe` y
  `urea` usan el tipo del catálogo.
- El auditor (`flowsheet_consistency_audit._audit_unknown_eq_type`) marca
  `unknown_eq_type` con severidad `warning` cuando un bloque usa un tipo
  fuera del catálogo, y si el tipo con « — » en lugar de « - » existe, lo
  sugiere. El estado del flowsheet pasa a `warning`.
- Catálogo = `equipment_costs.EQUIPMENT_DATA` (tipos con correlación de
  costo) más `equipment_ports.EQUIPMENT_PORTS` (tipos con puertos, entre
  ellos `Ambient` y `Utility header`, que no se costean).
- `tests/test_eq_type_catalogo.py` barre los 66 ejemplos: ninguno usa un
  tipo desconocido.

## Golden (regenerado con `export_examples.py`)

Solo cambian estas claves; ningún estado cambia (los tres siguen `ok`).

| Ejemplo | Clave | Antes | Después |
|---|---|---:|---:|
| `salt_crystal` | ISBL (USD) | 238 523,17 | 1 036 891,16 |
| `salt_crystal` | sum_duty (kW) | 55,764164 | 55,772676 |
| `salt_crystal` | max_energy_imbalance (kW) | 0,0 | 0,008512 |
| `salt_crystal` | sum_abs_temperature | 342,408096 | 342,4 |
| `salt_crystal` | hash_temperature | 11c3387da16da445 | bf24858b3a6e59eb |
| `ldpe` | ISBL (USD) | 4 361 120,48 | 4 362 533,92 |
| `urea` | ISBL (USD) | 6 311 900,12 | 6 313 313,56 |

Por qué se mueve cada una:

- **ISBL de `salt_crystal` (×4,3):** TK-101, P-101 y EV-101 dejan de costar
  0 (`zero_cost_blocks` queda vacío). El valor coincide con el que midió la
  auditoría cambiando « - » por « — ».
- **Temperatura, duty y desbalance de `salt_crystal`:** como tipo
  desconocido, el trabajo de P-101 (0,0085 kW) calentaba el líquido
  (S-brine-p a 25,0081 °C). Reconocida como bomba, sigue la convención del
  solver para todas las bombas: la salida queda a la T de entrada (25,0 °C)
  y el trabajo se cobra como electricidad. El canario
  `max_energy_imbalance` muestra ese trabajo, como en los demás ejemplos
  con bombas (`hydraulic` 0,58 kW, `cw_loop` 1,28 kW). EV-101 pide
  0,0085 kW más (141,9736 → 141,9821 kW) porque su alimentación entra
  0,0081 K más fría.
- **ISBL de `ldpe` y `urea` (+1 413 USD cada uno):** las dos válvulas de
  control dejan de costar 0 (unos 707 USD cada una, correlación del
  catálogo para `Valve — control globe`).

## Servicios de `salt_crystal`

P-101 pasa de vapor LP (0,1 t/año, 3 USD) a electricidad (87,7 kWh/año,
7 USD). El CUT sube de 23 249 a 23 256 USD/año.
