# D11 — OPEX doble entre `opex_extras` y los servicios calculados

Hallazgo 5 de la auditoría 3 del solver (2026-12-25). El OPEX de servicios
(CUT) se arma en `flowsheet_export._collect_pfd_opex_rows` sumando dos
fuentes que nadie concilia:

1. los `opex_extras` que declara el ejemplo (filas «(PFD)»), y
2. los servicios que el solver calcula desde el duty de cada bloque
   (`compute_utilities_from_duties`, filas «(PFD-util)», con el factor de
   integración térmica ×0,40 en calefacción y enfriamiento).

Cuando un extra describe el mismo consumidor que ya está dibujado (el gas
del horno F-101, el vapor del rehervidor, el agua del condensador, la
electricidad de los compresores), ese servicio se cobra dos veces.

## Criterio

Un servicio cuyo consumidor está dibujado en el PFD lo cobra el solver
desde el duty. El extra queda para lo que no está dibujado: la caldera
abstraída, un horno sin duty, químicos, aireación, la celda electrolítica.

En código (`flowsheet_export.py`, sección «Conciliación opex_extras»):

| Caso del extra (corriente «Utilities») | Qué hace el OPEX | Auditor (`opex_overlap`) |
|---|---|---|
| Declara su servicio con `"utility": "<clave>"` y el solver ya cobra ese servicio desde un duty | se **omite** | `warning`: «omitido del OPEX…» con los bloques |
| No declara `utility`, pero su nombre sugiere un servicio que el solver ya cobra | se cobra (inferir por nombre no basta para borrar un costo) | `info`: «posible doble cobro» |
| Declara `"complementa_duties": "<qué cubre>"` | se cobra | nada |
| Su servicio no lo cobra ningún duty, o es de otra corriente (Consumables…) | se cobra | nada |

- `utility` acepta una clave de `equipment_ports.UTILITIES` o una familia.
  Los tres niveles de vapor forman la familia `steam`: el rehervidor que el
  solver cobra con vapor LP y el extra llama «Vapor MP» es el mismo vapor.
  La generación de vapor (`bfw_to_steam_*`) y de electricidad son familias
  de crédito aparte (`steam_export`, `electricity_export`).
- La inferencia por nombre (`opex_extra_utility`) busca «agua de
  enfriamiento», «refrigerante», «gas natural / fuel gas / combustible»,
  «vapor / steam» y «eléctric»; con precio negativo, vapor y electricidad
  pasan a su familia de crédito. Las unidades no sirven: los extras de
  electricidad de los ejemplos dicen `tm` con precio 0,08 $/kWh.
- No se inventa ningún precio: el servicio que queda es el que el solver ya
  cobraba con los precios de `equipment_ports.UTILITIES`.

## Ejemplos corregidos

Los extras que nombran un consumidor dibujado, con el mismo servicio que el
solver le cobra, se quitaron del ejemplo (el ejemplo deja de declararlos).
CUT = OPEX de servicios de `categorize_opex`, en USD/año; «antes» es
`origin/main` en eda2553. El solver y los goldens no cambian (el golden no
guarda OPEX).

| Ejemplo | Extra quitado | Extra (USD/año) | Lo que cobra el solver por ese servicio, tras HI (USD/año) | CUT antes | CUT después |
|---|---|---:|---:|---:|---:|
| `ethylene_crk` | Gas natural (horno F-101): 240 t × 180 | 43 200 | 11 438 (F-101 y R-101, fuel gas) | 53 145 | 9 945 |
| `ethane_pfr` | Gas natural (F-101 horno): 200 t × 180 | 36 000 | 13 892 (F-101 y R-101, fuel gas) | 27 040 | −8 960 |
| `dist_eth_az` | Vapor MP (reboiler): 5 000 t × 12 | 60 000 | 8 577 (E-101, vapor LP) | 78 850 | 14 850 |
| | Agua de enfriamiento (condensador): 80 000 t × 0,05 | 4 000 | 6 273 (E-102 y E-103) | | |
| `urea` | Energía eléctrica (compresores): 480 000 × 0,08 | 38 400 | 14 916 (K-101..K-104 y P-101) | 67 670 | 29 270 |
| `glass` | Gas natural (horno): 180 t × 180 | 32 400 | 11 125 (F-GLASS) | 29 312 | −3 088 |
| `nuclear` | Agua de enfriamiento (condensador): 50 000 t × 0,05 | 2 500 | 370 (CON-101) | 9 110 | 6 610 |
| `hno3` | Vapor AP recuperado (crédito WHB): 4 000 t × −25 | −100 000 | −167 547 (E-201 y E-202 exportan vapor) | −47 877 | 52 123 |

- El CUT negativo de `ethane_pfr` y `glass` es el crédito por el vapor que
  exportan sus calderas de recuperación (`bfw_to_steam_*`), que ahora
  supera al combustible del horno. Antes lo tapaba el extra.
- En `hno3` el crédito del vapor exportado se contaba dos veces; quitarlo
  sube el CUT.
- `quimpac` y `chloralkali_hcl` no cambian: su extra «Energía eléctrica
  celda» es la electrólisis, que no es el duty de ningún bloque (las
  bombas y el compresor se cobran aparte). Se marcaron con
  `complementa_duties`.
- Ningún estado cambia (barrido de los 66 ejemplos antes y después).

## Pendientes (el auditor los informa como `info`)

No se tocan porque el extra cubre más de lo dibujado o el cambio es de
Karma (ROADMAP §8):

| Ejemplo | Extra | Extra (USD/año) | Solver, mismo servicio (USD/año) | Por qué queda |
|---|---|---:|---:|---|
| `talara` | Vapor proceso (cogen 606 t/h) | 66 000 000 | 3 365 143 | cogeneración no dibujada; 20× lo dibujado |
| `talara` | Energía eléctrica (cogen + red) | 57 600 | 687 277 | el extra es menor que lo dibujado |
| `leche_gloria` | Vapor de servicio (calderas) | 225 000 | 62 060 | ya en §8 (lazo lácteo, PR #193) |
| `leche_gloria` | Energía eléctrica (homog + bombas + frío) | 72 000 | 764 | cubre homogeneizador y frío, no dibujados |
| `desal` | Vapor proceso (calderas + economía multi-efecto) | 6 000 000 | 7 274 | 800× lo dibujado |
| `cement` | Combustible horno (coque + biomasa) | 19 200 | 8 084 | el solver cobra gas natural; el extra, coque y biomasa: ¿qué combustible manda? |
| `rankine` | Agua de enfriamiento (condensador) | 2 500 | 429 | mismo caso que `nuclear`; espera a PR #194, que toca el JSON de rankine (cobro de la caldera) |

`tests/test_opex_doble_cobro.py` barre los 66 ejemplos: ninguno declara un
extra que se omita y el conjunto de posibles dobles cobros es exactamente
esta tabla. Un ejemplo nuevo con un doble cobro por nombre la rompe.

## Fuera de alcance

- El factor ×0,40 de integración térmica (hallazgo 6) sigue igual.
- Los hornos que pagan vapor por su T media (hallazgo 3; §8, PR #194).
