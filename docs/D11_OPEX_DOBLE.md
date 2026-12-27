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

Solo se omite un extra si el solver cobra **de verdad** ese servicio a su
consumidor. No basta con que algún bloque pague el mismo servicio.

| Caso del extra (corriente «Utilities») | Qué hace el OPEX | Auditor (`opex_overlap`) |
|---|---|---|
| Declara `"utility": "<clave>"` y `"consumidor": "<bloque o lista>"`, y el solver cobra ese servicio a todos esos bloques | se **omite** | `warning`: «omitido del OPEX…» con los bloques |
| Declara `utility` sin `consumidor`, o con un consumidor que el solver no cobra con ese servicio | se cobra | `info`, con el motivo |
| No declara `utility`, pero su nombre sugiere un servicio que el solver ya cobra | se cobra (inferir por nombre no basta para borrar un costo) | `info`: «puede repetir…» |
| Su nombre cita un bloque («horno F-101») al que el solver no cobra ese servicio | se cobra | nada: no es doble cobro |
| Declara `"complementa_duties": "<qué cubre>"` | se cobra | nada |
| Su servicio no lo cobra ningún duty, o es de otra corriente (Consumables…) | se cobra | nada |

Ejemplo del porqué: en `dist_eth_az` el solver cobra vapor LP a E-101 (el
precalentador), pero no al rehervidor de T-101. `compute_utilities_from_duties`
se salta las «Tower» sin `duty_locked` ni `column_active`, así que los
+52,91 kW de T-101 no aparecen en el resumen. Un extra de vapor del
rehervidor no repite nada aunque otro bloque pague vapor.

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

Por cada extra quitado se comprobó que el solver cobra el servicio al bloque
consumidor que nombra el extra (resumen de `compute_utilities_from_duties`
sobre el ejemplo resuelto):

| Ejemplo | Extra | Consumidor | ¿Lo cobra el solver? |
|---|---|---|---|
| `ethylene_crk` | Gas natural (horno F-101) | F-101 | sí, fuel gas 25,7 t/año (R-101 también paga fuel gas) |
| `ethane_pfr` | Gas natural (F-101 horno) | F-101 | sí, fuel gas 37,0 t/año |
| `dist_eth_az` | Vapor MP (reboiler) | rehervidor de T-101 | **no**: la torre no se cobra. El extra se restauró (ver abajo) |
| `dist_eth_az` | Agua de enfriamiento (condensador) | E-102 | sí, agua 20 286 t/año. E-102 recibe el vapor de tope de T-101 (S-vap-tope, 78 °C, vapor) y entrega el destilado líquido a 40 °C: es el condensador de la columna, dibujado |
| `urea` | Energía eléctrica (compresores) | K-101..K-104 | sí, 174 910 kWh/año entre los cuatro (más P-101) |
| `glass` | Gas natural (horno) | F-GLASS horno de fusión | sí, fuel gas 92,7 t/año |
| `nuclear` | Agua de enfriamiento (condensador) | CON-101 | sí, agua 3 080 t/año |
| `rankine` | Agua de enfriamiento (condensador) | CON-101 | sí, agua 3 579 t/año (se quitó después de que PR #194 entrara en `main`) |
| `hno3` | Vapor AP recuperado (crédito WHB) | E-201 (genera vapor HP) | sí, crédito de 4 655 t/año (E-202 genera además vapor MP) |

CUT = OPEX de servicios de `categorize_opex`, en USD/año; «antes» es
`origin/main` en 3670b5e, ya con PR #194, que dejó de cobrarle a las
calderas su propio vapor (por eso `nuclear` y `rankine` parten de menos
que en la primera versión de esta tabla). El solver y los goldens no cambian (el golden no
guarda OPEX).

| Ejemplo | Extra quitado | Extra (USD/año) | Lo que cobra el solver por ese servicio, tras HI (USD/año) | CUT antes | CUT después |
|---|---|---:|---:|---:|---:|
| `ethylene_crk` | Gas natural (horno F-101): 240 t × 180 | 43 200 | 11 438 (F-101 y R-101, fuel gas) | 53 145 | 9 945 |
| `ethane_pfr` | Gas natural (F-101 horno): 200 t × 180 | 36 000 | 13 892 (F-101 y R-101, fuel gas) | 27 040 | −8 960 |
| `dist_eth_az` | Agua de enfriamiento (condensador): 80 000 t × 0,05; y el extra del rehervidor baja de 5 000 a 884 t/año (decisión de Karma, ver abajo) | 4 000 + 49 392 | 6 273 (E-102 y E-103) | 78 850 | 25 458 |
| `urea` | Energía eléctrica (compresores): 480 000 × 0,08 | 38 400 | 14 916 (K-101..K-104 y P-101) | 67 670 | 29 270 |
| `glass` | Gas natural (horno): 180 t × 180 | 32 400 | 11 125 (F-GLASS) | 29 312 | −3 088 |
| `nuclear` | Agua de enfriamiento (condensador): 50 000 t × 0,05 | 2 500 | 370 (CON-101) | 7 690 | 5 190 |
| `rankine` | Agua de enfriamiento (condensador): 50 000 t × 0,05 | 2 500 | 429 (CON-101) | 5 950 | 3 450 |
| `hno3` | Vapor AP recuperado (crédito WHB): 4 000 t × −25 | −100 000 | −167 547 (E-201 y E-202 exportan vapor) | −47 877 | 52 123 |

### Corrección de `dist_eth_az`

Una primera versión de este PR quitó también «Vapor MP (reboiler)»
(5 000 t/año × 12 = 60 000 USD/año), y con eso el rehervidor de T-101 se
dejó de cobrar: el CUT bajaba a 14 850. El extra volvió, marcado
`"complementa_duties": "rehervidor de T-101: el solver no cobra la torre"`,
y una prueba exige que el OPEX de `dist_eth_az` lo incluya con 884 t/año.

**Resuelto (decisión de Karma, 2026-12-27):** el extra baja de 5 000 a
**884 t/año** de vapor de media presión, con el mismo precio (12 USD/t) y
el mismo nombre: 10 608 USD/año en vez de 60 000 (−49 392). El CUT de
`dist_eth_az` queda en 25 458 USD/año. De dónde sale el 884:

- duty del rehervidor: Q = 52,91 kW, el duty que el solver calcula para
  T-101 en el ejemplo resuelto;
- operación: 8 760 h/año (la misma base que `equipment_ports.utility_consumption`);
- latente del vapor MP: Δh = 1 987,3 kJ/kg, h_g − h_f de saturación a
  12,013 bar a (11 barg declarados en `UTILITIES["steam_MP"]` + 1,013),
  calculado con IAPWS-IF97 (IAPWS R7-97(2012), `steam_tables.py`;
  verificación en `docs/TABLAS_VAPOR_IF97.md`);
- eficiencia del intercambio: η = 0,95, la de `UTILITIES["steam_MP"]`
  (supuesto sin fuente, ya anotado en A2.6).

ṁ = Q · 8 760 h · 3 600 s/h / (η · Δh) = 52,91 × 31 536 000 /
(0,95 × 1 987,3) kg/año = 883,8 t/año ≈ 884 t/año. (Con vapor LP, a
6,013 bar a, Δh = 2 086,7 kJ/kg, serían 842 t/año.)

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

`tests/test_opex_doble_cobro.py` barre los 66 ejemplos: ninguno declara un
extra que se omita y el conjunto de posibles dobles cobros es exactamente
esta tabla. Un ejemplo nuevo con un doble cobro por nombre la rompe.

## Detalles raros vistos (sin arreglar)

- En `dist_eth_az`, E-102 es un «Heat exch. — air cooler» y cobra agua de
  enfriamiento (20 286 t/año). Un enfriador de aire debería pagar la
  electricidad de sus ventiladores, no agua. Lo mismo pasa con CON-101 de
  `nuclear`, CON-101 de `rankine` y E-203 de `hno3`.
- En `dist_eth_az`, E-103 es un «Heat exch. — kettle reboiler» con duty
  negativo (−63,90 kW): enfría el fondo de 100 a 45 °C y cobra agua de
  enfriamiento. Por lo que hace es un enfriador de producto. El rehervidor
  real de la columna es el duty de T-101.

## Fuera de alcance

- El factor ×0,40 de integración térmica (hallazgo 6) sigue igual.
- Los hornos que pagan vapor por su T media (hallazgo 3; §8, PR #194).
