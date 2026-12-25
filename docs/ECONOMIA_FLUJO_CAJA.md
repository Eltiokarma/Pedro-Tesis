# Flujo de caja de Turton: COM_d sin depreciación (D7)

Rama `claude/zealous-johnson-qqt4r9-flujo-caja`. Origen: hallazgo 1 de la
auditoría 3 del solver (2026-12-25).

## 1. Qué estaba mal

El repo usa la ecuación del costo de manufactura de Turton con sus
coeficientes correctos (0,180·FCI, 2,73·COL, 1,23·(CUT + CWT + CRM)), pero
leía mal qué incluye. Creía que COM_d traía la depreciación «implícita» y
que la brecha COM − COM_d = 0,125·FCI eran «depreciación + mantenimiento,
impuestos y seguros». Con eso deducía:

    COM_d + (α − 2·α_d)·FCI = (COM_d − 0,180·FCI) + 0,125·FCI

y al restar la depreciación real (FCI/10 con vida de 10 años) le quedaban
0,025·FCI/año de costo fijo en efectivo en lugar de 0,180·FCI. Los dos
caminos (`profitability_indicators` y `compute_income_statement`) cometían
el mismo error y por eso cuadraban entre sí. Además:

- el docstring de `compute_income_statement` decía «M+T+I = max(0,
  α_d·FCI − Dep)» y «Σ líneas = COM_d», y el código hacía otra cosa;
- `econ_defaults.COM_COEFFS` rotulaba al revés: «COM_d CON depreciación /
  COM SIN»;
- el pane **Contabilidad** del panel económico armaba una tercera cuenta,
  CF = (R − COM_d)·(1 − t) + d, sin deducir la depreciación del impuesto.
  En `methanol` el panel mostraba a la vez NPV 10,6 M (con CF 3,28 M/año
  en la cabecera) y un flujo operativo de 2,94 M/año en la tabla. El
  valor de Turton es 2,33 M/año.

## 2. Lo que dice Turton

Turton, Bailie, Whiting, Shaeiwitz y Bhattacharyya, *Analysis, Synthesis
and Design of Chemical Processes* (4.ª ed., Prentice Hall, 2012). **Citado
de memoria: la red de la sesión bloqueó las copias en línea y no verifiqué
páginas.** La numeración de las ecuaciones cambia entre ediciones; aquí
sigo la del encargo (8.2 y 8.3).

- Cap. 8, tabla 8.2 (factores de cada costo):
  - mantenimiento y reparaciones, 0,06·FCI;
  - suministros de operación, 0,009·FCI;
  - impuestos locales y seguros, 0,032·FCI;
  - overhead de planta, 0,708·COL + 0,036·FCI;
  - administración, 0,177·COL + 0,009·FCI;
  - depreciación, 0,1·FCI;
  - patentes y regalías (0,03), ventas y distribución (0,11) e I+D (0,05)
    como fracción de COM.
- Con esos factores, COM·(1 − 0,19) = 0,246·FCI + 2,215·COL + CRM + CWT +
  CUT. De ahí sale la ecuación 8.2:
  COM = 0,304·FCI + 2,73·COL + 1,23·(CUT + CWT + CRM).
- Sin la depreciación, 0,146·FCI/0,81 = 0,180·FCI, que es la ecuación 8.3:
  COM_d = 0,180·FCI + 2,73·COL + 1,23·(CUT + CWT + CRM).

  Esta reconstrucción da 0,304; 0,180; 2,735 y 1,235, los coeficientes que
  usa el repo (α = 0,305 redondeado), así que los factores que recuerdo
  son coherentes entre sí. COM_d es el costo **sin** depreciación. Sus
  0,180·FCI son costos fijos en efectivo: mantenimiento, suministros,
  impuestos locales, seguros y la parte de FCI del overhead y de la
  administración. COM − COM_d = 0,1·FCI/0,81 ≈ 0,123·FCI es la
  depreciación *estimada* de Turton, no un costo en efectivo.
- Cap. 10 (flujo de caja después de impuestos):
  CF = (R − COM_d − d)·(1 − t) + d, con d la depreciación del año.

Hay una confirmación secundaria por búsqueda web (sin poder abrir las
páginas): apuntes de curso basados en Turton describen COM_d = 0,180·FCI +
2,73·COL + 1,23·(…) como «sin depreciación» y COM como esa expresión más
0,1·FCI de depreciación.

## 3. Qué cambia en el código

- `equipment_costs.turton_cash_flow(R, COM_d, d, t)` es la **única
  definición** del flujo de caja: base imponible R − COM_d − d, impuesto
  max(0, base)·t (no hay crédito fiscal con pérdidas, la convención que ya
  tenía el repo) y CF = base − impuesto + d. La usan
  `profitability_indicators` (ramas lineal y MACRS; la enriquecida toma
  COM_d como costo en efectivo), `compute_income_statement` (cada año sin
  arrastre de pérdidas coincide) y `econ_evidence` (pane Contabilidad).
- `profitability_indicators` pierde los parámetros `alpha_d` y `alpha`
  porque ya no los usa.
- `cost_of_manufacture_components` agrega `Fixed_charges_FCI` = α_d·FCI y
  `Overheads` = (β − 1)·COL + (γ − 1)·(CRM + CUT + CWT). Identidad:
  COM_d = CRM + CUT + CWT + COL + Overheads + Fixed_charges_FCI.
  `Maintenance_Tax_Insurance` queda como alias de `Fixed_charges_FCI` (antes
  valía 0,125·FCI − Dep). `Depreciation_SL` sigue aparte y no forma parte
  de COM_d.
- `compute_income_statement` reemplaza la columna «M+T+I» por «Fixed
  charges» (α_d·FCI) y el parámetro `maintenance_tax_insurance_usd_yr` por
  `fixed_charges_usd_yr`. Sin `alpha` y sin el aviso por «M+T+I negativo»,
  que ya no puede ocurrir.
- Rótulos: `econ_defaults.COM_COEFFS` (α_d sin depreciación, α con ella),
  la hoja «Costing Turton» del Excel, la vista previa de perfiles
  (`flowsheet_qt`) y los panes OPEX y Contabilidad del panel económico.
- `simulate_engine` expone además `com.fixed_charges_usd_yr` y
  `com.overheads_usd_yr`.

## 4. Antes y después en los 66 ejemplos

Medido con `simulate_engine.simulate(..., run_economics=True)` sobre
`origin/main` (eda2553) y sobre esta rama, con los defaults (10 años, 10 %,
t = 30 %, depreciación lineal a 10 años). FCI, COM_d y depreciación son
idénticos en los 66 ejemplos; solo cambia la deducción. El CF de la rama
coincide con la fórmula de Turton escrita aparte, (R − COM_d − d)(1 − t) +
d, con diferencia 0 en los 66. El CF baja 0,1085·FCI/año si la planta paga
impuestos y 0,155·FCI/año si da pérdidas. M = millones de USD.

- Viables: 7 → 6. `bread` pasa a INVIABLE (NPV 1,22 → −0,62 M).
- `decanter` tiene TIR «—» antes y después porque supera el rango de
  búsqueda (FCI 0,06 M frente a CF 1,23 M/año).
- Payback y TIR «—» = el proyecto no recupera la inversión (CF ≤ 0).

| Ejemplo | FCI (M) | CF antes | CF después | NPV antes | NPV después | TIR antes (%) | TIR después (%) | Payback antes (años) | Payback después | ROI antes (%) | ROI después (%) | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `acetic` | 4,92 | -0,68 | -1,44 | -9,55 | -14,23 | — | — | — | — | -23,8 | -39,3 | INVIABLE |
| `agitated_blend` | 0,23 | -0,83 | -0,86 | -5,32 | -5,54 | — | — | — | — | -374,0 | -389,5 | INVIABLE |
| `air_sep` | 3,81 | -0,41 | -1,00 | -6,66 | -10,30 | — | — | — | — | -20,7 | -36,2 | INVIABLE |
| `ammonia` | 12,40 | -2,24 | -4,16 | -27,28 | -39,09 | — | — | — | — | -28,0 | -43,5 | INVIABLE |
| `axial_compressor` | 5,47 | -4,49 | -5,34 | -33,59 | -38,81 | — | — | — | — | -92,1 | -107,6 | INVIABLE |
| `beer` | 2,44 | 0,77 | 0,50 | 2,06 | 0,44 | 24,8 | 13,4 | 3,6 | 5,6 | 21,5 | 10,7 | VIABLE |
| `biodiesel` | 1,59 | -0,69 | -0,93 | -5,96 | -7,48 | — | — | — | — | -53,1 | -68,6 | INVIABLE |
| `blower` | 0,03 | -0,83 | -0,84 | -5,14 | -5,17 | — | — | — | — | -2582,3 | -2597,8 | INVIABLE |
| `boiler_ft` | 2,09 | -0,71 | -1,03 | -6,64 | -8,63 | — | — | — | — | -43,9 | -59,4 | INVIABLE |
| `bread` | 2,76 | 0,69 | 0,39 | 1,22 | -0,62 | 18,0 | 5,5 | 4,6 | 8,2 | 14,9 | 4,1 | VIABLE → INVIABLE |
| `bypass` | 4,98 | -0,54 | -1,31 | -8,75 | -13,49 | — | — | — | — | -20,8 | -36,3 | INVIABLE |
| `cdu` | 9,39 | 3,81 | 2,79 | 13,14 | 6,88 | 33,5 | 22,9 | 2,8 | 3,9 | 30,5 | 19,7 | VIABLE |
| `cement` | 6,66 | -0,66 | -1,69 | -11,31 | -17,65 | — | — | — | — | -19,9 | -35,4 | INVIABLE |
| `centrifuge` | 0,14 | -0,66 | -0,68 | -4,19 | -4,33 | — | — | — | — | -471,6 | -487,1 | INVIABLE |
| `chloralkali_hcl` | 11,24 | 0,06 | -1,69 | -11,93 | -22,64 | -17,2 | — | 228,8 | — | -9,5 | -25,0 | INVIABLE |
| `cooling` | 1,52 | -0,12 | -0,35 | -2,38 | -3,82 | — | — | — | — | -17,7 | -33,2 | INVIABLE |
| `cw_loop` | 1,06 | -11,74 | -11,91 | -73,31 | -74,32 | — | — | — | — | -1118,9 | -1134,4 | INVIABLE |
| `cw_natural` | 9,33 | -1,33 | -2,78 | -18,38 | -27,26 | — | — | — | — | -24,3 | -39,8 | INVIABLE |
| `cyclone` | 1,40 | -0,92 | -1,13 | -7,17 | -8,50 | — | — | — | — | -75,8 | -91,3 | INVIABLE |
| `decanter` | 0,06 | 1,23 | 1,23 | 7,51 | 7,47 | — | — | 0,1 | 0,1 | 2074,1 | 2063,2 | VIABLE |
| `desal` | 12,72 | -8,21 | -10,18 | -64,33 | -76,44 | — | — | — | — | -74,5 | -90,0 | INVIABLE |
| `dist_eth_az` | 2,57 | -0,91 | -1,31 | -8,43 | -10,87 | — | — | — | — | -45,6 | -61,1 | INVIABLE |
| `distillation` | 1,79 | 0,88 | 0,69 | 3,46 | 2,26 | 41,7 | 31,5 | 2,3 | 3,0 | 39,2 | 28,4 | VIABLE |
| `double_effect` | 9,53 | -5,04 | -6,51 | -41,36 | -50,44 | — | — | — | — | -62,9 | -78,4 | INVIABLE |
| `ethane_pfr` | 10,45 | -1,02 | -2,64 | -17,68 | -27,63 | — | — | — | — | -19,8 | -35,3 | INVIABLE |
| `ethanol` | 4,65 | -1,19 | -1,91 | -12,37 | -16,80 | — | — | — | — | -35,5 | -51,0 | INVIABLE |
| `ethylene_crk` | 10,89 | -0,89 | -2,58 | -17,36 | -27,73 | — | — | — | — | -18,2 | -33,7 | INVIABLE |
| `feed_effluent` | 5,57 | -8,86 | -9,73 | -60,53 | -65,84 | — | — | — | — | -169,2 | -184,7 | INVIABLE |
| `gas_expander` | 7,02 | -1,72 | -2,81 | -18,25 | -24,93 | — | — | — | — | -34,6 | -50,1 | INVIABLE |
| `gas_sweet` | 22,68 | 4,00 | 1,23 | -0,18 | -17,21 | 9,8 | -7,2 | 6,5 | 21,2 | 7,6 | -4,6 | INVIABLE |
| `glass` | 9,14 | -0,41 | -1,83 | -12,51 | -21,22 | — | — | — | — | -14,5 | -30,0 | INVIABLE |
| `haber_rec` | 22,65 | -1,18 | -4,69 | -32,01 | -53,59 | — | — | — | — | -15,2 | -30,7 | INVIABLE |
| `hda` | 16,30 | -0,52 | -3,04 | -20,98 | -36,50 | — | — | — | — | -13,2 | -28,7 | INVIABLE |
| `hda_full` | 48,44 | 8,52 | 2,59 | -0,53 | -36,98 | 9,8 | -7,3 | 6,5 | 21,5 | 7,6 | -4,6 | INVIABLE |
| `hen` | 5,72 | -11,56 | -12,45 | -77,31 | -82,76 | — | — | — | — | -212,1 | -227,6 | INVIABLE |
| `hno3` | 17,87 | 0,82 | -1,95 | -14,46 | -31,48 | -8,6 | — | 25,0 | — | -5,4 | -20,9 | INVIABLE |
| `hydraulic` | 0,98 | -0,74 | -0,89 | -5,60 | -6,53 | — | — | — | — | -85,4 | -100,9 | INVIABLE |
| `industrial` | 410,09 | 26,51 | -37,05 | -284,97 | -675,54 | -5,4 | — | 17,8 | — | -3,5 | -19,0 | INVIABLE |
| `lazo_vapor_lacteo` | 3,52 | -1,20 | -1,74 | -11,20 | -14,55 | — | — | — | — | -44,0 | -59,5 | INVIABLE |
| `ldpe` | 7,33 | -0,99 | -2,12 | -14,07 | -21,05 | — | — | — | — | -23,5 | -39,0 | INVIABLE |
| `leche_gloria` | 17,25 | -2,97 | -5,64 | -37,07 | -53,51 | — | — | — | — | -27,2 | -42,7 | INVIABLE |
| `letdown` | 0,06 | -3,85 | -3,86 | -23,70 | -23,75 | — | — | — | — | -6874,0 | -6889,5 | INVIABLE |
| `methanol` | 8,75 | 3,28 | 2,33 | 10,58 | 4,75 | 30,6 | 19,7 | 3,1 | 4,3 | 27,5 | 16,6 | VIABLE |
| `nested_recycle` | 6,32 | -1,96 | -2,94 | -18,92 | -24,94 | — | — | — | — | -40,9 | -56,4 | INVIABLE |
| `nuclear` | 3,40 | -0,92 | -1,44 | -9,34 | -12,57 | — | — | — | — | -36,9 | -52,4 | INVIABLE |
| `parallel` | 2,35 | -4,31 | -4,67 | -29,03 | -31,27 | — | — | — | — | -193,3 | -208,8 | INVIABLE |
| `pasteurizer` | 0,61 | -0,38 | -0,48 | -3,03 | -3,61 | — | — | — | — | -72,6 | -88,1 | INVIABLE |
| `penicillin` | 8,70 | -0,94 | -2,29 | -15,29 | -23,57 | — | — | — | — | -20,8 | -36,3 | INVIABLE |
| `pfr` | 0,29 | -6,53 | -6,57 | -40,43 | -40,71 | — | — | — | — | -2237,1 | -2252,6 | INVIABLE |
| `pineapple` | 6,84 | -3,73 | -4,79 | -30,41 | -36,93 | — | — | — | — | -64,6 | -80,1 | INVIABLE |
| `potato_chips` | 1,21 | -0,20 | -0,39 | -2,56 | -3,71 | — | — | — | — | -26,6 | -42,1 | INVIABLE |
| `quimpac` | 81,14 | -1,74 | -14,32 | -99,34 | -176,62 | — | — | — | — | -12,2 | -27,7 | INVIABLE |
| `rankine` | 11,83 | -1,12 | -2,96 | -19,83 | -31,09 | — | — | — | — | -19,5 | -35,0 | INVIABLE |
| `reformer_whb` | 36,51 | 11,59 | 7,63 | 31,35 | 7,01 | 25,0 | 13,6 | 3,6 | 5,5 | 21,7 | 10,9 | VIABLE |
| `rxn_flash_col` | 5,14 | -1,18 | -1,97 | -12,84 | -17,73 | — | — | — | — | -32,9 | -48,4 | INVIABLE |
| `salt_crystal` | 0,40 | -1,95 | -2,01 | -12,42 | -12,80 | — | — | — | — | -496,5 | -512,0 | INVIABLE |
| `sidedraw` | 0,06 | -0,69 | -0,70 | -4,28 | -4,34 | — | — | — | — | -1126,8 | -1142,3 | INVIABLE |
| `smr_eq` | 16,07 | -1,12 | -3,61 | -24,44 | -39,75 | — | — | — | — | -17,0 | -32,5 | INVIABLE |
| `soap` | 3,57 | 0,51 | 0,03 | -0,74 | -3,73 | 5,9 | -16,5 | 8,0 | 148,0 | 4,4 | -9,2 | INVIABLE |
| `solvent_rec` | 2,07 | 0,31 | 0,03 | -0,36 | -2,06 | 6,5 | -14,8 | 7,7 | 74,9 | 4,9 | -8,5 | INVIABLE |
| `steam_turbine` | 3,12 | -0,39 | -0,88 | -5,82 | -8,79 | — | — | — | — | -22,6 | -38,1 | INVIABLE |
| `sugar` | 90,41 | 14,14 | 2,32 | -11,84 | -84,51 | 7,4 | -12,6 | 7,4 | 44,9 | 5,6 | -7,4 | INVIABLE |
| `sulfuric` | 1,64 | -1,01 | -1,27 | -8,02 | -9,59 | — | — | — | — | -71,6 | -87,1 | INVIABLE |
| `talara` | 85,57 | -102,11 | -115,38 | -720,89 | -802,39 | — | — | — | — | -129,3 | -144,8 | INVIABLE |
| `urea` | 10,60 | -0,82 | -2,47 | -16,64 | -26,73 | — | — | — | — | -17,8 | -33,3 | INVIABLE |
| `water_treat` | 8,98 | -0,56 | -1,95 | -13,24 | -21,79 | — | — | — | — | -16,2 | -31,7 | INVIABLE |

Ningún golden cambia: `_golden.json` no guarda claves económicas.

## 5. Capturas

Panel económico de `methanol`, panes Resumen, OPEX y Contabilidad, temas
claro y oscuro (`tools/capturas_flujo_caja.py`; para la foto, cada tabla se
alarga hasta mostrar todas sus filas):

- `docs/capturas/flujo_caja_resumen_{antes,despues}_{claro,oscuro}.png`:
  NPV 10,6 → 4,7 M; TIR 30,6 → 19,7 %; payback 3,1 → 4,3 años; ROI
  27,5 → 16,6 %.
- `docs/capturas/flujo_caja_opex_{antes,despues}_{claro,oscuro}.png`:
  antes, «Mant. + impuestos + seguros 0,22» y «Depreciación 0,87» dentro de
  COM_d (no sumaban 5,77). Después: sobrecostos 1,18 + costos fijos
  0,180·FCI 1,57 + directos 3,02 = COM_d 5,77, y la depreciación 0,87 va
  fuera de COM_d.
- `docs/capturas/flujo_caja_contabilidad_{antes,despues}_{claro,oscuro}.png`:
  antes, EBT 2,95 y flujo operativo 2,94. Después, una línea de
  depreciación, utilidad antes de impuestos 2,08 y flujo operativo 2,33,
  igual al de la cabecera.

## 6. Pruebas

- `tests/test_flujo_caja_turton.py`: un caso **construido** (no es un
  ejemplo publicado del libro), con la cuenta a mano en el docstring. FCI
  10 M, COL 0,5, CUT 1, CRM 3, CWT 0,1, R 10, t 0,30 → COM_d 8,208, CF
  1,5544 M/año y NPV −0,448885 M. Prueba también el estado de resultados,
  la suma de líneas = COM_d y el caso con pérdidas.
- Se adaptaron a la definición de Turton (sin bajar tolerancias):
  `test_financial_consistency` (EBIT = R − COM_d − Dep, identidad de COM_d),
  `test_cash_flow` y `test_macrs_profitability` (costo en efectivo =
  COM_d), `test_econ_metrics` (EBT = R − COM_d − d, y el flujo del P&L del
  panel igual al del motor).

## 8. Preguntas abiertas (no se cambiaron)

Medidas sobre esta rama, ya con el flujo de caja corregido, en los 66
ejemplos. Scripts en el scratchpad de la sesión (`medir8.py`), no en el
repo. Las tres preguntas quedan para Karma (*Requiere: Karma*).

1. **Factor de integración térmica 0,4 por defecto.**
   `econ_defaults.HEAT_INTEGRATION["factor"] = 0.4` multiplica todo
   servicio de calentamiento y enfriamiento por 0,4 (recorta el 60 %),
   también el combustible de los hornos (`flowsheet_export.py`, «HI×0.40»).
   No tiene fuente, y el comentario dice «~50 % se recupera», lo que no
   coincide con 0,4. Además, los intercambiadores proceso-proceso ya se
   excluyen del cobro, así que en las redes integradas el ahorro se cuenta
   dos veces. Con factor 1,0 cambian 51 de 66 ejemplos y el CUT sumado
   pasa de 81,0 a 113,3 M USD/año.

   | Ejemplo | CUT con 0,4 (M/año) | CUT con 1,0 | NPV con 0,4 (M) | NPV con 1,0 |
   |---|---|---|---|---|
   | `methanol` | 0,589 | 0,702 | 4,75 | 4,15 |
   | `cdu` | 0,183 | 0,794 | 6,88 | 4,13 |
   | `distillation` | 0,034 | 0,085 | 2,26 | 2,02 |
   | `reformer_whb` | −13,599 | −7,643 | 7,01 | **−27,53** |
   | `hen` | 0,077 | 0,190 | −82,76 | −83,62 |
   | `feed_effluent` | 0,085 | 0,210 | −65,84 | −66,79 |
   | `sugar` | 5,673 | 14,181 | −84,51 | −142,02 |
   | `talara` | 67,602 | 75,083 | −802,39 | −852,95 |
   | `gas_sweet` | 1,958 | 4,317 | −17,21 | −32,43 |
   | `boiler_ft` | 1,005 | 2,509 | −8,63 | −19,99 |

   `reformer_whb` pasa de viable a inviable. De los otros cinco viables,
   `methanol`, `cdu`, `distillation` y `beer` bajan su NPV pero siguen
   siendo positivos, y `decanter` no cambia. ¿Se deja el factor en 1,0 por defecto
   (la integración solo por los intercambiadores que estén dibujados), se
   le busca una fuente o se aplica solo a los flowsheets sin red de
   intercambio?

2. **Año del CEPCI.** `simulate_engine` y la hoja Excel costean con
   `year_target = 2024`, y `econ_defaults.CEPCI_YEAR_TARGET = 2026` no se
   usa en ese camino. Hoy da igual en números, porque `cepci.py` solo tiene
   valores oficiales hasta 2023 (797,9). Con 2024 y con 2026 toma ese mismo
   valor por vecino más cercano y emite un UserWarning, así que pasar a
   2026 no movería ningún NPV. Lo que sí está mal es el rótulo: el panel
   muestra «CEPCI 2024» con el valor de 2023 (captura
   `flujo_caja_resumen_*`). ¿Qué año se quiere reportar y con qué valor y
   fuente para 2024–2026 (promedio anual de *Chemical Engineering*, o un
   mensual reciente con fecha)? ¿Se rotula el año del valor usado (2023)?

3. **Precio del agua de enfriamiento.** `UTILITY_PRICES["cooling_water"]`
   = 0,30 USD/t con Δh = 63 kJ/kg (ΔT 15 K) da 4,8 USD/GJ. Turton (tabla
   8.3, «cooling water», de memoria y sin página) da del orden de
   0,35–0,4 USD/GJ: unas 12 veces menos. Con 0,4 USD/GJ (0,0252 USD/t)
   cambian 37 ejemplos y el CUT sumado baja 3,06 M USD/año. Ningún
   veredicto cambia.

   | Ejemplo | CUT hoy (M/año) | CUT a 0,4 USD/GJ | NPV hoy (M) | NPV a 0,4 USD/GJ |
   |---|---|---|---|---|
   | `methanol` | 0,589 | 0,532 | 4,75 | 5,05 |
   | `cdu` | 0,183 | 0,115 | 6,88 | 7,19 |
   | `reformer_whb` | −13,599 | −14,238 | 7,01 | 10,39 |
   | `gas_sweet` | 1,958 | 1,121 | −17,21 | −11,81 |
   | `hda_full` | 1,799 | 1,521 | −36,98 | −35,18 |
   | `cooling` | 0,130 | 0,018 | −3,82 | −2,98 |
   | `cw_natural` | 0,172 | 0,055 | −27,26 | −26,38 |

   El precio se rotula «mercado Perú 2024 estimado», sin fuente. ¿Se toma
   el de Turton (en USD del CEPCI correspondiente), se busca uno peruano
   con fuente o se deja con la etiqueta de supuesto? La refrigeración (8
   USD/t con 200 kJ/kg = 40 USD/GJ, frente a 4–13 USD/GJ que recuerdo de
   Turton según la temperatura) tiene el mismo problema.
