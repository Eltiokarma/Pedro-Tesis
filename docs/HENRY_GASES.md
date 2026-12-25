# Gases disueltos en el flash NRTL: ley de Henry (D3.6)

Fecha: 2026-12-25. Rama `claude/zealous-johnson-qqt4r9-henry-gases`.
Cierra los hallazgos 4 y 10 de la segunda auditoría de `flowsheet_solver.py`.

## 1. El problema

En el ejemplo `ethanol`, la glucosa no tiene datos para la ecuación de
estado, así que `_flash_method` manda el flash V-101 a NRTL aunque el CO₂
esté sobre su temperatura crítica (32 °C contra 31 °C). En NRTL faltaba el
par CO₂-agua, de modo que γ = 1 (Raoult), y la presión de vapor del CO₂ salía
de Antoine extrapolado sobre la Tc: 75,1 bar. Con eso K_CO₂ = 69. Con la ley
de Henry K ≈ 1 960. El líquido de V-101 llevaba 3,12 % de CO₂ en masa
(304 t/a) y el destilado de T-101 salía con 35,5 %. Todo sin aviso.

Hallazgo 10: cuando el destilado sale como **vapor**, su temperatura es el
punto de rocío, pero el cálculo quitaba los no condensables (CO₂, H₂…). Esa
exclusión solo vale para el líquido de un condensador total, donde los gases
se ventean. En el vapor, los gases bajan la presión parcial de los
condensables y, con ella, el rocío.

## 2. Qué cambia

**`henry.py` (nuevo).** Constantes de Henry en agua, base fracción molar
(p_i = H_i·x_i), forma de van 't Hoff ln(H/Pa) = A + B/T, para CO₂, H₂, N₂,
O₂, CH₄, CO, Ar, H₂S, etano, etileno y propano.

- Fuente: R. Sander, «Compilation of Henry's law constants (version 4.0) for
  water as solvent», Atmos. Chem. Phys. 15, 4399–4981 (2015).
- La red de la sesión no alcanza acp.copernicus.org ni henrys-law.org. Los
  números salen de la digitalización de esa compilación que trae el paquete
  `thermo` 0.6.1 (archivo `Sander_henry_T_dep.json`, licencia MIT),
  instalado en el entorno.
- Contraste, **citado de memoria**:
  - Sander recomienda para el CO₂ Hcp = 3,3·10⁻⁴ mol m⁻³ Pa⁻¹ y
    d ln Hcp/d(1/T) = 2 400 K. La digitalización da 3,42·10⁻⁴ y 2 357 K.
  - Carroll, Slupsky y Mather (J. Phys. Chem. Ref. Data 20, 1201, 1991) dan
    1 620 bar a 25 °C y 1 839 bar a 30 °C. La tabla da 1 619 y 1 844 bar.
- Rango fiable: 0–60 °C (**supuesto**: Sander no da rango, y la forma de
  van 't Hoff supone la entalpía de disolución constante). A 87 °C la tabla
  da 6 315 bar para el CO₂ y Carroll ≈ 4 590 bar. Fuera de ese rango el
  flash avisa con ⚠.

**`nrtl.flash_TP`.** Cada componente líquido sigue uno de tres modelos
(`_gas_kinds`):

| Caso | Modelo | K_i |
|---|---|---|
| Gas con constante de Henry, sobre su Tc **o** disuelto en un solvente acuoso (agua ≥ 50 % molar de lo que no es gas) | Henry, γ*_i = 1 | H_i,agua(T) / (x'_agua · P) |
| Sobre su Tc y sin constante de Henry | no condensable, con aviso ⚠ | 10¹⁰ / P |
| Resto, incluido un gas licuado o en solvente no acuoso bajo su Tc (separación de aire) | Raoult + NRTL, como antes | γ_i · Psat_i / P |

Notas sobre la tabla:

- x'_agua es la fracción molar de agua entre los componentes que siguen
  Raoult. Las constantes son en agua: en un líquido con otros solventes
  solo se cuenta lo que disuelve el agua. Es una cota baja de la
  solubilidad. Si x'_agua < 0,9, el flash avisa. Sin agua, el gas queda
  como no condensable.
- Bajo su Tc, un gas diluido en agua también sigue Henry. Los datos de
  Sander son a 25 °C, que está bajo la Tc del CO₂. Por eso el CO₂ a 30 °C
  sigue Henry y no Raoult.
- Los modelos se fijan una vez por flash con la composición global z, para
  que no cambien entre iteraciones.

**`nrtl.bubble_point` / `dew_point`.** Aceptan `henry=True`; por omisión
siguen como antes. En el Newton, la T de cada iteración cruza la Tc de los
gases, y el salto de Psat a H lo rompía. Se vio en `ethylene_crk`: el
burbuja del fondo dejó de converger. Solo el rocío del destilado vapor
(hallazgo 10) usa `henry=True`.

**`solve_flashes` (rama NRTL).** Avisa en cada flash con gases tratados así:

- ℹ: Henry dentro de su rango.
- ⚠: Henry fuera de 0–60 °C, poca agua en el líquido, o un supercrítico
  sin constante de Henry.

**`solve_columns`.** El destilado vapor calcula su rocío con la composición
completa. El destilado líquido sigue quitando los no condensables.

## 3. Barrido de los 66 ejemplos

Se resolvieron los 66 ejemplos con `origin/main` y con la rama, y se
compararon caudal, T, P, fase y composición de cada corriente, el duty de
cada bloque y los avisos. Cambian tres ejemplos; ninguno cambia de estado.

| Ejemplo | Magnitud | Antes | Después |
|---|---|---|---|
| `ethanol` | K_CO₂ en V-101 (32 °C, 1 atm) | 69,1 | 1 963 |
| | CO₂ en el líquido S-2 (masa) | 3,117 % (304,1 t/a) | 0,111 % (10,5 t/a) |
| | Vapor S-CO2 | 243,6 t/a | 548,1 t/a |
| | Destilado S-EtOH: caudal / CO₂ / etanol | 856,4 t/a / 35,5 % / 64,4 % | 558,2 t/a / 1,89 % / 98,0 % |
| | T del destilado vapor S-vap | 78,29 °C | 77,79 °C |
| | q de la alimentación de T-101 | 0,918 | 0,996 |
| | Duty V-101 / E-101 / E-102 / T-101 (kW) | 1,81 / 82,06 / −17,94 / 17,09 | 4,10 / 73,45 / −16,62 / 23,42 |
| | Estado | `warning` (R = 0 de Underwood, D3.1) | `warning` (igual) |
| `rxn_flash_col` | CO₂ en el líquido S-cleaned (masa) | 0,318 % | 0,0094 % |
| | Destilado S-etanol: caudal / CO₂ | 953,1 t/a / 2,94 % | 905,6 t/a / 0,091 % |
| | Reflujo de T-101 (FUG) | R = 0 (Underwood fuera de los claves) | R = 9,20 |
| | Duty T-101 (Q_reb / Q_cond, kW) | 58,35 (58,35 / 0) | 406,18 (406,18 / −348,33) |
| | Duty V-101 (kW) | 31,18 | 32,85 |
| | Avisos | R = 0 «imposible» | Henry fuera de rango a 86,9 °C |
| | Estado | `warning` | `warning` |
| `ethylene_crk` | T del destilado vapor S-etileno (12 bar, ≈ 45 % molar de H₂) | −42,67 °C (rocío sin H₂) | −59,71 °C (rocío con H₂) |
| | Destilado / fondo (t/a) | 570,0 / 430,0 | 589,0 / 411,0 |
| | Reflujo R / α medio | 2,044 / 1,838 | 1,962 / 1,898 |
| | Duty T-101 (kW) | 3,64 | 2,62 |
| | Estado | `ok` | `ok` |

Por qué cambia cada uno:

- `ethanol`: es el caso del hallazgo. La columna sigue con R = 0 porque el
  destilado aún lleva 1,9 % de CO₂, un ligero no clave que saca la raíz de
  Underwood fuera de los claves (D3.1, sin tocar).
- `rxn_flash_col`: con el CO₂ bien desorbido en V-101, la alimentación de
  la columna casi no lo lleva (0,009 %). Underwood encuentra su raíz entre
  los claves, el reflujo deja de ser cero y aparece el condensador.
  Verificación a mano:
  - V = D(R + 1) ≈ 0,103 t/h × 10,2 ≈ 1,05 t/h de vapor con ~50 % de
    etanol.
  - Con λ ≈ 1 200 kJ/kg (**supuesto**, entre el etanol y el agua), Q_cond
    ≈ 350 kW, contra 348 kW del modelo.
  - El aviso nuevo es honesto: 87 °C está fuera del rango de la forma de
    van 't Hoff.
- `ethylene_crk`: es el hallazgo 10. El H₂ del destilado vapor baja el
  rocío 17 K. El α de FUG se evalúa entre T_top y T_bot, así que cambian
  también el reflujo y el reparto.

## 4. Goldens

`export_examples.py` regeneró `_golden.json`. Solo cambian las claves de
los tres ejemplos de la tabla anterior; el estado y el ISBL de los tres
siguen iguales.

| Ejemplo | Clave | Antes | Después |
|---|---|---|---|
| `ethanol` | `sum_duty` (kW) | 21,817 | 23,177 |
| | `sum_abs_mass_flow` | 79 025,48 | 77 807,79 |
| | `sum_abs_temperature` | 553,297 | 552,797 |
| | hashes de composición, caudal y T | — | cambian |
| `ethylene_crk` | `sum_duty` (kW) | 83,437 | 82,414 |
| | `sum_abs_temperature` | 2 483,714 | 2 500,792 |
| | hashes de composición, caudal y T | — | cambian |
| `rxn_flash_col` | `sum_duty` (kW) | 149,599 | 499,100 |
| | `max_energy_imbalance` (kW) | 21,62 | 348,33 |
| | `sum_abs_mass_flow` | 58 817,61 | 58 753,55 |
| | hashes de composición y caudal | — | cambian |

El `max_energy_imbalance` de `rxn_flash_col` sube a 348 kW, que es
exactamente el Q_cond de T-101. El canario de `export_examples.py` compara
|H_out − H_in − duty| con `duty` = Q_reb y no cuenta el condensador, que no
es un bloque aparte. El solver sí cierra la columna con Q_reb + Q_cond
(`_Q_cond_kW`, aviso W-ENERGY-BLOCK), y Q_reb sale de la primera ley. Antes
el desfase no se veía porque R = 0 dejaba Q_cond = 0. Es la revisión del
cierre de energía que anticipa D3.1.

Capturas (`tools/capturas_henry.py`, claro y oscuro, antes y después):

- `docs/capturas/henry_corriente_*`: composición del destilado S-EtOH de
  `ethanol`.
- `docs/capturas/henry_informe_*`: informe del solver de `rxn_flash_col`.
  El aviso de R = 0 se va y entra el de Henry fuera de rango.

## 5. Pendiente

- `bubble_point`/`dew_point` siguen extrapolando Antoine sobre la Tc en las
  iteraciones de la detección de fase (`_infer_phase_from_TP`). Hacerlo bien
  pide fijar el modelo por componente antes del Newton, no en cada
  iteración.
- Constantes de Henry en solventes no acuosos (etanol, hidrocarburos).
  Sander solo cubre el agua.
- CO₂ sobre 60 °C: una correlación con rango amplio, como Carroll 1991
  (273–433 K), con la página a la vista.
- NH₃, SO₂ y Cl₂ no están en la tabla: son muy solubles y reaccionan, y
  Henry diluido no les sirve. Sobre su Tc, en un flash, quedan como no
  condensables con aviso. Hoy ningún flash de los ejemplos los tiene así.
